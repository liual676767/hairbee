"""发小蜜 HairBee 应用配置。

所有外部模型密钥只从环境变量 / 本地 .env 读取，不写入代码仓库。
未配置的模型在运行时明确标记为 unconfigured，绝不伪造模型输出。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
WEB_DIR = PROJECT_ROOT / "apps" / "web"
PROMPTS_DIR = Path(__file__).resolve().parent / "ai" / "prompts"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "hairbee.db"

# 单价仅作为可覆盖的计费模板（人民币 / 百万 tokens）。请以各厂商最新账单为准，
# 通过 AI_PRICING_JSON 覆盖。未匹配到单价的模型 cost 记为 0 且 pricing_configured=false。
DEFAULT_PRICING: dict[str, dict[str, float]] = {
    # DeepSeek 官方 /models 实际返回的 V4 Flash 模型 ID 为 deepseek-flash
    # （2026-12-23 实测）；旧别名保留用于历史记录重算。
    "deepseek-flash": {"input_per_million": 2.0, "output_per_million": 8.0},
    "deepseek-v4-flash": {"input_per_million": 2.0, "output_per_million": 8.0},
    "deepseek-chat": {"input_per_million": 2.0, "output_per_million": 8.0},
    "deepseek-reasoner": {"input_per_million": 4.0, "output_per_million": 16.0},
    "qwen-vl-max": {"input_per_million": 3.0, "output_per_million": 9.0},
    "qwen2.5-vl-72b-instruct": {"input_per_million": 3.0, "output_per_million": 9.0},
    "text-embedding-v3": {"input_per_million": 0.5, "output_per_million": 0.0},
}


class Settings(BaseSettings):
    """运行时配置。环境变量名见 .env.example。"""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
        case_sensitive=False,
    )

    app_name: str = "发小蜜 HairBee API"
    app_version: str = "3.0.0"
    app_env: str = Field(default="development", validation_alias="APP_ENV")
    # 第十阶段管理端接口（模型版本 / 评测样本 / 训练样本治理）的独立管理令牌。
    # 未配置时管理端接口 fail-closed 返回 503，避免管理操作在无鉴权下暴露。
    admin_token: str = Field(default="", validation_alias="ADMIN_TOKEN")
    # 统一技术规范：PostgreSQL + pgvector。DATABASE_URL 示例：
    # postgresql+psycopg://hairbee:hairbee@127.0.0.1:5432/hairbee
    database_url: str = Field(
        default="postgresql+psycopg://hairbee:hairbee@127.0.0.1:5432/hairbee",
        validation_alias="DATABASE_URL",
    )
    # 统一技术规范：Redis（任务状态 / 快照缓存 / 运行锁）
    redis_url: str = Field(default="redis://127.0.0.1:6379/0", validation_alias="REDIS_URL")
    redis_key_prefix: str = Field(default="hairbee", validation_alias="REDIS_KEY_PREFIX")
    redis_enabled: bool = Field(default=True, validation_alias="REDIS_ENABLED")
    cache_ttl_seconds: int = Field(default=20, validation_alias="CACHE_TTL_SECONDS")
    data_dir: Path = Field(default=DEFAULT_DATA_DIR, validation_alias="DATA_DIR")
    cors_origins: str = Field(default="*", validation_alias="CORS_ORIGINS")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    # ---------- DeepSeek 文本模型 ----------
    text_api_key: str = Field(default="", validation_alias="DEEPSEEK_API_KEY")
    text_base_url: str = Field(default="https://api.deepseek.com", validation_alias="DEEPSEEK_BASE_URL")
    # 统一规范优先 DeepSeek V4 Flash；官方 /models 目录实际列出的模型 ID 为
    # deepseek-flash（deepseek-v4-flash 别名在本次 live 评测中也可被服务端接受），
    # 生产默认采用官方目录 ID，可用 DEEPSEEK_MODEL 覆盖。
    text_model: str = Field(default="deepseek-flash", validation_alias="DEEPSEEK_MODEL")
    text_timeout_seconds: float = Field(default=45.0, validation_alias="DEEPSEEK_TIMEOUT_SECONDS")
    text_max_retries: int = Field(default=2, validation_alias="DEEPSEEK_MAX_RETRIES")
    text_max_tokens: int = Field(default=3200, validation_alias="DEEPSEEK_MAX_TOKENS")
    text_temperature: float = Field(default=0.25, validation_alias="DEEPSEEK_TEMPERATURE")
    # 结构化抽取/生成默认关闭 DeepSeek 的内部思考，避免思考 token 占满 max_tokens
    # 并显著降低单次成本与延迟；需要深度推理的任务可按调用覆盖或设环境变量为 false。
    text_disable_thinking: bool = Field(default=True, validation_alias="DEEPSEEK_DISABLE_THINKING")
    text_fallback_api_key: str = Field(default="", validation_alias="DEEPSEEK_FALLBACK_API_KEY")
    text_fallback_base_url: str = Field(default="", validation_alias="DEEPSEEK_FALLBACK_BASE_URL")
    text_fallback_model: str = Field(default="", validation_alias="DEEPSEEK_FALLBACK_MODEL")

    # ---------- 独立视觉模型（默认阿里云百炼 Qwen-VL，OpenAI 兼容） ----------
    vision_api_key: str = Field(default="", validation_alias="VISION_API_KEY")
    vision_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        validation_alias="VISION_BASE_URL",
    )
    vision_model: str = Field(default="qwen-vl-max", validation_alias="VISION_MODEL")
    vision_timeout_seconds: float = Field(default=60.0, validation_alias="VISION_TIMEOUT_SECONDS")
    vision_max_retries: int = Field(default=1, validation_alias="VISION_MAX_RETRIES")
    vision_max_tokens: int = Field(default=2600, validation_alias="VISION_MAX_TOKENS")
    vision_temperature: float = Field(default=0.1, validation_alias="VISION_TEMPERATURE")
    # 仅当所选视觉服务商支持 thinking 开关时启用；默认 false 以兼容更多服务商。
    vision_disable_thinking: bool = Field(default=False, validation_alias="VISION_DISABLE_THINKING")
    vision_fallback_api_key: str = Field(default="", validation_alias="VISION_FALLBACK_API_KEY")
    vision_fallback_base_url: str = Field(default="", validation_alias="VISION_FALLBACK_BASE_URL")
    vision_fallback_model: str = Field(default="", validation_alias="VISION_FALLBACK_MODEL")

    # ---------- 独立 Embedding 模型 ----------
    embedding_api_key: str = Field(default="", validation_alias="EMBEDDING_API_KEY")
    embedding_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        validation_alias="EMBEDDING_BASE_URL",
    )
    embedding_model: str = Field(default="text-embedding-v3", validation_alias="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(default=0, validation_alias="EMBEDDING_DIMENSIONS")
    embedding_timeout_seconds: float = Field(default=30.0, validation_alias="EMBEDDING_TIMEOUT_SECONDS")
    embedding_max_retries: int = Field(default=2, validation_alias="EMBEDDING_MAX_RETRIES")
    embedding_fallback_api_key: str = Field(default="", validation_alias="EMBEDDING_FALLBACK_API_KEY")
    embedding_fallback_base_url: str = Field(default="", validation_alias="EMBEDDING_FALLBACK_BASE_URL")
    embedding_fallback_model: str = Field(default="", validation_alias="EMBEDDING_FALLBACK_MODEL")
    knowledge_top_k: int = Field(default=4, validation_alias="KNOWLEDGE_TOP_K")

    # ---------- 网关策略 ----------
    retry_backoff_base_seconds: float = Field(default=0.4, validation_alias="AI_RETRY_BACKOFF_BASE_SECONDS")
    retry_backoff_max_seconds: float = Field(default=5.0, validation_alias="AI_RETRY_BACKOFF_MAX_SECONDS")
    validation_max_retries: int = Field(default=1, validation_alias="AI_VALIDATION_MAX_RETRIES")
    pricing_json: str = Field(default="", validation_alias="AI_PRICING_JSON")

    # ---------- 第十阶段：统一网关预算 / 缓存 / 体验目标 ----------
    ai_budget_per_analysis_cny: float = Field(default=0.50, validation_alias="AI_BUDGET_PER_ANALYSIS_CNY")
    ai_budget_per_call_cny: float = Field(default=0.30, validation_alias="AI_BUDGET_PER_CALL_CNY")
    ai_max_calls_per_analysis: int = Field(default=25, validation_alias="AI_MAX_CALLS_PER_ANALYSIS")
    knowledge_cache_ttl_seconds: int = Field(default=1800, validation_alias="KNOWLEDGE_CACHE_TTL_SECONDS")
    knowledge_cache_max_entries: int = Field(default=256, validation_alias="KNOWLEDGE_CACHE_MAX_ENTRIES")
    prompt_cache_enabled: bool = Field(default=True, validation_alias="AI_PROMPT_CACHE_ENABLED")
    target_cost_min_cny: float = Field(default=0.010, validation_alias="TARGET_COST_MIN_CNY")
    target_cost_max_cny: float = Field(default=0.015, validation_alias="TARGET_COST_MAX_CNY")
    target_analysis_seconds: float = Field(default=60.0, validation_alias="TARGET_ANALYSIS_SECONDS")
    target_p90_seconds: float = Field(default=75.0, validation_alias="TARGET_P90_SECONDS")

    # ---------- 照片策略 ----------
    max_photos: int = Field(default=6, validation_alias="MAX_PHOTOS")
    min_photos: int = Field(default=2, validation_alias="MIN_PHOTOS")
    required_photo_views: str = Field(default="top,hairline", validation_alias="REQUIRED_PHOTO_VIEWS")
    max_photo_bytes: int = Field(default=10 * 1024 * 1024, validation_alias="MAX_PHOTO_BYTES")
    min_photo_side: int = Field(default=600, validation_alias="MIN_PHOTO_SIDE")
    max_photo_pixels: int = Field(default=40_000_000, validation_alias="MAX_PHOTO_PIXELS")
    sharpness_fail: float = Field(default=22.0, validation_alias="PHOTO_SHARPNESS_FAIL")
    sharpness_warn: float = Field(default=65.0, validation_alias="PHOTO_SHARPNESS_WARN")

    @field_validator("data_dir", mode="before")
    @classmethod
    def _expand_data_dir(cls, value: Any) -> Any:
        if isinstance(value, str) and value:
            return Path(value).expanduser()
        return value

    @property
    def uploads_dir(self) -> Path:
        return Path(self.data_dir) / "uploads"

    @property
    def required_views(self) -> list[str]:
        return [v.strip() for v in self.required_photo_views.split(",") if v.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def pricing(self) -> dict[str, dict[str, float]]:
        table = {k: dict(v) for k, v in DEFAULT_PRICING.items()}
        raw = self.pricing_json.strip()
        if not raw:
            return table
        try:
            custom = json.loads(raw)
        except json.JSONDecodeError:
            return table
        if isinstance(custom, dict):
            for model, price in custom.items():
                if isinstance(price, dict):
                    try:
                        table[str(model)] = {
                            "input_per_million": float(price.get("input_per_million", 0.0)),
                            "output_per_million": float(price.get("output_per_million", 0.0)),
                        }
                    except (TypeError, ValueError):
                        continue
        return table

    def ensure_directories(self) -> None:
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
