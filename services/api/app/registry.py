"""统一模型管理：模型版本登记、默认版本切换与调用审计。

- 文本（DeepSeek V4 Flash 优先）、视觉、Embedding 三类模型独立登记、独立切换；
- 版本切换通过 gateway.apply_model_override 立即生效（复用已配置 provider 的 base_url / api_key，仅切换模型 ID）；
- 所有切换都会写入 ai_model_versions 并记录 activated_at / retired_at，可追溯到调用方。
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from .ai.gateway import AIGateway, Endpoint
from .db import Database
from .models import ModelVersion

MODALITIES = ("text", "vision", "embedding")


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


class ModelRegistry:
    def __init__(self, db: Database, gateway: AIGateway):
        self.db = db
        self.gateway = gateway

    def ensure_seeded(self) -> int:
        """把当前配置端点的模型登记为 active/default 版本（幂等）。"""
        created = 0
        with self.db.session() as session:
            for modality in MODALITIES:
                for ep in self.gateway.configured_endpoints(modality):
                    if ep.is_fallback:
                        continue
                    exists = session.scalars(
                        select(ModelVersion).where(
                            ModelVersion.modality == modality,
                            ModelVersion.provider == ep.provider,
                            ModelVersion.model == ep.model,
                        )
                    ).first()
                    if exists is not None:
                        continue
                    session.add(
                        ModelVersion(
                            modality=modality,
                            provider=ep.provider,
                            model=ep.model,
                            version_label=f"{ep.model}@config",
                            status="active",
                            is_default=True,
                            notes="由服务配置自动登记；接口格式 OpenAI-compatible chat/completions / embeddings",
                            activated_at=datetime.now(timezone.utc),
                        )
                    )
                    created += 1
            session.commit()
        # 第十一阶段：重启/新 worker 启动时按数据库记录的默认版本回灌网关，
        # 避免管理端切换过的模型在其他 worker 或重启后静默回退到配置默认值。
        self.sync_defaults()
        return created

    def sync_defaults(self) -> list[str]:
        """按数据库中的 is_default/active 记录同步本进程网关主模型，返回已应用的 'modality:model' 列表。"""
        applied: list[str] = []
        with self.db.session() as session:
            rows = session.scalars(
                select(ModelVersion).where(ModelVersion.is_default.is_(True), ModelVersion.status == "active")
            ).all()
            defaults: dict[str, ModelVersion] = {}
            for row in rows:
                def _ts(value):
                    if value is None:
                        return 0.0
                    if value.tzinfo is None:
                        value = value.replace(tzinfo=timezone.utc)
                    return value.timestamp()

                current = defaults.get(row.modality)
                if current is None or _ts(row.activated_at) > _ts(current.activated_at):
                    defaults[row.modality] = row
            for modality, row in defaults.items():
                current_primary = next(
                    (ep for ep in self.gateway._all.get(modality, []) if not ep.is_fallback), None
                )
                if current_primary is not None and current_primary.provider == row.provider and current_primary.model == row.model:
                    continue
                try:
                    ep = self.gateway.apply_model_override(modality, row.provider, row.model)
                    applied.append(f"{modality}:{ep.model}")
                except ValueError:
                    # 当前 worker 未配置该 provider 的凭证：保持配置默认值，由管理端可见 applied 状态说明。
                    continue
        return applied

    def list_versions(self, modality: str | None = None) -> list[dict]:
        with self.db.session() as session:
            stmt = select(ModelVersion).order_by(ModelVersion.modality, ModelVersion.created_at)
            if modality:
                stmt = stmt.where(ModelVersion.modality == modality)
            rows = session.scalars(stmt).all()
            return [self._public(r) for r in rows]

    def register(self, *, modality: str, provider: str, model: str, version_label: str, notes: str = "") -> dict:
        if modality not in MODALITIES:
            raise ValueError(f"未知模型模态：{modality}")
        with self.db.session() as session:
            row = ModelVersion(
                modality=modality,
                provider=provider,
                model=model,
                version_label=version_label,
                status="candidate",
                is_default=False,
                notes=notes,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return self._public(row)

    def activate(self, version_id: str) -> dict:
        """把候选版本切换为某模态的默认版本，并立即作用到 gateway。"""
        with self.db.session() as session:
            row = session.get(ModelVersion, version_id)
            if row is None:
                raise ValueError("模型版本不存在")
            modality = row.modality
            provider = row.provider
            model = row.model
        ep = self.gateway.apply_model_override(modality, provider, model)
        now = datetime.now(timezone.utc)
        with self.db.session() as session:
            rows = session.scalars(select(ModelVersion).where(ModelVersion.modality == modality)).all()
            for other in rows:
                if other.id != version_id and other.is_default:
                    other.is_default = False
                    if other.status == "active":
                        other.status = "retired"
                        other.retired_at = now
            row = session.get(ModelVersion, version_id)
            row.status = "active"
            row.is_default = True
            row.activated_at = now
            row.retired_at = None
            session.commit()
            result = self._public(row)
        result["applied"] = {"modality": modality, "provider": ep.provider, "model": ep.model}
        result["applied"]["scope"] = "current_worker"
        result["applied"]["sync_note"] = "已立即应用到当前 worker；其他 worker 会在周期同步/重启时按数据库默认版本生效"
        return result

    def retire(self, version_id: str) -> dict:
        with self.db.session() as session:
            row = session.get(ModelVersion, version_id)
            if row is None:
                raise ValueError("模型版本不存在")
            if row.is_default:
                raise ValueError("当前默认版本不可停用；请先切换到其他版本")
            row.status = "retired"
            row.retired_at = datetime.now(timezone.utc)
            session.commit()
            return self._public(row)

    @staticmethod
    def _public(row: ModelVersion) -> dict:
        return {
            "id": row.id,
            "modality": row.modality,
            "provider": row.provider,
            "model": row.model,
            "version_label": row.version_label,
            "status": row.status,
            "is_default": row.is_default,
            "notes": row.notes,
            "created_at": _iso(row.created_at),
            "activated_at": _iso(row.activated_at),
            "retired_at": _iso(row.retired_at),
        }
