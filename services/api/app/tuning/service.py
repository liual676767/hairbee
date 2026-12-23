"""训练样本治理服务：导入 → 脱敏 → 质量检查 → 人工审核 → 标签 → 划分 → 版本 → JSONL 导出 → 评测对比。"""
from __future__ import annotations

import hashlib
import json
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select

from ..ai.contracts import (
    ContentOutput,
    HairProfileOutput,
    OrchestratorOutput,
    RecommendationOutput,
    VisionOutput,
)
from ..config import PROJECT_ROOT
from ..db import Database
from ..models import TuningDataset, TuningSample

TASK_TYPES = ("orchestrator", "vision", "hair_profile", "recommendation", "content", "cross_validation")
TASK_LABELS = {
    "orchestrator": "总控规划",
    "vision": "视觉观察",
    "hair_profile": "发质档案",
    "recommendation": "护理建议",
    "content": "养护内容",
    "cross_validation": "双模态交叉验证",
}
TASK_VALIDATORS = {
    "orchestrator": OrchestratorOutput,
    "vision": VisionOutput,
    "hair_profile": HairProfileOutput,
    "recommendation": RecommendationOutput,
    "content": ContentOutput,
}
TASK_SYSTEM = {
    "orchestrator": "你是发小蜜总控智能体，负责理解用户意图、拆解任务并规划视觉、档案、建议、内容四个阶段；只输出严格合法的 JSON。",
    "vision": "你是发小蜜视觉观察智能体，只描述照片中可见的头皮与发丝特征并说明局限，不做医学诊断；只输出严格合法的 JSON。",
    "hair_profile": "你是发小蜜发质档案智能体，融合问卷与照片可见证据，标注矛盾与信息缺口，不强行下结论；只输出严格合法的 JSON。",
    "recommendation": "你是发小蜜护理建议智能体，只依据给定知识与规则给出非医疗化的日常护理建议；只输出严格合法的 JSON。",
    "content": "你是发小蜜内容智能体，依据已有档案与建议生成温和、准确、无绝对化用语的 7 日养护内容；只输出严格合法的 JSON。",
    "cross_validation": "你是发小蜜双模态交叉验证智能体，只比较问卷自述与照片可见表现是否一致，矛盾或证据不足时提出补充问题；只输出严格合法的 JSON。",
}

PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "mobile_phone": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"),
    "id_card": re.compile(r"(?<!\d)\d{17}[\dXx](?![\dXx])"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "bank_card": re.compile(r"(?<!\d)\d{16,19}(?!\d)"),
    "url": re.compile(r"https?://[^\s\"'<>]+"),
    "wechat_or_qq": re.compile(r"(?:微信|VX|vx|QQ|qq|扣扣)\s*[:：号]?\s*[A-Za-z0-9_-]{5,20}"),
}
PII_PLACEHOLDER = {
    "mobile_phone": "[PHONE]",
    "id_card": "[ID_CARD]",
    "email": "[EMAIL]",
    "bank_card": "[BANK_CARD]",
    "url": "[URL]",
    "wechat_or_qq": "[CONTACT]",
}
# 常见姓名/昵称在自由文本中难以可靠识别，这里只做保守兜底：字段名含 name/nickname 的字符串整体替换
NAME_KEYS = {"nickname", "name", "real_name", "full_name", "username", "contact", "phone", "mobile", "email", "address"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scan_pii(value: Any, path: str = "") -> list[dict[str, Any]]:
    """递归扫描 JSON 中的疑似个人信息，只返回类型、路径与数量，不返回原值。"""
    findings: list[dict[str, Any]] = []
    if isinstance(value, str):
        for kind, pattern in PII_PATTERNS.items():
            hits = pattern.findall(value)
            if hits:
                findings.append({"type": kind, "field": path or "$", "count": len(hits)})
        if path.split(".")[-1].split("[")[0].lower() in NAME_KEYS and value.strip():
            findings.append({"type": "name_or_contact_field", "field": path or "$", "count": 1})
    elif isinstance(value, dict):
        for k, v in value.items():
            findings.extend(scan_pii(v, f"{path}.{k}" if path else str(k)))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            findings.extend(scan_pii(item, f"{path}[{i}]" if path and not path.endswith("]") else f"{path}[{i}]"))
    return findings


def desensitize(value: Any, key: str | None = None) -> Any:
    """确定性脱敏：手机号/身份证/邮箱/银行卡/URL/联系方式 → 占位符；敏感字段名 → 占位符。"""
    if isinstance(value, str):
        if key and key.lower() in NAME_KEYS:
            return f"[{key.upper()}]"
        out = value
        for kind, pattern in PII_PATTERNS.items():
            out = pattern.sub(PII_PLACEHOLDER[kind], out)
        return out
    if isinstance(value, dict):
        return {k: desensitize(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [desensitize(item, key) for item in value]
    return value


def quality_check(task_type: str, input_data: Any, output_data: Any) -> dict[str, Any]:
    issues: list[str] = []
    if task_type not in TASK_TYPES:
        issues.append(f"未知任务类型：{task_type}")
    if not isinstance(input_data, dict) or not input_data:
        issues.append("input 必须是非空 JSON 对象")
    if not isinstance(output_data, dict) or not output_data:
        issues.append("output 必须是非空 JSON 对象")
    validator = TASK_VALIDATORS.get(task_type)
    if validator is not None and isinstance(output_data, dict) and output_data:
        try:
            validator.model_validate(output_data)
        except ValidationError as exc:
            errs = "; ".join(f"{'.'.join(str(x) for x in e.get('loc', ()))}: {e.get('msg', '')}" for e in exc.errors()[:5])
            issues.append(f"output 不符合 {task_type} 结构化契约：{errs}")
    if task_type == "cross_validation" and isinstance(output_data, dict):
        for key in ("overall", "topics", "summary"):
            if key not in output_data:
                issues.append(f"cross_validation 输出缺少 {key}")
    if isinstance(output_data, dict):
        text = _canonical(output_data)
        for bad in ("根治", "治愈", "100%", "最有效", "保证生发"):
            if bad in text:
                issues.append(f"输出包含违规绝对化/医疗化用语：{bad}")
    return {"passed": len(issues) == 0, "issues": issues}


class TuningService:
    def __init__(self, db: Database, *, data_root: Path | None = None):
        self.db = db
        self.data_root = (data_root or (PROJECT_ROOT / "data" / "tuning")).resolve()

    # ---------------------------------------------------------------- ingest
    def ingest(
        self,
        *,
        task_type: str,
        input_data: Any,
        output_data: Any,
        authorization_ref: str,
        authorized_by: str,
        consent_personal_data: bool,
        source_analysis_id: str | None = None,
        labels: dict[str, Any] | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        """导入一条训练样本。必须有书面授权引用与用户同意记录；入库前自动脱敏并做质量检查。"""
        if task_type not in TASK_TYPES:
            raise ValueError(f"未知任务类型：{task_type}")
        if not str(authorization_ref).strip() or not str(authorized_by).strip():
            raise ValueError("缺少训练数据授权：必须提供 authorization_ref 与 authorized_by")
        if not consent_personal_data:
            raise ValueError("缺少用户对个人数据用于模型优化/训练的明确同意（consent_personal_data=false 拒绝入库）")
        findings_before = scan_pii({"input": input_data, "output": output_data})
        clean_input = desensitize(input_data)
        clean_output = desensitize(output_data)
        findings_after = scan_pii({"input": clean_input, "output": clean_output})
        quality = quality_check(task_type, clean_input, clean_output)
        content_sha = _sha256(_canonical({"task_type": task_type, "input": clean_input, "output": clean_output}))
        with self.db.session() as session:
            existing = session.scalars(select(TuningSample).where(TuningSample.content_sha256 == content_sha)).first()
            if existing is not None:
                return self._public(existing) | {"duplicate": True}
            stored_labels = dict(labels or {}) if isinstance(labels, dict) else {"tags": list(labels or [])}
            if str(notes).strip():
                stored_labels.setdefault("notes", str(notes)[:300])
            row = TuningSample(
                source_analysis_id=source_analysis_id,
                task_type=task_type,
                input_json=clean_input,
                output_json=clean_output,
                authorization_ref=str(authorization_ref)[:120],
                authorized_by=str(authorized_by)[:60],
                consent_personal_data=True,
                desensitized=True,
                pii_findings={"before": findings_before, "after": findings_after},
                quality_report=quality,
                review_status="pending",
                labels=stored_labels,
                content_sha256=content_sha,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return self._public(row) | {"duplicate": False}

    # ---------------------------------------------------------------- review
    def review(
        self,
        sample_id: str,
        *,
        decision: str,
        reviewer: str,
        labels: dict[str, Any] | None = None,
        note: str = "",
    ) -> dict[str, Any]:
        if decision not in ("approve", "reject"):
            raise ValueError("decision 只能是 approve 或 reject")
        if not str(reviewer).strip():
            raise ValueError("缺少审核人 reviewer")
        with self.db.session() as session:
            row = session.get(TuningSample, sample_id)
            if row is None:
                raise ValueError("样本不存在")
            if decision == "approve":
                if not row.quality_report.get("passed"):
                    raise ValueError("质量检查未通过的样本不能被审核通过")
                if (row.pii_findings or {}).get("after"):
                    raise ValueError("脱敏后仍检出疑似个人信息，需先修复脱敏规则")
                row.review_status = "approved"
            else:
                row.review_status = "rejected"
            row.reviewer = str(reviewer)[:60]
            row.review_note = str(note)[:300]
            merged = dict(row.labels or {})
            merged.update(labels or {})
            row.labels = merged
            row.updated_at = _now()
            session.commit()
            session.refresh(row)
            return self._public(row)

    def list_samples(
        self,
        *,
        status: str | None = None,
        task_type: str | None = None,
        dataset_version: str | None = None,
    ) -> list[dict[str, Any]]:
        with self.db.session() as session:
            stmt = select(TuningSample).order_by(TuningSample.created_at.desc())
            if status:
                stmt = stmt.where(TuningSample.review_status == status)
            if task_type:
                stmt = stmt.where(TuningSample.task_type == task_type)
            if dataset_version:
                stmt = stmt.where(TuningSample.dataset_version == dataset_version)
            return [self._public(r) for r in session.scalars(stmt).all()]

    # ---------------------------------------------------------------- split / version
    def build_dataset(
        self,
        *,
        version: str,
        name: str = "",
        seed: int = 42,
        train_ratio: float = 0.8,
        task_types: list[str] | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        """从 approved 样本构建带版本的数据集，按任务类型分层确定性划分训练集/验证集。"""
        if not re.fullmatch(r"[A-Za-z0-9._-]{3,60}", version or ""):
            raise ValueError("数据集版本号只能包含字母、数字、点、下划线与连字符（3–60 位）")
        if not (0.5 <= train_ratio <= 0.95):
            raise ValueError("train_ratio 必须在 0.5 到 0.95 之间")
        with self.db.session() as session:
            if session.scalars(select(TuningDataset).where(TuningDataset.version == version)).first() is not None:
                raise ValueError("数据集版本号已存在")
            stmt = select(TuningSample).where(
                TuningSample.review_status == "approved",
                TuningSample.desensitized.is_(True),
                TuningSample.consent_personal_data.is_(True),
            )
            if task_types:
                stmt = stmt.where(TuningSample.task_type.in_(task_types))
            samples = list(session.scalars(stmt.order_by(TuningSample.created_at, TuningSample.id)).all())
            if len(samples) < 2:
                raise ValueError("可用已审核样本不足（至少 2 条）")
            by_task: dict[str, list[TuningSample]] = {}
            for s in samples:
                by_task.setdefault(s.task_type, []).append(s)
            split_ids: dict[str, list[str]] = {"train": [], "validation": []}
            for task, items in sorted(by_task.items()):
                rng = random.Random(f"{seed}:{task}")
                shuffled = list(items)
                rng.shuffle(shuffled)
                n = len(shuffled)
                n_val = max(1, int(round(n * (1 - train_ratio)))) if n >= 2 else 0
                n_val = min(n_val, max(0, n - 1))
                split_ids["validation"].extend(x.id for x in shuffled[:n_val])
                split_ids["train"].extend(x.id for x in shuffled[n_val:])
            for split, ids in split_ids.items():
                for sample_id in ids:
                    row = session.get(TuningSample, sample_id)
                    row.split = split
                    row.dataset_version = version
                    row.updated_at = _now()
            counts = {
                "total": len(split_ids["train"]) + len(split_ids["validation"]),
                "train": len(split_ids["train"]),
                "validation": len(split_ids["validation"]),
                "by_task": {
                    task: {
                        "train": sum(1 for i in split_ids["train"] if next(s for s in items if s.id == i).task_type == task),
                        "validation": sum(1 for i in split_ids["validation"] if next(s for s in items if s.id == i).task_type == task),
                    }
                    for task, items in sorted(by_task.items())
                },
            }
            manifest = {
                "version": version,
                "name": name or f"hairbee-tuning-{version}",
                "seed": seed,
                "train_ratio": train_ratio,
                "counts": counts,
                "sample_ids": split_ids,
                "created_at": _iso(_now()),
                "format": "DeepSeek chat fine-tuning messages JSONL",
                "trained": False,
                "disclaimer": "本数据集仅完成样本治理与格式导出，未执行任何真实训练；微调能力以 DeepSeek 开放平台/供应商支持为准。",
            }
            dataset = TuningDataset(
                version=version,
                name=manifest["name"],
                seed=seed,
                split_config={"train_ratio": train_ratio, "seed": seed, "task_types": task_types or list(by_task)},
                counts=counts,
                sample_ids=split_ids,
                manifest_sha256=_sha256(_canonical({"sample_ids": split_ids, "counts": counts})),
                status="ready",
                notes=str(notes)[:300],
            )
            session.add(dataset)
            session.commit()
            session.refresh(dataset)
            return self._dataset_public(dataset)

    def export_jsonl(self, version: str) -> dict[str, Any]:
        """把数据集导出为 train.jsonl / validation.jsonl + manifest.json（DeepSeek/OpenAI chat messages 格式）。"""
        with self.db.session() as session:
            dataset = session.scalars(select(TuningDataset).where(TuningDataset.version == version)).first()
            if dataset is None:
                raise ValueError("数据集版本不存在")
            split_ids = dict(dataset.sample_ids or {})
            out_dir = (self.data_root / version).resolve()
            out_dir.mkdir(parents=True, exist_ok=True)
            files: dict[str, dict[str, Any]] = {}
            for split in ("train", "validation"):
                ids = split_ids.get(split) or []
                lines: list[str] = []
                for sample_id in ids:
                    row = session.get(TuningSample, sample_id)
                    if row is None or row.review_status != "approved":
                        raise ValueError("数据集包含未审核通过的样本，拒绝导出")
                    record = {
                        "messages": [
                            {"role": "system", "content": TASK_SYSTEM[row.task_type]},
                            {
                                "role": "user",
                                "content": "请按系统提示词完成任务，输入 JSON：\n" + _canonical(row.input_json),
                            },
                            {"role": "assistant", "content": _canonical(row.output_json)},
                        ],
                        "metadata": {
                            "sample_id": row.id,
                            "task_type": row.task_type,
                            "labels": row.labels or {},
                            "dataset_version": version,
                            "split": split,
                        },
                    }
                    lines.append(_canonical(record))
                path = out_dir / f"{split}.jsonl"
                path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
                files[split] = {
                    "path": str(path),
                    "records": len(lines),
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            manifest = {
                "dataset": self._dataset_public(dataset),
                "files": files,
                "format": "DeepSeek chat fine-tuning messages JSONL",
                "trained": False,
                "disclaimer": "仅导出训练格式；尚未调用任何训练/微调接口，不代表已微调模型。真实微调需确认 DeepSeek 平台开放能力、权重与授权后另行执行并记录。",
                "exported_at": _iso(_now()),
            }
            manifest_path = out_dir / "manifest.json"
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            dataset.jsonl_dir = str(out_dir)
            session.commit()
            return manifest | {"manifest_path": str(manifest_path)}

    def list_datasets(self) -> list[dict[str, Any]]:
        with self.db.session() as session:
            rows = session.scalars(select(TuningDataset).order_by(TuningDataset.created_at.desc())).all()
            return [self._dataset_public(r) for r in rows]

    def record_evaluation_comparison(self, version: str, comparison: dict[str, Any]) -> dict[str, Any]:
        """记录 base vs candidate 的评测对比；没有真实训练产物时 trained 恒为 False。"""
        with self.db.session() as session:
            dataset = session.scalars(select(TuningDataset).where(TuningDataset.version == version)).first()
            if dataset is None:
                raise ValueError("数据集版本不存在")
            payload = {
                "recorded_at": _iso(_now()),
                "note": "未执行真实微调时的评测对比只反映基线版本，不能宣称微调收益。",
                **dict(comparison or {}),
                # 强制覆盖：未接入真实训练执行器前，任何调用方都不能写入 trained=True。
                "trained": False,
            }
            dataset.evaluation_comparison = payload
            session.commit()
            return payload

    @staticmethod
    def _public(row: TuningSample) -> dict[str, Any]:
        return {
            "id": row.id,
            "task_type": row.task_type,
            "task_label": TASK_LABELS.get(row.task_type, row.task_type),
            "source_analysis_id": row.source_analysis_id,
            "authorization_ref": row.authorization_ref,
            "authorized_by": row.authorized_by,
            "consent_personal_data": row.consent_personal_data,
            "desensitized": row.desensitized,
            "pii_findings": row.pii_findings or {},
            "quality_report": row.quality_report or {},
            "review_status": row.review_status,
            "reviewer": row.reviewer,
            "review_note": row.review_note,
            "labels": row.labels or {},
            "split": row.split,
            "dataset_version": row.dataset_version,
            "content_sha256": row.content_sha256,
            "input": row.input_json,
            "output": row.output_json,
            "created_at": _iso(row.created_at),
            "updated_at": _iso(row.updated_at),
        }

    @staticmethod
    def _dataset_public(dataset: TuningDataset) -> dict[str, Any]:
        return {
            "version": dataset.version,
            "name": dataset.name,
            "seed": dataset.seed,
            "split_config": dataset.split_config or {},
            "counts": dataset.counts or {},
            "manifest_sha256": dataset.manifest_sha256,
            "jsonl_dir": dataset.jsonl_dir,
            "evaluation_comparison": dataset.evaluation_comparison or {},
            "status": dataset.status,
            "notes": dataset.notes,
            "created_at": _iso(dataset.created_at),
            "trained": False,
        }
