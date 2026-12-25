"""个人中心模块配置（仅使用 UC_ 前缀环境变量，避免与其他并行任务冲突）。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

DEFAULT_DEV_JWT_SECRET = "hairbee-user-center-dev-secret-change-me"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off", ""}


@dataclass(frozen=True)
class UCConfig:
    env: str
    jwt_secret: str
    token_ttl_seconds: int
    sms_provider: str
    sms_code_ttl_seconds: int
    sms_resend_seconds: int
    sms_max_attempts: int
    seed_demo: bool
    expose_dev_code: bool

    @property
    def is_production(self) -> bool:
        return self.env in {"production", "prod"}


def _build_config() -> UCConfig:
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    env = os.getenv("UC_ENV", app_env or "development").strip().lower() or "development"
    if app_env in {"production", "prod"} and env not in {"production", "prod"}:
        raise RuntimeError("APP_ENV 为生产环境时 UC_ENV 也必须为生产环境")
    secret = os.getenv("UC_JWT_SECRET", "").strip() or DEFAULT_DEV_JWT_SECRET
    if env in {"production", "prod"} and (
        secret == DEFAULT_DEV_JWT_SECRET or len(secret) < 32 or secret.startswith("change-me")
    ):
        # 生产环境禁止使用仓库内置开发密钥或过短占位密钥。
        raise RuntimeError("UC_JWT_SECRET 必须在生产环境配置至少 32 位的高强度随机密钥")
    try:
        ttl = int(os.getenv("UC_TOKEN_TTL_SECONDS", str(7 * 24 * 3600)))
    except ValueError:
        ttl = 7 * 24 * 3600
    try:
        code_ttl = int(os.getenv("UC_SMS_CODE_TTL_SECONDS", "300"))
    except ValueError:
        code_ttl = 300
    try:
        resend = int(os.getenv("UC_SMS_RESEND_SECONDS", "60"))
    except ValueError:
        resend = 60
    try:
        max_attempts = int(os.getenv("UC_SMS_MAX_ATTEMPTS", "5"))
    except ValueError:
        max_attempts = 5
    provider = os.getenv("UC_SMS_PROVIDER", "local").strip().lower() or "local"
    default_seed = env not in {"production", "prod"}
    return UCConfig(
        env=env,
        jwt_secret=secret,
        token_ttl_seconds=max(60, ttl),
        sms_provider=provider,
        sms_code_ttl_seconds=max(60, code_ttl),
        sms_resend_seconds=max(0, resend),
        sms_max_attempts=max(1, max_attempts),
        seed_demo=_env_bool("UC_SEED_DEMO", default_seed),
        expose_dev_code=env not in {"production", "prod"},
    )


@lru_cache(maxsize=1)
def get_uc_config() -> UCConfig:
    return _build_config()


def reset_uc_config_cache() -> None:
    get_uc_config.cache_clear()
