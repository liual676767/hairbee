"""发小蜜 HairBee · 第四阶段推荐域独立配置。

所有可变参数通过 `RECO_` 前缀的环境变量或 `services/api/.env` 读取；
未配置真实 Embedding 时默认使用「本地哈希向量（local_hash，非语义模型）」，
并在所有响应中明确标注 `semantic=false / is_demo_vector=true`，绝不冒充真实语义向量。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = SERVICE_DIR.parents[1]

DEFAULT_DATABASE_URL = "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee"
DEFAULT_REDIS_URL = "redis://127.0.0.1:56379/0"


class RecoSettings(BaseSettings):
    """推荐/知识库/商品库模块配置（环境变量前缀 RECO_）。"""

    model_config = SettingsConfigDict(
        env_prefix="RECO_",
        env_file=str(SERVICE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str = Field(default=DEFAULT_DATABASE_URL)
    db_pool_size: int = Field(default=5)
    db_max_overflow: int = Field(default=5)
    db_connect_timeout_seconds: int = Field(default=5)

    redis_url: str = Field(default=DEFAULT_REDIS_URL)
    cache_enabled: bool = Field(default=True)
    cache_ttl_seconds: int = Field(default=300)

    # 独立管理鉴权（独立运行模式）。未配置时管理端接口 fail-closed 返回 503。
    # 合并到主服务后应由统一 JWT/权限中间件替换，见交接文档。
    admin_token: str = Field(default="")

    # Embedding 适配器：local_hash（离线演示/测试，明确非语义）| openai_compatible（真实模型）
    embedding_provider: str = Field(default="local_hash")
    embedding_api_key: str = Field(default="")
    embedding_base_url: str = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1")
    embedding_model: str = Field(default="text-embedding-v3")
    embedding_dim: int = Field(default=1024)
    embedding_timeout_seconds: float = Field(default=30.0)

    demo_dataset_dir: Path = Field(default=PROJECT_ROOT / "data" / "demo" / "recommendation")
    knowledge_dataset_dir: Path = Field(default=PROJECT_ROOT / "data" / "knowledge" / "recommendation")
    migrations_dir: Path = Field(default=SERVICE_DIR / "migrations" / "reco")

    default_limit: int = Field(default=3)
    max_limit: int = Field(default=10)
    recall_vector_k: int = Field(default=24)
    recall_lexical_k: int = Field(default=24)
    default_max_per_brand: int = Field(default=1)
    default_max_per_category: int = Field(default=2)
    diversity_similarity_threshold: float = Field(default=0.85)
    diversity_relax_brand_by: int = Field(default=1)

    @field_validator("demo_dataset_dir", "knowledge_dataset_dir", "migrations_dir", mode="before")
    @classmethod
    def _expand_path(cls, value: Any) -> Any:
        if isinstance(value, str) and value:
            return Path(value).expanduser()
        return value

    @property
    def embedding_config_label(self) -> str:
        return f"{self.embedding_provider}:{self.embedding_model}"


@lru_cache
def get_reco_settings() -> RecoSettings:
    return RecoSettings()
