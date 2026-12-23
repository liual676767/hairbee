"""数据库模型统一导出，供 Alembic 自动发现。"""
from app.models.account import (
    AdminUser,
    AuditLog,
    DeletionRequest,
    Permission,
    RefreshToken,
    Role,
    SystemSetting,
    User,
    UserConsent,
    UserIdentity,
    UserPreference,
    UserProfile,
    role_permissions,
)

__all__ = [
    "AdminUser",
    "AuditLog",
    "DeletionRequest",
    "Permission",
    "RefreshToken",
    "Role",
    "SystemSetting",
    "User",
    "UserConsent",
    "UserIdentity",
    "UserPreference",
    "UserProfile",
    "role_permissions",
]
