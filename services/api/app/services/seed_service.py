"""核心基础数据引导：角色权限、管理员、演示账号。可重复执行（幂等）。"""
from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models.account import (
    AdminUser,
    Permission,
    Role,
    SystemSetting,
    User,
    UserConsent,
    UserIdentity,
    UserPreference,
    UserProfile,
    role_permissions,
)
from app.utils.timeutil import now_utc

logger = logging.getLogger(__name__)

PERMISSIONS: list[tuple[str, str, str]] = [
    ("dashboard:view", "查看运营看板", "dashboard"),
    ("users:view", "查看用户", "users"),
    ("users:manage", "管理用户", "users"),
    ("products:view", "查看商品", "products"),
    ("products:manage", "管理商品", "products"),
    ("knowledge:view", "查看知识库", "knowledge"),
    ("knowledge:manage", "管理知识库", "knowledge"),
    ("agents:manage", "智能体管理", "agents"),
    ("recommendation:manage", "推荐规则管理", "recommendation"),
    ("content:manage", "内容运营", "content"),
    ("membership:manage", "会员与积分管理", "membership"),
    ("commerce:manage", "商业数据管理", "commerce"),
    ("settings:manage", "系统设置", "settings"),
    ("audit:view", "查看审计日志", "audit"),
]

ROLE_DEFINITIONS: list[tuple[str, str, str, list[str]]] = [
    ("super_admin", "超级管理员", "拥有全部后台权限", ["*"]),
    (
        "operator",
        "运营管理员",
        "负责日常运营、用户与内容管理",
        [
            "dashboard:view",
            "users:view",
            "users:manage",
            "products:view",
            "products:manage",
            "content:manage",
            "membership:manage",
        ],
    ),
    (
        "reviewer",
        "内容审核员",
        "负责知识库、商品与智能体内容审核",
        ["dashboard:view", "knowledge:view", "knowledge:manage", "products:view", "agents:manage"],
    ),
]


async def seed_roles_and_permissions(db: AsyncSession) -> None:
    perm_map: dict[str, Permission] = {}
    existing_perms = {p.code: p for p in (await db.scalars(select(Permission))).all()}
    for code, name, module in PERMISSIONS:
        perm = existing_perms.get(code)
        if not perm:
            perm = Permission(code=code, name=name, module=module)
            db.add(perm)
            await db.flush()
        perm_map[code] = perm

    existing_roles = {r.code: r for r in (await db.scalars(select(Role))).all()}
    role_perm_ids: dict[str, set] = {
        code: {p.id for p in role.permissions} for code, role in existing_roles.items()
    }
    for code, name, description, perm_codes in ROLE_DEFINITIONS:
        wanted = list(perm_map.values()) if perm_codes == ["*"] else [perm_map[c] for c in perm_codes]
        role = existing_roles.get(code)
        if not role:
            role = Role(code=code, name=name, description=description)
            db.add(role)
            await db.flush()
            existing_roles[code] = role
            role_perm_ids[code] = set()
            if wanted:
                await db.execute(
                    role_permissions.insert(),
                    [{"role_id": role.id, "permission_id": perm.id} for perm in wanted],
                )
                role_perm_ids[code] = {perm.id for perm in wanted}
            continue
        for perm in wanted:
            if perm.id not in role_perm_ids[code]:
                role.permissions.append(perm)
                role_perm_ids[code].add(perm.id)
    await db.commit()


async def ensure_bootstrap_admin(db: AsyncSession) -> AdminUser | None:
    if not settings.AUTO_BOOTSTRAP_ADMIN or settings.is_production:
        # 第十一阶段：正式环境即使误留开关也不自动创建管理员，管理员由运维显式 CLIs 创建
        return None
    admin_count = await db.scalar(select(func.count()).select_from(AdminUser))
    if admin_count and admin_count > 0:
        return None
    if not settings.ADMIN_BOOTSTRAP_PASSWORD:
        logger.warning("未设置 ADMIN_BOOTSTRAP_PASSWORD，跳过管理员引导创建")
        return None
    role = await db.scalar(select(Role).where(Role.code == "super_admin"))
    if not role:
        return None
    admin = AdminUser(
        username=settings.ADMIN_BOOTSTRAP_USERNAME,
        email=settings.ADMIN_BOOTSTRAP_EMAIL,
        password_hash=hash_password(settings.ADMIN_BOOTSTRAP_PASSWORD),
        display_name="超级管理员",
        role_id=role.id,
        status="active",
    )
    db.add(admin)
    await db.commit()
    logger.info("已创建引导管理员账号 username=%s", admin.username)
    return admin


async def ensure_demo_user(db: AsyncSession) -> User:
    """创建或返回隔离的演示账号（is_demo=True），不触碰正式用户数据。"""
    if settings.is_production:
        # 第十一阶段：正式环境禁止写入/激活演示账号
        raise RuntimeError("正式环境禁止创建演示账号（DEMO_MODE 必须为 False）")
    user = await db.scalar(select(User).where(User.email == settings.DEMO_USER_ACCOUNT))
    if user:
        if not user.is_demo:
            raise RuntimeError("演示账号配置与正式账号冲突，请更换 DEMO_USER_ACCOUNT")
        if user.status != "active":
            user.status = "active"
            await db.commit()
        return user

    user = User(
        user_no="HXDEMO0001",
        nickname="小蜜演示用户",
        email=settings.DEMO_USER_ACCOUNT,
        password_hash=hash_password(settings.DEMO_USER_PASSWORD),
        status="active",
        is_demo=True,
        membership_level="normal",
    )
    db.add(user)
    await db.flush()
    db.add(UserProfile(user_id=user.id, city="宁夏中卫", bio="演示账号：用于展示完整产品流程，所有内容均为演示数据"))
    db.add(
        UserPreference(
            user_id=user.id,
            fragrance_preference="清淡花香",
            fragrance_free=False,
            excluded_ingredients=["水杨酸"],
            budget_min=5000,
            budget_max=15000,
            other_needs="演示偏好数据",
        )
    )
    db.add(UserIdentity(user_id=user.id, provider="password", provider_uid=settings.DEMO_USER_ACCOUNT))
    now = now_utc()
    for consent_type in ("privacy_policy", "terms_of_service", "photo_processing"):
        db.add(
            UserConsent(
                user_id=user.id,
                consent_type=consent_type,
                version="1.0",
                granted=True,
                granted_at=now,
                source="demo_seed",
            )
        )
    await db.commit()
    await db.refresh(user)
    logger.info("已创建演示隔离账号 user_no=%s", user.user_no)
    return user


async def ensure_system_settings(db: AsyncSession) -> None:
    defaults = [
        ("app.brand_slogan", "懂你的发质，选对每一次洗护。", "品牌口号", True),
        ("demo.mode_notice", "当前展示内容为演示数据，不代表真实检测结果。", "演示模式声明", True),
        ("consent.privacy_version", "1.0", "隐私政策当前版本", True),
        ("membership.enabled", False, "会员付费能力开关（支付渠道未接入时关闭）", False),
    ]
    for key, value, description, is_public in defaults:
        existing = await db.get(SystemSetting, key)
        if not existing:
            db.add(SystemSetting(key=key, value=value, description=description, is_public=is_public))
    await db.commit()


async def ensure_core_data(db: AsyncSession) -> None:
    await seed_roles_and_permissions(db)
    await ensure_bootstrap_admin(db)
    await ensure_system_settings(db)
    if settings.DEMO_MODE and not settings.is_production:
        await ensure_demo_user(db)
