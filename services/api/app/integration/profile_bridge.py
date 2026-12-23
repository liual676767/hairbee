"""第八阶段集成：基础账号资料（users / user_profiles）与个人中心资料（uc_users）双向同步。

背景（联调发现的真实缺口）
--------------------------
- 统一入口下，用户在 ``PUT /api/v1/users/me`` 修改的昵称/性别/出生年/城市/签名只写
  ``users.nickname`` 与 ``user_profiles``；个人中心 ``GET /api/v1/user-center/profile``
  读的是 ``uc_users``，页面显示旧值（数据库已更新、页面未同步）。
- 反之，个人中心 ``PATCH /api/v1/user-center/profile`` 只写 ``uc_users``，
  基础域 ``GET /api/v1/users/me`` 仍是旧昵称/旧签名（前端显示成功、另一处未更新）。

同步字段（共享字段，双向）
--------------------------
``nickname``、``gender``、``birth_year``（基础域）↔ ``birthday``（个人中心，取年份 1 月 1 日）、``bio``。

不同步字段
----------
- ``avatar_url``（第一阶段，URL）与 ``avatar``（第五阶段，≤24 字符预设标识）取值域不同；
- ``hair_type`` / ``scalp_type`` 仅个人中心持有；``city`` 仅基础域持有。

方向约定
--------
- 基础域 → 个人中心：在统一鉴权依赖 ``unified_require_auth`` 中调用（以基础域为准，把最新资料
  带入 ``uc_users``，只覆盖基础域有值的字段）。
- 个人中心 → 基础域：在 ``profile_service.update_profile`` 提交成功后调用（只对统一入口开通的
  外部身份账号生效；独立个人中心部署没有 ``users`` 表时直接跳过）。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger("hairbee.integration.profile_bridge")

# 基础域 gender 是自由文本；个人中心取值域为 female/male/other/secret。
_GENDER_TO_UC = {
    "male": "male",
    "female": "female",
    "other": "other",
    "secret": "secret",
    "prefer_not_to_say": "secret",
    "unknown": "secret",
}
_GENDER_TO_FOUNDATION = {
    "female": "female",
    "male": "male",
    "other": "other",
    "secret": "prefer_not_to_say",
}


def _foundation_profile(user_id: str) -> dict[str, Any] | None:
    from app.integration.auth_bridge import _foundation_engine

    with _foundation_engine().connect() as conn:
        user = conn.execute(
            text("SELECT nickname, status FROM users WHERE id = :id"),
            {"id": user_id},
        ).fetchone()
        if user is None or user.status != "active":
            return None
        prof = conn.execute(
            text("SELECT gender, birth_year, bio FROM user_profiles WHERE user_id = :id"),
            {"id": user_id},
        ).fetchone()
    return {
        "nickname": user.nickname,
        "gender": prof.gender if prof is not None else None,
        "birth_year": prof.birth_year if prof is not None else None,
        "bio": prof.bio if prof is not None else None,
    }


def sync_foundation_to_uc(session: Session, uc_user: Any) -> bool:
    """把基础域最新资料同步到个人中心档案（就地更新 ORM 对象，由调用方提交）。"""
    from app.user_center.timeutil import utcnow

    try:
        data = _foundation_profile(str(uc_user.id))
    except Exception as exc:  # noqa: BLE001 - 同步失败不阻断鉴权，记录告警
        logger.warning("读取基础域资料失败 user_id=%s err=%s", uc_user.id, exc)
        return False
    if not data:
        return False

    changed = False
    nickname = (data.get("nickname") or "").strip()
    if nickname and uc_user.nickname != nickname:
        uc_user.nickname = nickname[:40]
        changed = True
    gender = _GENDER_TO_UC.get(str(data.get("gender") or "").strip().lower())
    if gender and uc_user.gender != gender:
        uc_user.gender = gender
        changed = True
    birth_year = data.get("birth_year")
    if birth_year:
        try:
            birthday = date(int(birth_year), 1, 1)
        except (TypeError, ValueError):
            birthday = None
        if birthday is not None and uc_user.birthday != birthday:
            uc_user.birthday = birthday
            changed = True
    bio = data.get("bio")
    if isinstance(bio, str) and bio and uc_user.bio != bio[:200]:
        uc_user.bio = bio[:200]
        changed = True
    if changed:
        uc_user.updated_at = utcnow()
    return changed


def sync_uc_to_foundation(uc_user: Any) -> bool:
    """个人中心资料变更后写回基础域 users / user_profiles。"""
    from app.integration.auth_bridge import EXTERNAL_AUTH_MARKER, _foundation_engine

    if getattr(uc_user, "password_hash", None) != EXTERNAL_AUTH_MARKER:
        return False  # 独立个人中心账号，不存在基础域资料

    uid = str(uc_user.id)
    now = datetime.now(timezone.utc)
    gender = _GENDER_TO_FOUNDATION.get(str(uc_user.gender or ""))
    birth_year = uc_user.birthday.year if uc_user.birthday else None
    try:
        with _foundation_engine().begin() as conn:
            row = conn.execute(
                text("SELECT nickname FROM users WHERE id = :id AND status = 'active'"),
                {"id": uid},
            ).fetchone()
            if row is None:
                return False
            conn.execute(
                text("UPDATE users SET nickname = :nickname, updated_at = :now WHERE id = :id"),
                {"nickname": (uc_user.nickname or row.nickname)[:30], "now": now, "id": uid},
            )
            existing = conn.execute(
                text("SELECT user_id FROM user_profiles WHERE user_id = :id"),
                {"id": uid},
            ).fetchone()
            if existing is None:
                conn.execute(
                    text(
                        "INSERT INTO user_profiles (user_id, gender, birth_year, city, bio, created_at, updated_at) "
                        "VALUES (:id, :gender, :birth_year, NULL, :bio, :now, :now)"
                    ),
                    {"id": uid, "gender": gender, "birth_year": birth_year, "bio": uc_user.bio, "now": now},
                )
            else:
                conn.execute(
                    text(
                        "UPDATE user_profiles SET gender = :gender, birth_year = :birth_year, bio = :bio, "
                        "updated_at = :now WHERE user_id = :id"
                    ),
                    {"id": uid, "gender": gender, "birth_year": birth_year, "bio": uc_user.bio, "now": now},
                )
        return True
    except Exception as exc:  # noqa: BLE001 - 回写失败不阻断个人中心保存，记录告警
        logger.warning("个人中心资料回写基础域失败 user_id=%s err=%s", uid, exc)
        return False


__all__ = ["sync_foundation_to_uc", "sync_uc_to_foundation"]
