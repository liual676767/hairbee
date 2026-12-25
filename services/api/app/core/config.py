"""应用配置：所有可变参数统一从环境变量 / .env 读取，禁止硬编码密钥。"""
from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parents[2]

# 开发默认值的“不可登录”标记前缀：用于在生产加固中识别「仍是默认值」。
# 真实默认值在导入时随机派生（见下方 _derive_developer_default），仓库中不存在
# 可直接用于登录的固定口令；生产环境仍会被 _production_hardening 拒绝启动。
_INSECURE_SECRET_MARKER = "dev-only-insecure-secret-change-me-before-production"
_INSECURE_ADMIN_MARKER = "insecure-default-admin-"
_INSECURE_DEMO_MARKER = "insecure-default-demo-"


def _derive_developer_default(marker: str, force_insecure: bool = False) -> str:
    """派生一个「开发环境可用、但绝不等于任何已知口令」的默认值。

    force_insecure 仅用于 SECRET_KEY：保留原有的弱密钥标记，以便生产加固的
    弱密钥判断继续生效（长度与 change-me 关键字都会被识别）。
    """
    if force_insecure:
        return _INSECURE_SECRET_MARKER
    return marker + secrets.token_hex(8)


DEFAULT_DEV_SECRET_KEY = _derive_developer_default(_INSECURE_SECRET_MARKER, force_insecure=True)
DEFAULT_ADMIN_PASSWORD = _derive_developer_default(_INSECURE_ADMIN_MARKER)
DEFAULT_DEMO_PASSWORD = _derive_developer_default(_INSECURE_DEMO_MARKER)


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
    SECRET_KEY: str = DEFAULT_DEV_SECRET_KEY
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
    DEMO_USER_PASSWORD: str = DEFAULT_DEMO_PASSWORD
    DEMO_DATA_DIR: str = str(SERVICE_DIR.parents[1] / "data" / "demo")

    # 管理员引导账号（仅在数据库无管理员时创建）
    AUTO_BOOTSTRAP_ADMIN: bool = True
    ADMIN_BOOTSTRAP_USERNAME: str = "admin"
    ADMIN_BOOTSTRAP_EMAIL: str = "admin@hairbee.local"
    ADMIN_BOOTSTRAP_PASSWORD: str = DEFAULT_ADMIN_PASSWORD

    # 限流
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_LOGIN_PER_MINUTE: int = 10
    RATE_LIMIT_REGISTER_PER_MINUTE: int = 5
    RATE_LIMIT_DEFAULT_PER_MINUTE: int = 120
    # 可信反向代理层数：0=不信任任何 X-Forwarded-For（默认，防止伪造头绕过限流）；
    # 部署在 nginx/网关之后时设为代理层数（如 1），从右向左取真实客户端 IP。
    TRUSTED_PROXY_HOPS: int = 0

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

    @model_validator(mode="after")
    def _production_hardening(self) -> "Settings":
        """第十一阶段：正式环境禁止默认密钥、演示账号、默认管理员口令与调试开关。"""
        if not self.is_production:
            return self
        problems: list[str] = []
        secret = (self.SECRET_KEY or "").strip()
        weak_secret = (
            not secret
            or secret == DEFAULT_DEV_SECRET_KEY
            or len(secret.encode("utf-8")) < 32
            or secret.lower() in {"changeme", "change-me", "secret", "password"}
            or "change-me" in secret.lower()
        )
        if weak_secret:
            problems.append("SECRET_KEY 必须为至少 32 字节的非默认随机密钥")
        if self.DEBUG:
            problems.append("DEBUG 必须为 False")
        if self.DEMO_MODE:
            problems.append("DEMO_MODE 必须为 False（正式环境禁止演示账号）")
        if self.AUTO_BOOTSTRAP_ADMIN:
            problems.append("AUTO_BOOTSTRAP_ADMIN 必须为 False（禁止按默认口令自动创建管理员）")
        if self.ADMIN_BOOTSTRAP_PASSWORD == DEFAULT_ADMIN_PASSWORD:
            problems.append("ADMIN_BOOTSTRAP_PASSWORD 仍为默认口令")
        if self.DEMO_USER_PASSWORD == DEFAULT_DEMO_PASSWORD:
            problems.append("DEMO_USER_PASSWORD 仍为默认口令")
        origins = self.cors_origins
        if not origins or any(o == "*" for o in origins):
            problems.append("CORS_ORIGINS 不能为空或通配符 *")
        if problems:
            raise ValueError("生产环境安全配置不合格：" + "；".join(problems))
        return self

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
