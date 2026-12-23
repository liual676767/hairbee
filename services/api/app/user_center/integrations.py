"""外部服务接入状态。

微信服务、支付服务、邀请奖励服务在第五阶段尚未接入真实提供方，
统一返回 configured=false / status="unconfigured"，所有依赖它们的写操作返回 503，
前端据此展示清晰的「未配置」状态，不伪造绑定、支付或奖励成功。
"""
from __future__ import annotations

from .config import get_uc_config
from .errors import UCError
from .sms import sms_adapter_status

INTEGRATION_DEFS: dict[str, dict[str, str]] = {
    "wechat": {
        "name": "微信服务",
        "code": "WECHAT_NOT_CONFIGURED",
        "message": "微信服务尚未接入（未配置公众号 / 开放平台凭据），暂不支持微信绑定与微信登录",
    },
    "payment": {
        "name": "支付服务",
        "code": "PAYMENT_NOT_CONFIGURED",
        "message": "支付服务尚未接入（未配置商户号与支付密钥），暂不支持会员购买与优惠券核销",
    },
    "invite_reward": {
        "name": "邀请奖励服务",
        "code": "INVITE_REWARD_NOT_CONFIGURED",
        "message": "邀请奖励服务尚未接入（未配置奖励规则与发放通道），邀请记录正常保留，奖励暂不可领取",
    },
}


def integration_status(key: str) -> dict[str, object]:
    definition = INTEGRATION_DEFS[key]
    return {
        "key": key,
        "name": definition["name"],
        "configured": False,
        "status": "unconfigured",
        "code": definition["code"],
        "message": definition["message"],
    }


def wechat_status() -> dict[str, object]:
    return integration_status("wechat")


def payment_status() -> dict[str, object]:
    return integration_status("payment")


def invite_reward_status() -> dict[str, object]:
    return integration_status("invite_reward")


def integrations_status() -> dict[str, object]:
    return {
        "wechat": wechat_status(),
        "payment": payment_status(),
        "invite_reward": invite_reward_status(),
        "sms": sms_adapter_status(get_uc_config()),
    }


def raise_unconfigured(key: str) -> None:
    definition = INTEGRATION_DEFS[key]
    raise UCError(
        definition["code"],
        definition["message"],
        503,
        {
            "service": key,
            "configured": False,
            "status": "unconfigured",
            "code": definition["code"],
        },
    )
