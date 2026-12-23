"""短信发送适配器。

当前仅内置本地开发适配器（验证码落库摘要 + 仅开发环境回显 dev_code），
未接入任何真实短信厂商；如配置了未实现的 UC_SMS_PROVIDER，会明确返回未配置，绝不伪装发送成功。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from .config import UCConfig, get_uc_config
from .errors import UCError

logger = logging.getLogger("hairbee.user_center.sms")


@dataclass(frozen=True)
class SmsSendResult:
    provider: str
    configured: bool
    mode: str
    dev_code: str | None = None
    message: str = ""

    def public_dict(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "configured": self.configured,
            "mode": self.mode,
            "dev_code": self.dev_code,
            "message": self.message,
        }


def sms_adapter_status(config: UCConfig | None = None) -> dict[str, object]:
    cfg = config or get_uc_config()
    if cfg.sms_provider == "local" and not cfg.is_production:
        return {
            "provider": "local",
            "configured": True,
            "mode": "local_dev",
            "message": "本地开发短信适配器：验证码仅返回给开发环境，不发送真实短信",
        }
    return {
        "provider": cfg.sms_provider,
        "configured": False,
        "mode": "unconfigured",
        "message": "真实短信服务尚未接入，无法发送验证码",
    }


def send_verification_code(phone: str, code: str, config: UCConfig | None = None) -> SmsSendResult:
    cfg = config or get_uc_config()
    if cfg.sms_provider == "local" and not cfg.is_production:
        logger.info("local sms adapter: generated verification code for %s***%s", phone[:3], phone[-2:])
        return SmsSendResult(
            provider="local",
            configured=True,
            mode="local_dev",
            dev_code=code if cfg.expose_dev_code else None,
            message="本地开发模式：验证码已生成，仅开发环境展示",
        )
    raise UCError(
        "SMS_PROVIDER_NOT_CONFIGURED",
        "短信服务尚未配置，暂时无法发送验证码",
        503,
        {"configured": False, "provider": cfg.sms_provider, "mode": "unconfigured"},
    )
