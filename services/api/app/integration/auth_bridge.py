"""第六阶段集成：第一阶段 JWT → 第五阶段个人中心的身份桥接。

冲突 C-04：两套认证
--------------------
- 第一阶段：``/api/v1/auth/*``，bcrypt + JWT 双令牌 + refresh 轮换 + RBAC，用户表 ``users``；
- 第五阶段：``/api/v1/auth/*``，PBKDF2 + HS256 JWT + ``uc_tokens`` 会话表，用户表 ``uc_users``。

两者路径完全重叠，FastAPI 中同名同方法路由会相互遮蔽，必须二选一。

统一决策
--------
1. **权威认证入口 = 第一阶段**（bcrypt / refresh 轮换 / RBAC / 管理后台隔离，均已通过 23 项测试）；
   统一入口**不挂载**第五阶段 ``auth_router``。
2. 第五阶段 ``uc_router``（36 个 ``/api/v1/user-center/*`` 接口）原样挂载，
   但其 ``require_auth`` 依赖被本模块提供的桥接依赖覆盖（``app.dependency_overrides``），
   **不修改第五阶段任何源文件**。
3. 桥接语义：校验第一阶段 access token → 同步查询 ``users`` 表确认账号有效 →
   以 ``users.id`` 作为 ``uc_users.id`` 幂等开通个人中心档案（首次访问时补齐
   积分账户 / 必需授权 / 邀请码 / 新客券 / 100 蜜豆见面礼 / 欢迎通知，与第五阶段
   ``register_user`` 的开通步骤保持一致）→ 返回第五阶段 ``AuthContext``。
4. 第五阶段自身认证（含手机号登录、邀请码注册）**完整保留**在个人中心独立入口
   ``app.user_center.standalone`` 中，其 24 项测试继续通过；统一入口不再暴露。

本文件为第六阶段新增接线代码，不改写任何阶段实现。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, Request
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

logger = logging.getLogger("hairbee.integration.auth_bridge")

# uc_users.password_hash 占位标记：统一入口下个人中心账号不持有可用密码，
# 登录一律走第一阶段 /api/v1/auth/login。该值无法通过 PBKDF2 校验。
EXTERNAL_AUTH_MARKER = "external:foundation-jwt"


def _foundation_engine() -> Engine:
    """第一阶段 users 表的同步只读连接（与统一库同实例）。"""
    global _ENGINE
    if _ENGINE is None:
        from app.integration.env import resolve_database_urls

        sync_url, _ = resolve_database_urls()
        _ENGINE = create_engine(sync_url, pool_pre_ping=True, pool_size=2, max_overflow=1, pool_timeout=5, future=True)
    return _ENGINE


_ENGINE: Engine | None = None


def resolve_foundation_user(token: str) -> dict[str, Any]:
    """校验第一阶段 access token 并返回用户最小信息。"""
    from app.core.exceptions import ERR_TOKEN_INVALID, UnauthorizedError
    from app.core.security import ACCESS, decode_token

    payload = decode_token(token, expected_type=ACCESS)
    if payload.get("utype") != "user":
        raise UnauthorizedError("登录凭证类型不正确", code=ERR_TOKEN_INVALID)
    from app.core.config import settings

    user_id = str(payload["sub"])
    sid = payload.get("sid")
    if not sid and settings.is_production:
        raise UnauthorizedError("登录已失效，请重新登录", code=ERR_TOKEN_INVALID)
    with _foundation_engine().connect() as conn:
        row = conn.execute(
            text(
                "SELECT u.id, u.user_no, u.nickname, u.status, u.is_demo FROM users u "
                "JOIN refresh_tokens t ON t.user_id = u.id AND t.user_type = 'user' "
                "WHERE u.id = :id AND t.jti = :sid AND t.revoked_at IS NULL AND t.expires_at > CURRENT_TIMESTAMP"
                if sid else "SELECT id, user_no, nickname, status, is_demo FROM users WHERE id = :id"
            ),
            {"id": user_id, "sid": payload.get("sid")},
        ).fetchone()
    if row is None:
        raise UnauthorizedError("账号不存在或登录已失效")
    if row.status != "active" or (row.is_demo and not settings.DEMO_MODE):
        from app.core.exceptions import ERR_ACCOUNT_DISABLED, ForbiddenError

        raise ForbiddenError("账号已被停用或注销", code=ERR_ACCOUNT_DISABLED)
    return {
        "id": str(row.id),
        "user_no": row.user_no,
        "nickname": row.nickname,
        "is_demo": bool(row.is_demo),
        "jti": str(payload.get("jti") or ""),
        "exp": payload.get("exp"),
    }


def verify_foundation_password(user_id: str, password: str) -> bool:
    """校验基础账号密码（统一入口下个人中心不持有可用密码，注销确认需回查 users 表）。"""
    if not password:
        return False
    from app.core.security import verify_password as verify_bcrypt

    with _foundation_engine().connect() as conn:
        row = conn.execute(text("SELECT password_hash FROM users WHERE id = :id"), {"id": user_id}).fetchone()
    if row is None or not row.password_hash:
        return False
    try:
        return bool(verify_bcrypt(password, row.password_hash))
    except Exception:  # noqa: BLE001 - 哈希格式异常时按校验失败处理
        return False


def _provision_uc_user(session: Session, user_id: str, username: str, nickname: str) -> Any:
    """按第五阶段 register_user 的开通步骤补齐个人中心档案（幂等）。"""
    from app.user_center.auth_service import _grant_welcome_coupon, ensure_invite_code
    from app.user_center.constants import CONSENT_DEFS
    from app.user_center.models import UCPointAccount, UCPrivacyConsent, UCUser
    from app.user_center.notify import push_notification
    from app.user_center.points_service import award_points
    from app.user_center.timeutil import utcnow

    existing = session.get(UCUser, user_id)
    if existing is not None:
        return existing

    candidate = username
    suffix = 0
    while session.scalar(select(UCUser.id).where(UCUser.username == candidate)) is not None:
        suffix += 1
        candidate = f"{username}-{suffix}"
        if suffix > 50:  # pragma: no cover - 理论上不会发生
            raise RuntimeError("无法为统一账号分配个人中心用户名")

    now = utcnow()
    user = UCUser(
        id=user_id,
        username=candidate,
        password_hash=EXTERNAL_AUTH_MARKER,
        nickname=(nickname or candidate)[:40],
        status="active",
        created_at=now,
        updated_at=now,
    )
    session.add(user)
    session.flush()

    session.add(UCPointAccount(user_id=user.id, balance=0, total_earned=0, total_spent=0))
    for consent in CONSENT_DEFS:
        if consent["type"] in {"privacy_policy", "terms_of_service"}:
            session.add(
                UCPrivacyConsent(
                    user_id=user.id,
                    consent_type=str(consent["type"]),
                    version=str(consent["version"]),
                    granted=True,
                    granted_at=now,
                    updated_at=now,
                )
            )
    ensure_invite_code(session, user.id)
    _grant_welcome_coupon(session, user.id)
    award_points(
        session,
        user.id,
        100,
        "welcome",
        "新友见面礼",
        f"welcome:{user.id}",
        ref_type="user",
        ref_id=user.id,
        created_at=now,
    )
    push_notification(
        session,
        user.id,
        "system",
        "欢迎来到发小蜜",
        "个人中心已开通。请在账户中查看实际积分和优惠券记录。",
        link="/points",
        created_at=now,
    )
    session.flush()
    logger.info("已开通个人中心档案")
    return user


def _ensure_uc_token(session: Session, user_id: str, jti: str, exp: Any) -> Any:
    """为第一阶段 access token 建立对应的 uc_tokens 行，使 AuthContext 结构完整。"""
    from app.user_center.models import UCToken
    from app.user_center.timeutil import utcnow

    token_id = jti or f"foundation:{user_id}"
    row = session.get(UCToken, token_id)
    if row is not None:
        return row
    if isinstance(exp, (int, float)):
        expires_at = datetime.fromtimestamp(float(exp), tz=timezone.utc).replace(tzinfo=None)
    else:  # pragma: no cover - 第一阶段令牌必带 exp
        expires_at = utcnow()
    row = UCToken(id=token_id, user_id=user_id, expires_at=expires_at, user_agent="foundation-jwt", created_at=utcnow())
    session.add(row)
    session.flush()
    return row


def make_unified_require_auth():
    """构造替换第五阶段 ``require_auth`` 的桥接依赖。"""
    from app.user_center.deps import AuthContext, bearer_scheme, get_session
    from app.user_center.errors import UCError

    def unified_require_auth(
        request: Request,
        credentials=Depends(bearer_scheme),
        session: Session = Depends(get_session),
    ) -> AuthContext:
        if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
            raise UCError("AUTH_REQUIRED", "请先登录后再操作", 401, {"www_authenticate": "Bearer"})
        try:
            identity = resolve_foundation_user(credentials.credentials.strip())
        except Exception as exc:  # 第一阶段 UnauthorizedError / ForbiddenError
            code = getattr(exc, "code", None)
            message = getattr(exc, "message", "登录凭证无效")
            if code == 40101:
                raise UCError("TOKEN_EXPIRED", message, 401) from exc
            if code == 40320:
                raise UCError("ACCOUNT_DISABLED", message, 401) from exc
            raise UCError("TOKEN_INVALID", message, 401) from exc

        # 同一账号首次并发请求只补建一次档案和令牌，锁随本次事务释放。
        if session.get_bind().dialect.name == "postgresql":
            session.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:uid))"),
                {"uid": identity["id"]},
            )
        user = _provision_uc_user(session, identity["id"], identity["user_no"], identity["nickname"])
        if user.status != "active" or user.password_hash != EXTERNAL_AUTH_MARKER:
            raise UCError("ACCOUNT_DISABLED", "账号不可用", 401)
        # 第八阶段：基础域资料变更后，个人中心读取前把共享字段同步进 uc_users
        # （否则 PUT /users/me 已落库、个人中心仍显示旧昵称/旧签名）。
        from app.integration.profile_bridge import sync_foundation_to_uc

        sync_foundation_to_uc(session, user)
        token_row = _ensure_uc_token(session, user.id, identity["jti"], identity["exp"])
        session.commit()
        session.refresh(user)
        return AuthContext(user=user, token=token_row)

    return unified_require_auth


def build_auth_me_router():
    """统一入口下的 ``GET /api/v1/auth/me`` 兼容端点。

    第五阶段前端使用 ``/auth/me`` 返回 ``{"user": UserPublic}``；
    第一阶段权威认证只提供 ``/api/v1/users/me``。本端点为纯接线，不改变任何阶段契约。
    """
    from fastapi import APIRouter

    from app.user_center.auth_service import user_public
    from app.user_center.deps import AuthContext, require_auth

    router = APIRouter(tags=["认证"])

    @router.get("/auth/me", summary="当前登录用户（个人中心 DTO）")
    def auth_me(ctx: AuthContext = Depends(require_auth)) -> dict[str, Any]:
        return {"user": user_public(ctx.user)}

    return router
