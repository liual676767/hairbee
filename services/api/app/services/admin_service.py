"""管理后台服务：管理员登录、看板真实统计、用户列表。"""
from __future__ import annotations

import asyncio
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ERR_ACCOUNT_DISABLED, ForbiddenError
from app.core.redis_client import ping_redis
from app.core.security import verify_password
from app.models.account import AdminUser, AuditLog, User, UserConsent
from app.schemas.admin import (
    AdminOut,
    AdminUserDetail,
    AdminUserItem,
    DashboardOverview,
    DashboardStats,
    ModuleStatus,
    RecentUser,
    TrendPoint,
)
from app.schemas.auth import TokenPair
from app.services.auth_service import add_audit, issue_token_pair
from app.utils.timeutil import (
    beijing_day_start_utc,
    beijing_days_ago_start_utc,
    beijing_today,
    format_beijing,
    now_beijing,
    now_utc,
    to_beijing,
)


def mask_account_value(user: User) -> str | None:
    account = user.email or user.phone
    if not account:
        return None
    if "@" in account:
        name, domain = account.split("@", 1)
        return f"{name[0]}***@{domain}" if name else f"*@{domain}"
    return f"{account[:3]}****{account[-4:]}" if len(account) >= 7 else "****"


def admin_to_schema(admin: AdminUser) -> AdminOut:
    perms = sorted(p.code for p in admin.role.permissions) if admin.role else []
    return AdminOut(
        id=admin.id,
        username=admin.username,
        email=admin.email,
        display_name=admin.display_name,
        role_code=admin.role.code if admin.role else "",
        role_name=admin.role.name if admin.role else "",
        permissions=perms,
    )


async def authenticate_admin(db: AsyncSession, username: str, password: str, ip: str | None) -> tuple[AdminUser, TokenPair]:
    normalized = username.strip().lower()
    admin = await db.scalar(
        select(AdminUser).where(or_(AdminUser.username == normalized, AdminUser.email == normalized))
    )
    if not admin or not verify_password(password, admin.password_hash):
        raise ForbiddenError("管理员账号或密码不正确", code=ERR_ACCOUNT_DISABLED)
    if admin.status != "active":
        raise ForbiddenError("管理员账号已被停用", code=ERR_ACCOUNT_DISABLED)
    admin.last_login_at = now_utc()
    add_audit(
        db,
        actor_id=admin.id,
        actor_type="admin",
        action="admin.login",
        resource="admin",
        resource_id=str(admin.id),
        ip=ip,
    )
    await db.commit()
    await db.refresh(admin)
    pair, _jti = await issue_token_pair(db, subject=admin.id, user_type="admin")
    await db.commit()
    return admin, pair


async def admin_logout(db: AsyncSession, admin: AdminUser, ip: str | None) -> None:
    add_audit(
        db,
        actor_id=admin.id,
        actor_type="admin",
        action="admin.logout",
        resource="admin",
        resource_id=str(admin.id),
        ip=ip,
    )
    await db.commit()


async def _pgvector_version(db: AsyncSession) -> str | None:
    from sqlalchemy import text

    return await db.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))


