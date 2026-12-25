"""Operations control-plane service: safe CRUD, cross-module links, audit."""
from __future__ import annotations

import json
import re
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.recommendation.cleaning import build_chunk_search_text
from app.recommendation.config import get_reco_settings
from app.recommendation.constants import KB_LABELS
from app.recommendation.embeddings import build_embedder
from app.recommendation.knowledge_search import KnowledgeSearchService
from app.recommendation.pipeline import CHUNK_MAX_CHARS, CHUNK_OVERLAP, chunk_doc_text
from app.recommendation.repository import RecoRepository
from app.recommendation.utils import chunk_text, sha256_json, sha256_text

from .catalog import RESOURCES
from .schema import QUESTION_FIELDS


def jsonable(v: Any) -> Any:
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, dict):
        return {k: jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [jsonable(x) for x in v]
    return v


def _bad(msg: str, code: str = "OPS_VALIDATION") -> None:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"code": code, "message": msg})


def _not_found(msg: str = "记录不存在") -> None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"code": "OPS_NOT_FOUND", "message": msg})


def _has_perm(admin: dict[str, Any], codes: list[str] | tuple[str, ...]) -> bool:
    return bool(set(codes) & set(admin.get("permissions") or []))


class OpsService:
    def __init__(self, engine: Engine, database_url: str = "") -> None:
        self.engine = engine
        # Index rebuilds run in their own short-lived engine.  They must use
        # the same database as the ops engine (PostgreSQL sync driver).
        self.database_url = database_url or engine.url.render_as_string(hide_password=False)

    @staticmethod
    def _mask_phone(value: Any) -> Any:
        """Mask the middle digits before user data leaves the admin API."""
        if not isinstance(value, str) or not value.strip():
            return value
        raw = value.strip()
        return f"{raw[:3]}****{raw[-4:]}" if len(raw) >= 7 else "***"

    def _project_row(self, resource: str, row: Any) -> dict[str, Any]:
        """Return only catalog-approved columns; never serialize raw rows."""
        cfg = RESOURCES[resource]
        raw = jsonable(dict(row))
        out: dict[str, Any] = {}
        for field in cfg.get("fields", []):
            key = field["key"]
            if key in raw:
                out[key] = raw[key]
        if resource == "users" and out.get("phone"):
            out["phone"] = self._mask_phone(out["phone"])
        return out

    # ------------------------------------------------------------------ audit
    def audit(self, conn: Any, admin: dict[str, Any], action: str, resource: str, resource_id: Any,
              detail: dict[str, Any] | None = None, request_id: str | None = None) -> None:
        conn.execute(
            text(
                "INSERT INTO audit_logs (id, actor_id, actor_type, action, resource, resource_id, detail, ip, request_id) "
                "VALUES (CAST(:id AS uuid), CAST(:aid AS uuid), 'admin', :action, :res, :rid, CAST(:detail AS jsonb), '0.0.0.0', :req)"
            ),
            {
                "id": str(uuid.uuid4()),
                "aid": admin.get("id") if _is_uuid(str(admin.get("id") or "")) else None,
                "action": action[:200], "res": resource[:100], "rid": str(resource_id or "")[:160],
                "detail": json.dumps(jsonable(detail or {}), ensure_ascii=False, default=str)[:12000],
                "req": (request_id or "")[:100],
            },
        )

    def _require_write(self, admin: dict[str, Any], cfg: dict[str, Any], op: str = "edit") -> None:
        if cfg.get("readonly"):
            raise HTTPException(status_code=403, detail={"code": "OPS_READONLY", "message": "该模块为只读"})
        if op == "create" and cfg.get("create") is False:
            raise HTTPException(status_code=403, detail={"code": "OPS_CREATE_DISABLED", "message": "该模块不支持从此处新建"})
        if op == "delete" and cfg.get("delete") is False:
            raise HTTPException(status_code=403, detail={"code": "OPS_DELETE_DISABLED", "message": "该模块不支持删除"})
        needed = cfg.get("delete_perm") if op == "delete" and cfg.get("delete_perm") else cfg.get("write_perm")
        if admin.get("role_code") != "super_admin" and not _has_perm(admin, needed or []):
            raise HTTPException(status_code=403, detail={"code": "OPS_FORBIDDEN", "message": "当前角色没有此模块的写权限"})

    # ------------------------------------------------------------------ coercion
    def _coerce(self, field: dict[str, Any], value: Any) -> Any:
        kind = field.get("type", "text")
        if value is None:
            return None
        if kind == "select":
            text_value = str(value)
            raw_options = field.get("options") or []
            if raw_options:
                allowed = {str(o.get("value")) if isinstance(o, dict) else str(o) for o in raw_options}
                if text_value not in allowed:
                    _bad(f"{field['label']} 的值不在允许范围内")
            return text_value
        if kind in ("number",):
            if value == "":
                return None
            try:
                num = float(value)
            except (TypeError, ValueError):
                _bad(f"{field['label']} 必须是数字")
            return int(num) if num.is_integer() else num
        if kind == "boolean":
            if isinstance(value, bool):
                return value
            if isinstance(value, (int, float)):
                return bool(value)
            return str(value).lower() in ("true", "1", "yes", "on", "是")
        if kind == "tags":
            if isinstance(value, list):
                return [str(x).strip() for x in value if str(x).strip()]
            if not value:
                return []
            return [x.strip() for x in re.split(r"[,，、\n]", str(value)) if x.strip()]
        if kind == "json":
            if isinstance(value, (dict, list)):
                return value
            try:
                return json.loads(value or "null")
            except json.JSONDecodeError as exc:
                _bad(f"{field['label']} 不是合法 JSON：{exc.msg}")
        if kind in ("datetime", "date"):
            if isinstance(value, (datetime, date)):
                return value
            raw = str(value).strip().replace("Z", "+00:00")
            if not raw:
                return None
            try:
                return datetime.fromisoformat(raw) if kind == "datetime" else date.fromisoformat(raw[:10])
            except ValueError:
                _bad(f"{field['label']} 时间格式不正确")
        return value

    # ------------------------------------------------------------------ list
    def list(self, resource: str, *, page: int = 1, page_size: int = 20, q: str = "", sort: str = "", filters: dict[str, Any] | None = None) -> dict[str, Any]:
        if resource not in RESOURCES:
            _not_found("未知资源模块")
        cfg = RESOURCES[resource]
        page = max(1, int(page or 1))
        page_size = max(1, min(int(page_size or 20), 200))
        alias = cfg.get("base_alias") or ""
        base = cfg.get("list_sql") or f"SELECT * FROM {cfg['table']} "
        where: list[str] = []
        params: dict[str, Any] = {}
        term = (q or "").strip()
        if term:
            ors = []
            for i, fld in enumerate(cfg.get("search") or []):
                col = fld if "." in fld or not alias else f"{alias}.{fld}"
                ors.append(f"CAST({col} AS text) ILIKE :q{i}")
                params[f"q{i}"] = f"%{term}%"
            if ors:
                where.append("(" + " OR ".join(ors) + ")")
        for key, value in (filters or {}).items():
            if value is None or value == "":
                continue
            allowed = cfg.get("filters") or []
            if key not in allowed:
                continue
            col = key if "." in key or not alias else f"{alias}.{key}"
            p = f"f_{re.sub(r'[^a-zA-Z0-9_]', '_', key)}"
            if isinstance(value, bool) or value in ("true", "false", "True", "False"):
                params[p] = str(value).lower() in ("true", "1")
                where.append(f"{col} = :{p}")
            else:
                params[p] = value
                where.append(f"CAST({col} AS text) = :{p}")
        where_sql = (" WHERE " + " AND ".join(where)) if where else ""
        order_key = sort.strip() or cfg.get("default_sort", "1")
        desc = order_key.startswith("-")
        key = order_key.lstrip("+-")
        allowed_fields = {f["key"] for f in cfg.get("fields", [])}
        if key not in allowed_fields:
            key = cfg.get("default_sort", "1").lstrip("+-")
            desc = cfg.get("default_sort", "").startswith("-")
        if "." not in key and alias and key in allowed_fields:
            order_expr = f"{alias}.{key}"
        else:
            order_expr = key
        if key == "1":
            order_expr = "1"
        count_sql = f"SELECT COUNT(*) FROM {cfg['table']} {alias} {where_sql}" if not cfg.get("list_sql") else f"SELECT COUNT(*) FROM ({cfg['list_sql']} {where_sql}) _cnt"
        with self.engine.connect() as conn:
            total = int(conn.execute(text(count_sql), params).scalar_one())
            rows = conn.execute(
                text(f"{base}{where_sql} ORDER BY {order_expr} {'DESC NULLS LAST' if desc else 'ASC NULLS LAST'}, {('1') if key == '1' else (alias + '.' + cfg['pk'] if alias else cfg['pk'])} ASC LIMIT :_limit OFFSET :_offset"),
                {**params, "_limit": page_size, "_offset": (page - 1) * page_size},
            ).mappings().all()
        items = [self._project_row(resource, r) for r in rows]
        if resource == "products":
            for it in items:
                it["completeness"] = self.product_completeness(it)
        return {"items": items, "total": total, "page": page, "page_size": page_size, "resource": resource}

    def _get_raw(self, resource: str, rid: Any) -> dict[str, Any]:
        cfg = RESOURCES.get(resource)
        if not cfg:
            _not_found("未知资源模块")
        alias = cfg.get("base_alias") or ""
        base = cfg.get("list_sql") or f"SELECT * FROM {cfg['table']} "
        pk = f"{alias}.{cfg['pk']}" if alias else cfg["pk"]
        with self.engine.connect() as conn:
            row = conn.execute(text(f"{base} WHERE {pk}::text = :rid LIMIT 1"), {"rid": str(rid)}).mappings().first()
        if not row:
            _not_found()
        return jsonable(dict(row))

    def get(self, resource: str, rid: Any) -> dict[str, Any]:
        out = self._project_row(resource, self._get_raw(resource, rid))
        if resource == "products":
            out["completeness"] = self.product_completeness(out)
        return out

    # ------------------------------------------------------------------ create
    def create(self, resource: str, payload: dict[str, Any], admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        cfg = RESOURCES.get(resource)
        if not cfg:
            _not_found("未知资源模块")
        self._require_write(admin, cfg, "create")
        if resource in ("reports", "users"):
            _bad("该资源不支持手工新建")
        fields = {f["key"]: f for f in cfg["fields"]}
        data: dict[str, Any] = {}
        for key, val in payload.items():
            f = fields.get(key)
            if f and f.get("write", True) and key not in ("id",):
                data[key] = self._coerce(f, val)
        for key, f in fields.items():
            if f.get("required") and f.get("write", True) and data.get(key) in (None, ""):
                _bad(f"{f['label']} 必填")
        if resource == "questionnaires":
            return self._create_questionnaire(data, admin, request_id)
        if resource == "knowledge":
            cur = self._current_version_id("knowledge")
            if not cur:
                _bad("知识库尚未发布版本，无法新增知识文档")
            data.setdefault("dataset_version_id", cur)
            data.setdefault("doc_uid", f"ops-admin-{uuid.uuid4().hex[:12]}")
            # 人工/AI 新增知识统一先进入待审核，避免未审核内容直接影响检索。
            data.setdefault("review_status", "pending")
            data.setdefault("is_active", True)
            data["content_hash"] = sha256_text(str(data.get("content", "")))
            data.setdefault("source_type", "admin")
            data.setdefault("content_origin", "admin_edit")
            data.setdefault("is_demo", False)
            data.setdefault("metadata", {})
            data.setdefault("raw", {})
            if not data.get("kb_code") or data["kb_code"] not in KB_LABELS:
                _bad("kb_code 必须是四大知识域之一")
        if resource == "products":
            cur = self._current_version_id("product")
            if not cur:
                _bad("商品库尚未发布版本")
            data.setdefault("dataset_version_id", cur)
            data.setdefault("product_uid", f"ops-{uuid.uuid4().hex[:12]}")
            # 与知识库新增保持一致：后台新建商品先进入待审核队列，
            # 避免未经审核的商品直接出现在用户端列表与推荐召回中
            # （运营仍可显式传 review_status 覆盖）。
            data.setdefault("review_status", "pending")
            data.setdefault("is_active", True)
            data.setdefault("is_demo", False)
            data.setdefault("data_source", "admin")
            data["search_text"] = self._product_search_text({**data, "id": ""})
            # reco_products.content_hash 为 NOT NULL；后台新增商品时按与推荐导入同一算法生成内容指纹，
            # 否则 INSERT 触发 NotNullViolation（接口 500）。
            data["content_hash"] = sha256_json(
                {k: v for k, v in data.items() if k not in ("content_hash", "search_text")}
            )
        cols = list(data.keys())
        if not cols:
            _bad("没有可保存的字段")
        vals = []
        bind: dict[str, Any] = {}
        for c in cols:
            kind = fields.get(c, {}).get("type", "text")
            if kind in ("tags", "json") or c in ("metadata", "raw"):
                vals.append(f"CAST(:{c} AS jsonb)")
                bind[c] = json.dumps(data[c], ensure_ascii=False)
            else:
                vals.append(f":{c}")
                bind[c] = data[c]
        sql = f"INSERT INTO {cfg['table']} ({', '.join(cols)}) VALUES ({', '.join(vals)}) RETURNING *"
        with self.engine.begin() as conn:
            row = conn.execute(text(sql), bind).mappings().one()
            rid = row[cfg["pk"]]
            result = dict(row)
            if resource == "knowledge":
                self.audit(conn, admin, "ops.knowledge.create", "knowledge", rid, {"title": result.get("title")}, request_id)
                version_id = int(result["dataset_version_id"])
            else:
                self.audit(conn, admin, f"ops.{resource}.create", resource, rid, {"after": {k: jsonable(v) for k, v in result.items() if k != "search_vector"}}, request_id)
        if resource == "knowledge":
            vec = self.revectorize_knowledge_document(int(rid), admin, request_id)
            out = self.get("knowledge", rid)
            out["reindex"] = vec
            return out
        if resource == "products":
            out = self.get("products", rid)
            out["sync"] = self.rebuild_index("product", int(out["dataset_version_id"]), admin["username"])
            return out
        return self._project_row(resource, result)

    # ------------------------------------------------------------------ update
    def update(self, resource: str, rid: Any, payload: dict[str, Any], admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        cfg = RESOURCES.get(resource)
        if not cfg:
            _not_found("未知资源模块")
        if cfg.get("custom_write"):
            return self._custom_update(resource, rid, payload, admin, request_id)
        self._require_write(admin, cfg, "edit")
        before = self._get_raw(resource, rid)
        if resource == "questionnaires" and (before.get("is_current") or before.get("status") != "draft"):
            _bad("已发布或已归档的问卷快照不可修改，请基于当前版本克隆草稿后再编辑")
        fields = {f["key"]: f for f in cfg["fields"]}
        data: dict[str, Any] = {}
        for key, val in payload.items():
            f = fields.get(key)
            if f and f.get("write", True) and key not in (cfg["pk"], "id"):
                data[key] = self._coerce(f, val)
        if resource == "models" and data.get("is_default") is True:
            modality = data.get("modality") or before.get("modality")
            with self.engine.begin() as conn:
                conn.execute(text("UPDATE ops_model_configs SET is_default = FALSE WHERE modality = :m AND model_key <> :k"), {"m": modality, "k": before["model_key"]})
        if resource == "reco":
            # 只允许目录中声明的字段进入动态 SQL；规则版本和操作者由服务端生成。
            if "weights" in data and not isinstance(data["weights"], dict):
                try:
                    data["weights"] = json.loads(data["weights"])
                except Exception:
                    _bad("权重必须是 JSON 对象")
            if "diversity" in data and not isinstance(data["diversity"], dict):
                try:
                    data["diversity"] = json.loads(data["diversity"])
                except Exception:
                    _bad("多样性约束必须是 JSON 对象")
            m = re.search(r"(\d+)$", str(before.get("rule_version") or ""))
            data = {**data, "rule_version": f"reco-rules-v{(int(m.group(1)) if m else 1) + 1}", "updated_by": admin["username"]}
            self._validate_reco(data.get("weights") or before.get("weights"), data.get("diversity") or before.get("diversity"))
        if resource == "feedback" and "reply" in data and str(data.get("reply") or "").strip():
            data.setdefault("replied_at", datetime.now(timezone.utc))
            if "status" not in data:
                data["status"] = "replied"
        if resource == "knowledge":
            if "tags" in data:
                pass
            data["dataset_version_id"] = before["dataset_version_id"]
            data["updated_at"] = datetime.now(timezone.utc)
            if "content" in data:
                data["content_hash"] = sha256_text(str(data.get("content") or ""))
                data.setdefault("content_origin", before.get("content_origin") or "admin_edit")
        if resource == "products":
            # Demo products are synthetic placeholders and the database
            # enforces `purchase_url IS NULL` for them (ck_reco_demo_product_no_purchase_url).
            # The admin form submits optional empty inputs as "", so normalise
            # them back to SQL NULL instead of tripping the CHECK constraint.
            if "purchase_url" in data:
                url = str(data.get("purchase_url") or "").strip()
                if before.get("is_demo") and url:
                    _bad("演示商品不允许填写购买链接；请先维护为正式商品后再补充链接")
                data["purchase_url"] = url or None
            data["updated_at"] = datetime.now(timezone.utc)
            merged = {**before, **data}
            data["search_text"] = self._product_search_text(merged)
        if not data:
            _bad("没有可保存的字段")
        set_parts = []
        params: dict[str, Any] = {"_rid": str(rid)}
        for k, v in data.items():
            kind = fields.get(k, {}).get("type", "text")
            if kind in ("tags", "json"):
                set_parts.append(f"{k} = CAST(:{k} AS jsonb)")
                params[k] = json.dumps(jsonable(v), ensure_ascii=False)
            else:
                set_parts.append(f"{k} = :{k}")
                params[k] = v
        sets = ", ".join(set_parts)
        pk = cfg["pk"]
        with self.engine.begin() as conn:
            row = conn.execute(text(f"UPDATE {cfg['table']} SET {sets} WHERE {pk}::text = :_rid RETURNING *"), params).mappings().first()
            if not row:
                _not_found()
            result = dict(row)
            audit_detail: dict[str, Any] = {"before": {k: before.get(k) for k in data if k in before}, "after": {k: row.get(k) for k in data if k in row}}
            if resource == "reco":
                audit_detail = {"before": {"rule_version": before.get("rule_version"), "weights": before.get("weights"), "diversity": before.get("diversity")}, "after": {"rule_version": result.get("rule_version"), "weights": result.get("weights"), "diversity": result.get("diversity")}}
            if resource == "users":
                for side in ("before", "after"):
                    if isinstance(audit_detail.get(side), dict) and audit_detail[side].get("phone"):
                        audit_detail[side]["phone"] = self._mask_phone(audit_detail[side]["phone"])
            self.audit(conn, admin, f"ops.{resource}.update", resource, rid, audit_detail, request_id)
        out = jsonable(self.get(resource, rid))
        if resource == "knowledge":
            out["reindex"] = self.revectorize_knowledge_document(int(rid), admin, request_id)
        elif resource == "products":
            out["sync"] = self.rebuild_index("product", int(out["dataset_version_id"]), admin["username"])
        return out

    # ------------------------------------------------------------------ delete
    def delete(self, resource: str, rid: Any, admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        cfg = RESOURCES.get(resource)
        if not cfg:
            _not_found("未知资源模块")
        self._require_write(admin, cfg, "delete")
        if resource == "questionnaires":
            before = self._get_raw("questionnaires", rid)
            if before.get("is_current") or before.get("status") != "draft":
                _bad("只能删除尚未发布的草稿问卷版本，已发布快照须保留用于历史检测追溯")
        if resource == "knowledge":
            before = self._get_raw("knowledge", rid)
        pk = cfg["pk"]
        with self.engine.begin() as conn:
            if resource == "knowledge":
                conn.execute(text("DELETE FROM reco_kb_chunk_embeddings WHERE chunk_id IN (SELECT id FROM reco_kb_chunks WHERE document_id = :d)"), {"d": int(rid)})
                conn.execute(text("DELETE FROM reco_kb_chunks WHERE document_id = :d"), {"d": int(rid)})
            row = conn.execute(text(f"DELETE FROM {cfg['table']} WHERE {pk}::text = :rid RETURNING {pk}"), {"rid": str(rid)}).mappings().first()
            if not row:
                _not_found()
            self.audit(conn, admin, f"ops.{resource}.delete", resource, rid, {"deleted": True}, request_id)
        out: dict[str, Any] = {"deleted": True, "id": str(rid)}
        if resource == "knowledge":
            out["reindex"] = self.rebuild_index("knowledge", int(before["dataset_version_id"]), admin["username"])
        return out

    # ------------------------------------------------------------------ special resources
    def _custom_update(self, resource: str, rid: Any, payload: dict[str, Any], admin: dict[str, Any], request_id: str | None) -> dict[str, Any]:
        if resource == "points":
            _bad("请通过积分调整接口修改余额")
        if resource == "settings":
            return self.update_settings(payload if isinstance(payload, dict) else {}, admin, request_id)
        _bad("不支持的修改")
        return {}

    def update_settings(self, payload: dict[str, Any], admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        cfg = RESOURCES["settings"]
        self._require_write(admin, cfg, "edit")
        values = payload.get("values") if isinstance(payload.get("values"), dict) else payload
        if not isinstance(values, dict) or not values:
            _bad("没有可保存的设置")
        now = datetime.now(timezone.utc)
        out: list[dict[str, Any]] = []
        with self.engine.begin() as conn:
            for key, value in values.items():
                row = conn.execute(text("SELECT key, value FROM ops_settings WHERE key = :k"), {"k": key}).mappings().first()
                if not row:
                    continue
                conn.execute(
                    text("UPDATE ops_settings SET value = CAST(:v AS jsonb), updated_by = :u, updated_at = :t WHERE key = :k"),
                    {"v": json.dumps(value, ensure_ascii=False), "u": admin["username"], "t": now, "k": key},
                )
                self.audit(conn, admin, "ops.settings.update", "settings", key, {"before": row["value"], "after": value}, request_id)
                out.append({"key": key, "value": value})
            if not out:
                _bad("未找到可更新的设置项")
        return {"updated": out}

    def _create_questionnaire(self, data: dict[str, Any], admin: dict[str, Any], request_id: str | None) -> dict[str, Any]:
        fields = data.get("fields") or QUESTION_FIELDS
        if not isinstance(fields, list) or not fields:
            _bad("问卷字段必须是非空数组")
        clean_fields = []
        for f in fields:
            if not isinstance(f, dict) or not f.get("key"):
                _bad("每个问卷字段必须包含 key")
            clean_fields.append({"key": str(f["key"]), "label": str(f.get("label") or f["key"]), "type": str(f.get("type") or "single"), "enabled": bool(f.get("enabled", True)), "required": bool(f.get("required", False))})
        with self.engine.begin() as conn:
            mx = int(conn.execute(text("SELECT COALESCE(MAX(id),0) FROM ops_questionnaire_versions")).scalar_one())
            tag = data.get("version_tag") or f"v{mx + 1}"
            if conn.execute(text("SELECT 1 FROM ops_questionnaire_versions WHERE version_tag = :t"), {"t": tag}).first():
                _bad("问卷版本号已存在")
            row = conn.execute(
                text("INSERT INTO ops_questionnaire_versions (version_tag, title, description, fields, status, is_current, created_by) VALUES (:t,:title,:desc,CAST(:fields AS jsonb),'draft',FALSE,:by) RETURNING *"),
                {"t": tag, "title": data.get("title") or "发质检测问卷", "desc": data.get("description") or "", "fields": json.dumps(clean_fields, ensure_ascii=False), "by": admin["username"]},
            ).mappings().one()
            self.audit(conn, admin, "ops.questionnaires.create", "questionnaires", row["id"], {"version_tag": tag, "field_count": len(clean_fields)}, request_id)
        return jsonable(dict(row))

    def publish_questionnaire(self, qid: int, admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        self._require_write(admin, RESOURCES["questionnaires"], "edit")
        with self.engine.begin() as conn:
            target = conn.execute(text("SELECT * FROM ops_questionnaire_versions WHERE id = :id FOR UPDATE"), {"id": int(qid)}).mappings().first()
            if not target:
                _not_found()
            if target.get("is_current") or target.get("status") == "published":
                _bad("该问卷已经是当前版本")
            if target.get("status") != "draft":
                _bad("只有草稿问卷可以发布；已归档历史快照不可重新发布")
            old = conn.execute(text("SELECT id, version_tag FROM ops_questionnaire_versions WHERE is_current = TRUE FOR UPDATE")).mappings().first()
            conn.execute(text("UPDATE ops_questionnaire_versions SET is_current = FALSE, status = CASE WHEN status = 'published' THEN 'archived' ELSE status END WHERE is_current = TRUE"))
            conn.execute(text("UPDATE ops_questionnaire_versions SET is_current = TRUE, status = 'published', published_at = now() WHERE id = :id"), {"id": int(qid)})
            self.audit(conn, admin, "ops.questionnaires.publish", "questionnaires", qid, {"previous": dict(old) if old else None, "new_version": target["version_tag"]}, request_id)
        out = self.get("questionnaires", qid)
        out["active_public_version"] = out["version_tag"]
        return out

    def clone_questionnaire(self, qid: int, admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        """基于任意版本的不可变快照创建下一版草稿，不修改原版本与当前指针。"""
        self._require_write(admin, RESOURCES["questionnaires"], "create")
        with self.engine.begin() as conn:
            source = conn.execute(text("SELECT * FROM ops_questionnaire_versions WHERE id = :id"), {"id": int(qid)}).mappings().first()
            if not source:
                _not_found()
            mx = int(conn.execute(text("SELECT COALESCE(MAX(id), 0) FROM ops_questionnaire_versions")).scalar_one())
            base_tag = str(source["version_tag"])
            tag = f"{base_tag}-draft-{mx + 1}"
            while conn.execute(text("SELECT 1 FROM ops_questionnaire_versions WHERE version_tag = :t"), {"t": tag}).first():
                mx += 1
                tag = f"{base_tag}-draft-{mx + 1}"
            row = conn.execute(
                text(
                    "INSERT INTO ops_questionnaire_versions (version_tag, title, description, fields, status, is_current, created_by) "
                    "VALUES (:t, :title, :desc, CAST(:fields AS jsonb), 'draft', FALSE, :by) RETURNING *"
                ),
                {"t": tag, "title": source["title"], "desc": source.get("description") or "",
                 "fields": json.dumps(source.get("fields") or [], ensure_ascii=False), "by": admin["username"]},
            ).mappings().one()
            self.audit(conn, admin, "ops.questionnaires.clone", "questionnaires", row["id"],
                       {"source_id": qid, "source_version": base_tag, "new_version": tag}, request_id)
        return jsonable(dict(row))

    def adjust_points(self, user_id: str, payload: dict[str, Any], admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        self._require_write(admin, RESOURCES["points"], "edit")
        try:
            amount = int(payload.get("amount"))
        except Exception:
            _bad("调整数量必须是非零整数")
        if amount == 0:
            _bad("调整数量不能为 0")
        note = str(payload.get("note") or "管理员调整").strip()[:200]
        with self.engine.begin() as conn:
            acc = conn.execute(text("SELECT * FROM uc_point_accounts WHERE user_id = :u FOR UPDATE"), {"u": user_id}).mappings().first()
            if not acc:
                _not_found("积分账户不存在")
            after = int(acc["balance"]) + amount
            if after < 0:
                _bad(f"调整后余额不能为负（当前 {acc['balance']}，调整 {amount}）")
            conn.execute(
                text("UPDATE uc_point_accounts SET balance = :b, total_earned = total_earned + :e, total_spent = total_spent + :s, updated_at = now() WHERE user_id = :u"),
                {"b": after, "e": max(amount, 0), "s": max(-amount, 0), "u": user_id},
            )
            ledger_id = conn.execute(
                text("INSERT INTO uc_point_ledger (user_id, amount, balance_after, entry_type, title, ref_type, ref_id, idempotency_key, created_at) VALUES (:u,:a,:b,'admin_adjust',:title,'ops_admin',:by,:key,now()) RETURNING id"),
                {"u": user_id, "a": amount, "b": after, "title": note, "by": admin["username"], "key": f"ops-adjust-{uuid.uuid4().hex}"},
            ).scalar_one()
            self.audit(conn, admin, "ops.points.adjust", "points", user_id, {"amount": amount, "before": int(acc["balance"]), "after": after, "note": note, "ledger_id": str(ledger_id)}, request_id)
        return {"user_id": user_id, "balance": after, "amount": amount, "ledger_id": str(ledger_id)}

    def point_ledger(self, user_id: str, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        with self.engine.connect() as conn:
            total = int(conn.execute(text("SELECT COUNT(*) FROM uc_point_ledger WHERE user_id = :u"), {"u": user_id}).scalar_one())
            rows = conn.execute(
                text("SELECT * FROM uc_point_ledger WHERE user_id = :u ORDER BY created_at DESC LIMIT :n OFFSET :o"),
                {"u": user_id, "n": max(1, min(limit, 200)), "o": max(0, int(offset))},
            ).mappings().all()
        return {"items": [jsonable(dict(r)) for r in rows], "total": total}

    def review_content(self, cid: str, action: str, payload: dict[str, Any], admin: dict[str, Any], request_id: str | None = None) -> dict[str, Any]:
        self._require_write(admin, RESOURCES["content"], "edit")
        before = self.get("content", cid)
        now = datetime.now(timezone.utc)
        note = str(payload.get("note") or "").strip()[:1000]
        new_status = {"approve": "approved", "reject": "rejected", "publish": "published", "offline": "offline"}.get(action)
        if not new_status:
            _bad("未知审核动作")
        if action == "publish" and before.get("status") not in ("approved", "published"):
            _bad("只有审核通过的内容才能发布")
        if action == "publish" and before.get("source") == "assistant" and before.get("status") != "approved":
            _bad("AI 生成内容必须经人工审核通过后方可发布")
        sets = {"status": new_status, "reviewed_by": admin["username"], "review_note": note, "updated_at": now}
        if action == "publish":
            sets["published_at"] = now
        with self.engine.begin() as conn:
            row = conn.execute(text("UPDATE ops_content_items SET status = :status, reviewed_by = :reviewed_by, review_note = :review_note, updated_at = :updated_at" + (", published_at = :published_at" if action == "publish" else "") + " WHERE id = CAST(:id AS uuid) RETURNING *"), {**sets, "id": cid}).mappings().first()
            if not row:
                _not_found()
            self.audit(conn, admin, f"ops.content.{action}", "content", cid, {"before_status": before.get("status"), "after_status": new_status, "note": note}, request_id)
        return jsonable(self.get("content", cid))

    # ------------------------------------------------------------------ integrity helpers
    def _current_version_id(self, dataset_type: str) -> int | None:
        with self.engine.connect() as conn:
            return conn.execute(text("SELECT id FROM reco_dataset_versions WHERE dataset_type = :t AND is_current = TRUE AND status = 'published' ORDER BY id DESC LIMIT 1"), {"t": dataset_type}).scalar_one_or_none()

    def _validate_reco(self, weights: Any, diversity: Any) -> None:
        if not isinstance(weights, dict) or not weights:
            _bad("权重必须是非空对象")
        from app.recommendation.constants import DIMENSIONS
        unknown = set(weights) - set(DIMENSIONS)
        if unknown:
            _bad(f"未知权重维度：{', '.join(sorted(unknown))}")
        for k, v in weights.items():
            if not isinstance(v, (int, float)) or v < 0:
                _bad(f"权重 {k} 必须是非负数字")
        if sum(float(v) for v in weights.values()) <= 0:
            _bad("权重之和必须大于 0")
        if diversity is not None and not isinstance(diversity, dict):
            _bad("多样性约束必须是对象")
        if isinstance(diversity, dict):
            for k in ("max_per_brand", "max_per_category"):
                if k in diversity and (not isinstance(diversity[k], int) or diversity[k] < 1):
                    _bad(f"{k} 必须是正整数")
            if "similarity_threshold" in diversity and (not isinstance(diversity["similarity_threshold"], (int, float)) or not 0 <= float(diversity["similarity_threshold"]) <= 1):
                _bad("similarity_threshold 必须在 0 到 1 之间")

    def _product_search_text(self, p: dict[str, Any]) -> str:
        parts = [p.get("name"), p.get("brand"), p.get("brand_code"), p.get("category"), p.get("description"), p.get("claim_text"), p.get("usage"), p.get("cautions")]
        for k in ("target_hair_types", "target_scalp_types", "efficacy_tags", "free_from", "cautions_tags"):
            v = p.get(k) or []
            if isinstance(v, list):
                parts.append(" ".join(str(x) for x in v))
        return " ".join(str(x) for x in parts if x)

    def product_completeness(self, p: dict[str, Any]) -> dict[str, Any]:
        checks = [
            ("商品名称", bool(p.get("name"))), ("品牌", bool(p.get("brand"))), ("品类", bool(p.get("category"))),
            ("价格", p.get("price_cents") not in (None, 0)), ("规格", bool(p.get("net_content_ml"))),
            ("商品描述", bool(p.get("description"))), ("适用发质", bool(p.get("target_hair_types"))),
            ("适用头皮", bool(p.get("target_scalp_types"))), ("功效标签", bool(p.get("efficacy_tags"))),
            ("使用方法", bool(p.get("usage"))), ("注意事项", bool(p.get("cautions"))),
            ("购买链接", bool(p.get("purchase_url"))),
        ]
        missing = [label for label, ok in checks if not ok]
        score = int(round(100 * (len(checks) - len(missing)) / len(checks)))
        return {"score": score, "missing": missing, "level": "good" if score >= 80 else ("warn" if score >= 60 else "poor")}

    # ------------------------------------------------------------------ vector sync
    def rebuild_index(self, dataset_type: str, version_id: int, actor: str) -> dict[str, Any]:
        from app.recommendation.db import RecoDatabase
        from app.recommendation.indexing import IndexManager
        db = RecoDatabase(self.database_url, pool_size=1, max_overflow=0)
        try:
            return jsonable(IndexManager(db).rebuild(dataset_type, int(version_id), actor=actor))
        finally:
            db.dispose()

    def revectorize_knowledge_document(self, doc_id: int, admin: dict[str, Any] | None = None, request_id: str | None = None) -> dict[str, Any]:
        from app.recommendation.db import RecoDatabase

        with self.engine.connect() as conn:
            doc = conn.execute(text("SELECT * FROM reco_kb_documents WHERE id = :id"), {"id": doc_id}).mappings().first()
        if not doc:
            _not_found("知识文档不存在")
        doc = dict(doc)
        section_path = f"{doc['title']} > {doc['section']}" if doc.get("section") else doc["title"]
        chunks = chunk_text(doc["content"], max_chars=CHUNK_MAX_CHARS, overlap=CHUNK_OVERLAP)
        payloads = []
        for c in chunks:
            payloads.append({
                "index": c.index, "content": c.content, "char_count": c.char_count, "hash": sha256_text(c.content),
                "search_text": build_chunk_search_text(KB_LABELS[doc["kb_code"]], doc["title"], section_path, list(doc.get("tags") or []), c.content),
                "embed_text": chunk_doc_text(doc, c.content, section_path),
            })
        settings = get_reco_settings()
        embedder = build_embedder(settings)
        vectors: list[list[float]] = []
        texts = [p["embed_text"] for p in payloads]
        for i in range(0, len(texts), 16):
            vectors.extend(embedder.embed(texts[i:i + 16]))
        if len(vectors) != len(payloads):
            raise RuntimeError("Embedding 返回数量与分块数量不一致")
        info = embedder.info.to_dict()
        review_status = doc.get("review_status") or "approved"
        if review_status not in ("approved", "pending", "rejected", "needs_changes"):
            review_status = "pending"
        with self.engine.begin() as conn:
            old_ids = [r[0] for r in conn.execute(text("SELECT id FROM reco_kb_chunks WHERE document_id = :d"), {"d": doc_id}).all()]
            if old_ids:
                conn.execute(text("DELETE FROM reco_kb_chunk_embeddings WHERE chunk_id = ANY(:ids)"), {"ids": old_ids})
                conn.execute(text("DELETE FROM reco_kb_chunks WHERE document_id = :d"), {"d": doc_id})
            new_ids: list[int] = []
            for p in payloads:
                cid = conn.execute(
                    text("INSERT INTO reco_kb_chunks (document_id, dataset_version_id, kb_code, doc_uid, chunk_index, section_path, content, char_count, content_hash, review_status, is_active, search_text) VALUES (:doc_id,:v,:kb,:uid,:idx,:sp,:content,:chars,:hash,:rs,:active,:st) RETURNING id"),
                    {"doc_id": doc_id, "v": doc["dataset_version_id"], "kb": doc["kb_code"], "uid": doc["doc_uid"], "idx": p["index"], "sp": section_path[:240], "content": p["content"], "chars": p["char_count"], "hash": p["hash"], "rs": review_status, "active": bool(doc.get("is_active", True)), "st": p["search_text"]},
                ).scalar_one()
                new_ids.append(int(cid))
            em_infos = [{"cid": cid, "provider": info["provider"], "model": info["model"], "dim": info["dimension"], "demo": info["is_demo_vector"], "semantic": info["semantic"], "hash": p["hash"], "vec": "[" + ",".join(f"{x:.7g}" for x in vec) + "]"} for cid, p, vec in zip(new_ids, payloads, vectors)]
            if em_infos:
                conn.execute(
                    text("INSERT INTO reco_kb_chunk_embeddings (chunk_id, provider, model, dimension, is_demo_vector, semantic, content_hash, embedding) VALUES (:cid,:provider,:model,:dim,:demo,:semantic,:hash,CAST(:vec AS vector))"),
                    em_infos,
                )
            if admin:
                self.audit(conn, admin, "ops.knowledge.revectorize", "knowledge", doc_id, {"chunks": len(new_ids), "embedding": info}, request_id)
        rebuild = self.rebuild_index("knowledge", int(doc["dataset_version_id"]), (admin or {}).get("username", "system"))
        verification: dict[str, Any] = {"performed": False, "reason": "文档未审核通过或未启用，检索不会返回"}
        if review_status == "approved" and doc.get("is_active", True):
            query = re.sub(r"[\[\]【】《》()（）#*_`]", " ", str(doc["title"])).strip()[:16] or str(doc["title"])[:16]
            db = RecoDatabase(self.database_url, pool_size=1, max_overflow=0)
            try:
                searcher = KnowledgeSearchService(RecoRepository(db), settings, embedder)
                res = searcher.search(query, kb_code=doc["kb_code"], top_k=5)
                hit = next((r for r in res["results"] if r["doc_uid"] == doc["doc_uid"]), None)
                verification = {"performed": True, "query": query, "hit": hit is not None, "returned": len(res["results"]), "mode": res["retrieval"]["mode"], "degraded": res["retrieval"]["degraded"], "top": [{"doc_uid": r["doc_uid"], "title": r["title"], "sources": r["sources"]} for r in res["results"][:3]]}
            finally:
                db.dispose()
        result = {"chunks": len(new_ids), "embedding": info, "index": rebuild, "verification": verification}
        return jsonable(result)


def _is_uuid(s: str) -> bool:
    try:
        uuid.UUID(s)
        return True
    except Exception:
        return False
