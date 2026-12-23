"""应用配置：所有可变参数统一从环境变量 / .env 读取，禁止硬编码密钥。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(SERVICE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # 应用
    APP_NAME: str = "发小蜜 HairBee API"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"  # development | test | production
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    TIMEZONE: str = "Asia/Shanghai"

    # 安全
    SECRET_KEY: str = "dev-only-insecure-secret-change-me-before-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "hairbee"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # 数据库 / 缓存
    DATABASE_URL: str = "postgresql+asyncpg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee"
    DATABASE_ECHO: bool = False
    REDIS_URL: str = "redis://127.0.0.1:56379/0"

    # 跨域
    CORS_ORIGINS: str = (
        "http://127.0.0.1:5173,http://localhost:5173,"
        "http://127.0.0.1:5174,http://localhost:5174,"
        "http://127.0.0.1:5175,http://localhost:5175"
    )

    # 演示模式（与正式模式隔离）
    DEMO_MODE: bool = True
    DEMO_USER_ACCOUNT: str = "demo@hairbee.local"
    DEMO_USER_PASSWORD: str = "HairBee@Demo2026"
    DEMO_DATA_DIR: str = str(SERVICE_DIR.parents[1] / "data" / "demo")

    # 管理员引导账号（仅在数据库无管理员时创建）
    AUTO_BOOTSTRAP_ADMIN: bool = True
    ADMIN_BOOTSTRAP_USERNAME: str = "admin"
    ADMIN_BOOTSTRAP_EMAIL: str = "admin@hairbee.local"
    ADMIN_BOOTSTRAP_PASSWORD: str = "HairBee@Admin2026"

    # 限流
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 10
    RATE_LIMIT_REGISTER_PER_MINUTE: int = 5
    RATE_LIMIT_DEFAULT_PER_MINUTE: int = 120

    # 日志
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True

    # 文件存储（第一阶段预留本地私有目录）
    UPLOAD_DIR: str = str(SERVICE_DIR / "uploads")
    STORAGE_BACKEND: str = "local"  # local | s3 | oss | cos | minio

    # 第三方登录（未配置时接口明确返回未配置）
    WECHAT_APP_ID: str = ""
    WECHAT_APP_SECRET: str = ""

    # 统一 AI 网关（第二阶段启用；第一阶段仅做配置预留，不发起调用）
    AI_GATEWAY_BASE_URL: str = ""
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_TEXT_MODEL: str = "deepseek-v4-flash"
    VISION_API_BASE_URL: str = ""
    VISION_API_KEY: str = ""
    VISION_MODEL: str = ""
    EMBEDDING_API_BASE_URL: str = ""
    EMBEDDING_API_KEY: str = ""
    EMBEDDING_MODEL: str = ""
    EMBEDDING_DIMENSION: int = 1024

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def wechat_login_configured(self) -> bool:
        return bool(self.WECHAT_APP_ID and self.WECHAT_APP_SECRET)

    @property
    def ai_gateway_configured(self) -> bool:
        return bool(self.AI_GATEWAY_BASE_URL and self.DEEPSEEK_API_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