async def build_dashboard(db: AsyncSession, range_days: int = 7) -> DashboardOverview:
    range_days = max(1, min(range_days, 30))
    today_start = beijing_day_start_utc(beijing_today())
    range_start = beijing_days_ago_start_utc(range_days - 1)

    # 第十一阶段：8 次串行 count 合并为 1 条 SELECT（各表标量子查询），首屏往返次数 8 -> 1。
    def _count(model: Any, *where: Any) -> Any:
        stmt = select(func.count()).select_from(model)
        if where:
            stmt = stmt.where(*where)
        return stmt.scalar_subquery()

    counts = (
        await db.execute(
            select(
                _count(User).label("total_users"),
                _count(User, User.is_demo.is_(True)).label("demo_users"),
                _count(User, User.status == "deleted").label("deleted_users"),
                _count(User, User.created_at >= today_start).label("today_new_users"),
                _count(
                    User,
                    User.last_login_at >= today_start,
                    User.is_demo.is_(False),
                    User.status == "active",
                ).label("today_active_users"),
                _count(AdminUser).label("total_admins"),
                _count(
                    UserConsent,
                    UserConsent.granted.is_(True),
                    UserConsent.revoked_at.is_(None),
                ).label("active_consents"),
                _count(AuditLog).label("total_audit_logs"),
            )
        )
    ).one()
    total_users = counts.total_users or 0
    demo_users = counts.demo_users or 0
    deleted_users = counts.deleted_users or 0
    formal_users = total_users - demo_users - deleted_users
    today_new_users = counts.today_new_users or 0
    today_active_users = counts.today_active_users or 0
    total_admins = counts.total_admins or 0
    active_consents = counts.active_consents or 0
    total_audit_logs = counts.total_audit_logs or 0

    # 趋势：按北京时间自然日聚合。注册按 created_at；活跃按 last_login_at（仅代表最近一次登录时间）
    rows = (
        await db.execute(
            select(User.created_at, User.last_login_at).where(User.created_at >= range_start)
        )
    ).all()
    login_rows = (
        await db.execute(
            select(User.last_login_at).where(User.last_login_at >= range_start, User.is_demo.is_(False))
        )
    ).all()
    days = [beijing_today() - timedelta(days=offset) for offset in range(range_days - 1, -1, -1)]
    new_map = {day.isoformat(): 0 for day in days}
    login_map = {day.isoformat(): 0 for day in days}
    for created_at, _ in rows:
        key = to_beijing(created_at).date().isoformat()
        if key in new_map:
            new_map[key] += 1
    for (last_login_at,) in login_rows:
        if last_login_at:
            key = to_beijing(last_login_at).date().isoformat()
            if key in login_map:
                login_map[key] += 1
    trend = [TrendPoint(date=day.isoformat(), new_users=new_map[day.isoformat()], logins=login_map[day.isoformat()]) for day in days]

    recent = (
        await db.scalars(select(User).order_by(User.created_at.desc()).limit(6))
    ).all()
    recent_users = [
        RecentUser(
            id=u.id,
            user_no=u.user_no,
            nickname=u.nickname,
            account_masked=mask_account_value(u),
            is_demo=u.is_demo,
            created_at=u.created_at,
        )
        for u in recent
    ]

    module_status = [
        ModuleStatus(key="auth", name="用户认证与账户", status="online", note="注册、登录、令牌轮换、登出、注销"),
        ModuleStatus(key="dashboard", name="运营数据看板", status="online", note="基于真实数据库统计"),
        ModuleStatus(key="demo", name="独立演示模式", status="online" if settings.DEMO_MODE else "phase2", note="演示账号与正式数据隔离" if settings.DEMO_MODE else "当前正式环境已关闭"),
        ModuleStatus(key="products", name="商品与成分库", status="phase2", note="第二阶段建设"),
        ModuleStatus(key="analysis", name="AI 拍照检测与多智能体", status="phase2", note="第二阶段建设"),
        ModuleStatus(key="knowledge", name="RAG 知识库", status="phase2", note="第三阶段建设"),
        ModuleStatus(key="recommendation", name="个性化推荐", status="phase2", note="第三阶段建设"),
        ModuleStatus(key="care", name="21 天养护与蜜豆", status="phase2", note="第四阶段建设"),
        ModuleStatus(key="membership", name="会员与支付", status="phase2", note="支付渠道未接入前保持关闭"),
    ]

    # 第十一阶段：pgvector 版本与 Redis 探针互不依赖，并行等待（各 1 次往返 -> 1 次总等待）
    pgvector, redis_ok = await asyncio.gather(_pgvector_version(db), ping_redis())
    return DashboardOverview(
        generated_at=now_utc(),
        timezone=settings.TIMEZONE,
        range_days=range_days,
        stats=DashboardStats(
            total_users=total_users,
            formal_users=max(formal_users, 0),
            demo_users=demo_users,
            today_new_users=today_new_users,
            today_active_users=today_active_users,
            total_admins=total_admins,
            active_consents=active_consents,
            total_audit_logs=total_audit_logs,
        ),
        registration_trend=trend,
        recent_users=recent_users,
        module_status=module_status,
        system={
            "app_env": settings.APP_ENV,
            "version": settings.APP_VERSION,
            "demo_mode": settings.DEMO_MODE,
            "server_time_beijing": format_beijing(now_utc()),
            "database": "PostgreSQL",
            "pgvector_version": pgvector,
            "redis": "connected" if redis_ok else "unavailable",
        },
    )


async def list_users(
    db: AsyncSession,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    status: str | None = None,
    user_type: str | None = None,
) -> tuple[list[AdminUserItem], int]:
    conditions = []
    if keyword:
        like = f"%{keyword.strip()}%"
        conditions.append(or_(User.nickname.ilike(like), User.user_no.ilike(like), User.email.ilike(like), User.phone.ilike(like)))
    if status:
        conditions.append(User.status == status)
    if user_type == "demo":
        conditions.append(User.is_demo.is_(True))
    elif user_type == "formal":
        conditions.append(User.is_demo.is_(False))

    total = await db.scalar(select(func.count()).select_from(User).where(*conditions)) or 0
    rows = (
        await db.scalars(
            select(User)
            .where(*conditions)
            .order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    items = [
        AdminUserItem(
            id=u.id,
            user_no=u.user_no,
            nickname=u.nickname,
            account=mask_account_value(u),
            status=u.status,
            is_demo=u.is_demo,
            membership_level=u.membership_level,
            last_login_at=u.last_login_at,
            created_at=u.created_at,
        )
        for u in rows
    ]
    return items, total


async def get_user_detail(db: AsyncSession, user_id: uuid.UUID) -> AdminUserDetail | None:
    user = await db.get(User, user_id)
    if not user:
        return None
    consents = (
        await db.scalars(select(UserConsent).where(UserConsent.user_id == user.id).order_by(UserConsent.created_at.desc()))
    ).all()
    return AdminUserDetail(
        id=user.id,
        user_no=user.user_no,
        nickname=user.nickname,
        account=mask_account_value(user),
        status=user.status,
        is_demo=user.is_demo,
        membership_level=user.membership_level,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        consents=[
            {
                "consent_type": c.consent_type,
                "version": c.version,
                "granted": c.granted,
                "granted_at": format_beijing(c.granted_at),
                "revoked_at": format_beijing(c.revoked_at),
            }
            for c in consents
        ],
    )
