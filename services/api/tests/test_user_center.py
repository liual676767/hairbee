"""第五阶段个人中心后端测试。

覆盖：认证与越权、资料、手机号适配、收藏、报告/对比/趋势、积分幂等、
21 天计划、打卡日历、连续奖励防重复领取（含并发）、优惠券、会员、
邀请、通知、反馈、隐私授权、数据删除与账号注销。
"""
from __future__ import annotations

import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.user_center import care_service, seed_service
from app.user_center.config import UCConfig, reset_uc_config_cache
from app.user_center.db import UCDatabase
from app.user_center.errors import UCError
from app.user_center.models import (
    UCAccountDeletionAudit,
    UCCarePlan,
    UCCheckin,
    UCInviteCode,
    UCInviteRecord,
    UCMembership,
    UCNotification,
    UCPointLedger,
    UCReport,
    UCStreakRewardClaim,
    UCUser,
    UCUserCoupon,
)
from app.user_center.schemas import CheckinCreateIn, PlanCreateIn
from app.user_center.sms import send_verification_code
from app.user_center.timeutil import local_today

TODAY = local_today()
PWD = "Hb-" + secrets.token_urlsafe(12)


@dataclass
class Ctx:
    client: TestClient
    db: UCDatabase
    app: Any


@pytest.fixture()
def ctx(tmp_path, monkeypatch):
    # 演示种子口令只从环境变量读取（仓库不留固定口令），测试显式注入本次随机口令
    monkeypatch.setenv(seed_service.DEMO_PASSWORD_ENV, PWD)
    monkeypatch.setenv(seed_service.SECOND_PASSWORD_ENV, PWD)
    db = UCDatabase(f"sqlite:///{(tmp_path / 'user_center_test.db').as_posix()}")
    app = create_app(database=db, seed_demo=True, seed_today=TODAY, web_dist=tmp_path / "no-web")
    with TestClient(app) as client:
        yield Ctx(client=client, db=db, app=app)
    db.dispose()


def auth_header(client: TestClient, username: str, password: str = PWD) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def register(client: TestClient, username: str, *, nickname: str = "", invite_code: str = "") -> dict[str, Any]:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "password": PWD,
            "nickname": nickname or username.title(),
            "invite_code": invite_code,
            "agreed": True,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make_user(client: TestClient, username: str, **kwargs) -> tuple[dict[str, str], dict[str, Any]]:
    data = register(client, username, **kwargs)
    return bearer(data["access_token"]), data


def code_of(resp) -> str:
    if resp.status_code == 422:
        return "VALIDATION_ERROR"
    return resp.json()["error"]["code"]


# ============================== 认证与越权 ==============================
def test_all_user_center_endpoints_require_authentication(ctx: Ctx):
    client = ctx.client
    cases: list[tuple[str, str, dict[str, Any] | None]] = [
        ("POST", "/api/v1/auth/logout", None),
        ("GET", "/api/v1/auth/me", None),
        ("GET", "/api/v1/user-center/overview", None),
        ("GET", "/api/v1/user-center/profile", None),
        ("PATCH", "/api/v1/user-center/profile", {"nickname": "x"}),
        ("POST", "/api/v1/user-center/phone/send-code", {"phone": "13900001111"}),
        ("POST", "/api/v1/user-center/phone/bind", {"phone": "13900001111", "code": "123456"}),
        ("GET", "/api/v1/user-center/favorites", None),
        ("POST", "/api/v1/user-center/favorites", {"item_type": "tip", "item_id": "tip-1", "title": "t"}),
        ("DELETE", "/api/v1/user-center/favorites/x", None),
        ("GET", "/api/v1/user-center/reports", None),
        ("GET", "/api/v1/user-center/reports/compare", None),
        ("GET", "/api/v1/user-center/reports/x", None),
        ("GET", "/api/v1/user-center/hair-trends", None),
        ("GET", "/api/v1/user-center/points", None),
        ("GET", "/api/v1/user-center/coupons", None),
        ("POST", "/api/v1/user-center/coupons/x/claim", None),
        ("GET", "/api/v1/user-center/plans", None),
        ("POST", "/api/v1/user-center/plans", {"title": "计划", "goal": "oil_control"}),
        ("GET", "/api/v1/user-center/plans/x", None),
        ("GET", "/api/v1/user-center/checkins/today", None),
        ("POST", "/api/v1/user-center/checkins", {"note": ""}),
        ("GET", "/api/v1/user-center/checkins/calendar", None),
        ("GET", "/api/v1/user-center/checkins/rewards", None),
        ("POST", "/api/v1/user-center/checkins/rewards/claim", {"milestone": 3}),
        ("GET", "/api/v1/user-center/membership", None),
        ("POST", "/api/v1/user-center/membership/subscribe", {"plan_code": "plus"}),
        ("GET", "/api/v1/user-center/invites", None),
        ("POST", "/api/v1/user-center/invites/claim", None),
        ("GET", "/api/v1/user-center/notifications", None),
        ("POST", "/api/v1/user-center/notifications/read-all", None),
        ("POST", "/api/v1/user-center/notifications/x/read", None),
        ("GET", "/api/v1/user-center/feedback", None),
        ("POST", "/api/v1/user-center/feedback", {"category": "other", "content": "这是一条足够长的反馈内容"}),
        ("GET", "/api/v1/user-center/privacy/consents", None),
        ("PUT", "/api/v1/user-center/privacy/consents/marketing_messages", {"granted": True}),
        ("GET", "/api/v1/user-center/privacy/data-summary", None),
        ("POST", "/api/v1/user-center/privacy/data-deletion", {"scopes": ["favorites"]}),
        ("POST", "/api/v1/user-center/account/delete", {"password": PWD, "confirmation": "确认注销"}),
        ("GET", "/api/v1/user-center/integrations/status", None),
        ("POST", "/api/v1/user-center/integrations/wechat/bind", None),
    ]
    for method, path, body in cases:
        kwargs: dict[str, Any] = {}
        if body is not None:
            kwargs["json"] = body
        resp = client.request(method, path, **kwargs)
        assert resp.status_code == 401, f"{method} {path} -> {resp.status_code} {resp.text}"
        assert resp.json()["error"]["code"] in {"AUTH_REQUIRED", "TOKEN_INVALID", "TOKEN_EXPIRED"}
        if method not in {"POST"} or path != "/api/v1/auth/login":
            assert "www-authenticate" in {k.lower() for k in resp.headers.keys()}


def test_invalid_tampered_and_logged_out_tokens_are_rejected(ctx: Ctx):
    client = ctx.client
    headers = auth_header(client, "demo")
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401
    tampered = headers["Authorization"][:-2] + "xx"
    assert client.get("/api/v1/auth/me", headers={"Authorization": tampered}).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    after = client.get("/api/v1/auth/me", headers=headers)
    assert after.status_code == 401 and after.json()["error"]["code"] == "TOKEN_INVALID"


def test_register_login_validation_and_realtime_welcome_benefits(ctx: Ctx):
    client = ctx.client
    bad = client.post(
        "/api/v1/auth/register",
        json={"username": "newbie", "password": "short", "nickname": "新人", "invite_code": "", "agreed": True},
    )
    assert bad.status_code == 422
    no_agree = client.post(
        "/api/v1/auth/register",
        json={"username": "newbie", "password": PWD, "nickname": "新人", "invite_code": "", "agreed": False},
    )
    assert no_agree.status_code == 400 and no_agree.json()["error"]["code"] == "CONSENT_REQUIRED"
    weak = client.post(
        "/api/v1/auth/register",
        json={"username": "newbie", "password": "abcdefgh", "nickname": "新人", "agreed": True},
    )
    assert weak.status_code == 422

    created = client.post(
        "/api/v1/auth/register",
        json={"username": "newbie", "password": PWD, "nickname": "新人", "invite_code": "NOPE0000", "agreed": True},
    )
    assert created.status_code == 400 and created.json()["error"]["code"] == "INVALID_INVITE_CODE"

    data = register(client, "newbie", nickname="新人")
    headers = bearer(data["access_token"])
    assert data["user"]["nickname"] == "新人"
    assert data["user"]["phone_bound"] is False
    duplicate = client.post(
        "/api/v1/auth/register",
        json={"username": "newbie", "password": PWD, "nickname": "重复", "agreed": True},
    )
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "USERNAME_TAKEN"

    overview = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert overview["stats"]["points_balance"] == 100
    assert overview["stats"]["coupons_usable"] == 1
    assert overview["stats"]["unread_notifications"] == 1
    assert overview["plan"] is None
    points = client.get("/api/v1/user-center/points", headers=headers).json()
    assert points["balance"] == 100 and points["entries"][0]["title"] == "新友见面礼"
    coupons = client.get("/api/v1/user-center/coupons", headers=headers).json()
    assert [c["template_code"] for c in coupons["my_coupons"]] == ["WELCOME15"]
    consents = client.get("/api/v1/user-center/privacy/consents", headers=headers).json()
    assert {item["type"]: item["granted"] for item in consents["items"]}["privacy_policy"] is True
    assert consents["required_granted"] is True

    wrong = client.post("/api/v1/auth/login", json={"username": "newbie", "password": "WrongPass1"})
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"
    logged = client.post("/api/v1/auth/login", json={"username": "newbie", "password": PWD})
    assert logged.status_code == 200 and logged.json()["user"]["id"] == data["user"]["id"]


def test_register_with_invite_code_creates_real_invite_record_and_notification(ctx: Ctx):
    client = ctx.client
    demo_headers = auth_header(client, "demo")
    before = client.get("/api/v1/user-center/invites", headers=demo_headers).json()
    assert before["invite_code"] == "HAIRBEE8"
    assert before["invite_count"] == 1 and before["records"][0]["invitee_label"] == "小**"

    invited = register(client, "friend01", nickname="阿糖", invite_code="hairbee8")
    headers = bearer(invited["access_token"])
    after = client.get("/api/v1/user-center/invites", headers=demo_headers).json()
    assert after["invite_count"] == 2
    assert after["records"][0]["invitee_label"] == "阿**"
    assert after["records"][0]["status"] == "registered"
    assert after["records"][0]["reward_status"] == "unconfigured"
    assert after["reward"]["configured"] is False

    notifs = client.get("/api/v1/user-center/notifications", headers=demo_headers).json()
    assert any("邀请码注册" in item["title"] for item in notifs["items"])
    # 被邀请人自身的邀请记录不应看到邀请人的记录
    own = client.get("/api/v1/user-center/invites", headers=headers).json()
    assert own["invite_count"] == 0
    stats = client.get("/api/v1/user-center/overview", headers=demo_headers).json()["stats"]
    assert stats["invited_count"] == 2
    assert stats["unread_notifications"] == after_unread(client, demo_headers)


def after_unread(client: TestClient, headers: dict[str, str]) -> int:
    return client.get("/api/v1/user-center/notifications", headers=headers).json()["unread_count"]


# ============================== 资料与手机号 ==============================
def test_profile_update_persists_and_validates(ctx: Ctx):
    client = ctx.client
    headers = auth_header(client, "demo")
    resp = client.patch(
        "/api/v1/user-center/profile",
        headers=headers,
        json={
            "nickname": "蜜糖小姐",
            "avatar": "sun",
            "gender": "female",
            "birthday": "2004-02-29",
            "hair_type": "wavy",
            "scalp_type": "sensitive",
            "bio": "敏感头皮，偏爱精简配方。",
        },
    )
    assert resp.status_code == 200, resp.text
    user = resp.json()["user"]
    assert user["nickname"] == "蜜糖小姐" and user["avatar"] == "sun" and user["hair_type"] == "wavy"
    assert user["scalp_type_label"] == "敏感"
    reloaded = client.get("/api/v1/user-center/profile", headers=headers).json()["user"]
    assert reloaded["birthday"] == "2004-02-29" and reloaded["bio"] == "敏感头皮，偏爱精简配方。"
    # 清空生日（显式 null）允许
    cleared = client.patch("/api/v1/user-center/profile", headers=headers, json={"birthday": None})
    assert cleared.status_code == 200 and cleared.json()["user"]["birthday"] is None
    # 非法值
    assert client.patch("/api/v1/user-center/profile", headers=headers, json={"nickname": "   "}).status_code == 422
    assert client.patch("/api/v1/user-center/profile", headers=headers, json={"avatar": "http://evil"}).status_code == 422
    assert client.patch("/api/v1/user-center/profile", headers=headers, json={"birthday": "2099-01-01"}).status_code == 400
    assert client.patch("/api/v1/user-center/profile", headers=headers, json={"hair_type": "curly"}).status_code == 200


def test_phone_binding_adapter_flow_rate_limit_attempts_and_duplicate(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "phoneuser")
    new_phone = "13912345678"
    # 已被 demo 绑定的手机号不可发送验证码
    taken = client.post("/api/v1/user-center/phone/send-code", headers=headers, json={"phone": "13800000001"})
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "PHONE_ALREADY_BOUND"
    first = client.post("/api/v1/user-center/phone/send-code", headers=headers, json={"phone": new_phone})
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["configured"] is True and body["provider"] == "local" and body["mode"] == "local_dev"
    assert len(body["dev_code"]) == 6 and body["expires_in"] == 300
    # 60 秒内重发被限流
    limited = client.post("/api/v1/user-center/phone/send-code", headers=headers, json={"phone": new_phone})
    assert limited.status_code == 429 and limited.json()["error"]["code"] == "SMS_RATE_LIMITED"

    # 同一验证码但手机号不匹配 -> 无记录
    mismatch = client.post(
        "/api/v1/user-center/phone/bind", headers=headers, json={"phone": "13900001111", "code": body["dev_code"]}
    )
    assert mismatch.status_code == 400 and mismatch.json()["error"]["code"] == "CODE_NOT_FOUND"
    # 错误验证码累计尝试次数；剩余次数递减
    wrong_code = "000000" if body["dev_code"] != "000000" else "111111"
    wrong = client.post("/api/v1/user-center/phone/bind", headers=headers, json={"phone": new_phone, "code": wrong_code})
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "INVALID_VERIFICATION_CODE"
    assert wrong.json()["error"]["details"]["attempts_remaining"] == 4
    # 正确验证码绑定成功并写入数据库
    bound = client.post(
        "/api/v1/user-center/phone/bind", headers=headers, json={"phone": new_phone, "code": body["dev_code"]}
    )
    assert bound.status_code == 200, bound.text
    assert bound.json()["user"]["phone_bound"] is True
    assert bound.json()["user"]["phone_masked"] == "139****5678"
    # 已绑定手机号可用于登录
    login = client.post("/api/v1/auth/login", json={"username": new_phone, "password": PWD})
    assert login.status_code == 200
    # 重复使用同一验证码失败
    reused = client.post("/api/v1/user-center/phone/bind", headers=headers, json={"phone": new_phone, "code": body["dev_code"]})
    assert reused.status_code == 400
    # 数据库确已更新
    with ctx.db.session() as s:
        user = s.get(UCUser, data["user"]["id"])
        assert user.phone == new_phone and user.phone_verified_at is not None


def test_sms_adapter_reports_unconfigured_without_silent_fake_success():
    cfg = UCConfig(
        env="production",
        jwt_secret="prod-secret-value",
        token_ttl_seconds=3600,
        sms_provider="aliyun",
        sms_code_ttl_seconds=300,
        sms_resend_seconds=60,
        sms_max_attempts=5,
        seed_demo=False,
        expose_dev_code=False,
    )
    with pytest.raises(UCError) as exc:
        send_verification_code("13900001111", "123456", cfg)
    assert exc.value.code == "SMS_PROVIDER_NOT_CONFIGURED" and exc.value.status_code == 503
    assert exc.value.details["configured"] is False


# ============================== 收藏 ==============================
def test_favorites_crud_ownership_and_realtime_overview(ctx: Ctx):
    client = ctx.client
    headers, _ = make_user(client, "favuser")
    other_headers, _ = make_user(client, "favother")
    empty = client.get("/api/v1/user-center/favorites", headers=headers).json()
    assert empty["total"] == 0 and empty["items"] == []

    payload = {"item_type": "tip", "item_id": "tip-01", "title": "温水洗头", "subtitle": "38℃ 水温更友好"}
    created = client.post("/api/v1/user-center/favorites", headers=headers, json=payload)
    assert created.status_code == 201, created.text
    fav_id = created.json()["favorite"]["id"]
    dup = client.post("/api/v1/user-center/favorites", headers=headers, json=payload)
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "ALREADY_FAVORITED"
    assert client.post("/api/v1/user-center/favorites", headers=headers, json={**payload, "item_id": "tip-02"}).status_code == 201
    listed = client.get("/api/v1/user-center/favorites?item_type=tip", headers=headers).json()
    assert listed["total"] == 2
    assert client.get("/api/v1/user-center/favorites?item_type=bad", headers=headers).status_code == 400
    overview = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert overview["stats"]["favorites"] == 2

    # 他人不能删除或查看我的收藏
    denied = client.delete(f"/api/v1/user-center/favorites/{fav_id}", headers=other_headers)
    assert denied.status_code == 404 and denied.json()["error"]["code"] == "FAVORITE_NOT_FOUND"
    assert client.get("/api/v1/user-center/favorites", headers=other_headers).json()["total"] == 0
    deleted = client.delete(f"/api/v1/user-center/favorites/{fav_id}", headers=headers)
    assert deleted.status_code == 200
    assert client.get("/api/v1/user-center/favorites", headers=headers).json()["total"] == 1
    assert client.get("/api/v1/user-center/overview", headers=headers).json()["stats"]["favorites"] == 1
    again = client.delete(f"/api/v1/user-center/favorites/{fav_id}", headers=headers)
    assert again.status_code == 404


# ============================== 报告 / 对比 / 趋势 ==============================
def test_reports_compare_trends_and_cross_user_isolation(ctx: Ctx):
    client = ctx.client
    demo = auth_header(client, "demo")
    other = auth_header(client, "xiaoman")
    reports = client.get("/api/v1/user-center/reports", headers=demo).json()
    assert reports["total"] == 4
    assert [r["overall_score"] for r in reports["items"]] == [73, 68, 63, 60]
    newest_id, second_id = reports["items"][0]["id"], reports["items"][1]["id"]

    detail = client.get(f"/api/v1/user-center/reports/{newest_id}", headers=demo).json()["report"]
    assert detail["overall_score"] == 73 and len(detail["metric_items"]) == 6
    assert detail["metrics"]["scalp_health"] == 76 and len(detail["recommendations"]) == 3
    # 他人报告不可读
    denied = client.get(f"/api/v1/user-center/reports/{newest_id}", headers=other)
    assert denied.status_code == 404 and denied.json()["error"]["code"] == "REPORT_NOT_FOUND"

    default_cmp = client.get("/api/v1/user-center/reports/compare", headers=demo).json()
    assert default_cmp["base"]["id"] == second_id and default_cmp["target"]["id"] == newest_id
    assert default_cmp["overall"]["delta"] == 5 and default_cmp["overall"]["direction"] == "improved"
    scalp = next(m for m in default_cmp["metrics"] if m["key"] == "scalp_health")
    assert scalp["base"] == 67 and scalp["target"] == 76 and scalp["delta"] == 9
    assert default_cmp["days_between"] == 21
    assert len(default_cmp["insights"]) == 3
    explicit = client.get(
        f"/api/v1/user-center/reports/compare?base_id={reports['items'][3]['id']}&target_id={newest_id}", headers=demo
    ).json()
    assert explicit["overall"]["delta"] == 13 and explicit["days_between"] == 63
    same = client.get(f"/api/v1/user-center/reports/compare?base_id={newest_id}&target_id={newest_id}", headers=demo)
    assert same.status_code == 400 and same.json()["error"]["code"] == "SAME_REPORT"
    partial = client.get(f"/api/v1/user-center/reports/compare?base_id={newest_id}", headers=demo)
    assert partial.status_code == 400 and partial.json()["error"]["code"] == "COMPARE_PARAMS_INCOMPLETE"
    # 跨用户报告 ID 参与对比 -> 404，不泄露
    cross = client.get(
        f"/api/v1/user-center/reports/compare?base_id={second_id}&target_id={newest_id}", headers=other
    )
    assert cross.status_code == 404 and cross.json()["error"]["code"] == "REPORT_NOT_FOUND"

    trend = client.get("/api/v1/user-center/hair-trends?metric=scalp_health", headers=demo).json()
    assert trend["metric_label"] == "头皮健康" and trend["report_count"] == 4
    assert [p["value"] for p in trend["points"]] == [55, 60, 67, 76]
    assert trend["delta"] == 21 and trend["direction"] == "up" and trend["direction_label"] == "稳步上升"
    assert trend["best"]["value"] == 76 and trend["worst"]["value"] == 55 and trend["average"] == 64.5
    overall = client.get("/api/v1/user-center/hair-trends", headers=demo).json()
    assert overall["metric"] == "overall" and overall["delta"] == 13 and len(overall["available_metrics"]) == 7
    assert client.get("/api/v1/user-center/hair-trends?metric=unknown", headers=demo).status_code == 400

    # 新用户没有报告：明确返回空趋势与“至少两份报告”提示
    empty_headers, _ = make_user(client, "noreports")
    empty_trend = client.get("/api/v1/user-center/hair-trends", headers=empty_headers).json()
    assert empty_trend["points"] == [] and empty_trend["direction"] == "none" and empty_trend["average"] is None
    need_two = client.get("/api/v1/user-center/reports/compare", headers=empty_headers)
    assert need_two.status_code == 400 and need_two.json()["error"]["code"] == "NEED_TWO_REPORTS"
    demo_report_iso = client.get(f"/api/v1/user-center/reports/{newest_id}", headers=empty_headers)
    assert demo_report_iso.status_code == 404


# ============================== 21 天计划 / 打卡 / 奖励 ==============================
def test_plan_creation_limits_tasks_and_same_day_checkin_linking(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "planner1")
    uid = data["user"]["id"]
    # 先打卡，再创建计划：今天的打卡应自动计入计划第 1 天，不重复发分
    first = client.post("/api/v1/user-center/checkins", headers=headers, json={"note": "先打卡再立计划"})
    assert first.status_code == 201, first.text
    assert first.json()["points_awarded"] == 5 and first.json()["points_balance"] == 105
    created = client.post(
        "/api/v1/user-center/plans", headers=headers, json={"title": "控油 21 天", "goal": "oil_control"}
    )
    assert created.status_code == 201, created.text
    plan = created.json()["plan"]
    assert len(plan["days"]) == 21
    assert plan["completed_days"] == 1 and plan["today_checked"] is True and plan["progress_percent"] == 5
    assert plan["days"][0]["state"] == "done" and plan["days"][0]["category"] == "cleanse"
    assert plan["days"][20]["category"] == "strengthen"
    assert plan["current_day"] == 1 and plan["days"][1]["state"] == "upcoming"
    again = client.post("/api/v1/user-center/plans", headers=headers, json={"title": "第二个", "goal": "hairline"})
    assert again.status_code == 409 and again.json()["error"]["code"] == "ACTIVE_PLAN_EXISTS"
    # 同一天再次打卡仍被拒绝，不重复发分
    dup = client.post("/api/v1/user-center/checkins", headers=headers, json={"note": "再打一次"})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "ALREADY_CHECKED_IN"
    points = client.get("/api/v1/user-center/points", headers=headers).json()
    assert points["balance"] == 105 and len(points["entries"]) == 2
    with ctx.db.session() as s:
        assert s.scalar(select(func.count()).select_from(UCCheckin).where(UCCheckin.user_id == uid)) == 1
        checkin = s.scalar(select(UCCheckin).where(UCCheckin.user_id == uid))
        assert checkin.plan_id == plan["id"] and checkin.day_number == 1

    # 他人不能访问该计划
    other_headers, _ = make_user(client, "planner2")
    assert client.get(f"/api/v1/user-center/plans/{plan['id']}", headers=other_headers).status_code == 404
    assert client.get("/api/v1/user-center/plans", headers=other_headers).json()["active_plan"] is None
    assert client.post("/api/v1/user-center/plans", headers=other_headers, json={"title": "我的计划", "goal": "repair_damage"}).status_code == 201


def test_checkin_calendar_and_streak_rewards_are_realtime(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "streakuser")
    uid = data["user"]["id"]
    sim_start = TODAY - timedelta(days=6)
    with ctx.db.session() as s:
        care_service.create_plan(s, uid, PlanCreateIn(title="舒缓计划", goal="scalp_soothing"), today=sim_start)
        for offset in range(7):
            care_service.create_checkin(
                s, uid, CheckinCreateIn(note=f"第{offset + 1}天"), today=sim_start + timedelta(days=offset)
            )

    today_state = client.get("/api/v1/user-center/checkins/today", headers=headers).json()
    assert today_state["current_streak"] == 7 and today_state["plan"]["current_day"] == 7
    calendar = client.get(f"/api/v1/user-center/checkins/calendar?year={TODAY.year}&month={TODAY.month}", headers=headers).json()
    assert calendar["checked_days"] >= 1
    today_cell = next(d for d in calendar["days"] if d["date"] == TODAY.isoformat())
    assert today_cell["checked"] is True and today_cell["is_today"] is True and today_cell["plan_day"] == 7
    future_cells = [d for d in calendar["days"] if d["date"] > TODAY.isoformat()]
    assert future_cells and all(not d["checked"] and d["is_future"] for d in future_cells)
    assert client.get("/api/v1/user-center/checkins/calendar?year=1999&month=1", headers=headers).status_code == 422
    assert client.get("/api/v1/user-center/checkins/calendar?year=2026&month=13", headers=headers).status_code == 422

    rewards = client.get("/api/v1/user-center/checkins/rewards", headers=headers).json()
    statuses = {t["milestone"]: t["status"] for t in rewards["tiers"]}
    assert statuses == {3: "claimable", 7: "claimable", 14: "locked", 21: "locked"}
    assert rewards["current_streak"] == 7 and rewards["claimable_points_total"] == 30
    balance_before = client.get("/api/v1/user-center/points", headers=headers).json()["balance"]
    assert balance_before == 100 + 7 * 5

    claim = client.post("/api/v1/user-center/checkins/rewards/claim", headers=headers, json={"milestone": 3})
    assert claim.status_code == 200, claim.text
    assert claim.json()["points_awarded"] == 10
    assert claim.json()["points_balance"] == balance_before + 10
    after_claim = claim.json()["rewards"]
    assert next(t for t in after_claim["tiers"] if t["milestone"] == 3)["status"] == "claimed"
    # 重复领取同一档位被拒绝，积分、流水、领取记录都不增加
    dup = client.post("/api/v1/user-center/checkins/rewards/claim", headers=headers, json={"milestone": 3})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "REWARD_ALREADY_CLAIMED"
    locked = client.post("/api/v1/user-center/checkins/rewards/claim", headers=headers, json={"milestone": 14})
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "STREAK_NOT_REACHED"
    assert locked.json()["error"]["details"]["remaining"] == 7
    invalid = client.post("/api/v1/user-center/checkins/rewards/claim", headers=headers, json={"milestone": 5})
    assert invalid.status_code == 400 and invalid.json()["error"]["code"] == "INVALID_MILESTONE"

    points = client.get("/api/v1/user-center/points", headers=headers).json()
    assert points["balance"] == balance_before + 10
    assert [e["entry_type"] for e in points["entries"]].count("streak_reward") == 1
    overview = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert overview["stats"]["points_balance"] == balance_before + 10
    assert 3 not in overview["rewards"]["claimable_milestones"] and 7 in overview["rewards"]["claimable_milestones"]
    with ctx.db.session() as s:
        claim_rows = s.scalars(select(UCStreakRewardClaim).where(UCStreakRewardClaim.user_id == uid)).all()
        assert [(r.milestone, r.points) for r in claim_rows] == [(3, 10)]
        ledgers = s.scalars(
            select(UCPointLedger).where(UCPointLedger.user_id == uid, UCPointLedger.entry_type == "streak_reward")
        ).all()
        assert len(ledgers) == 1 and ledgers[0].idempotency_key == f"streak:{uid}:3"


def test_concurrent_streak_reward_claim_only_succeeds_once(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "raceuser")
    uid = data["user"]["id"]
    sim_start = TODAY - timedelta(days=6)
    with ctx.db.session() as s:
        for offset in range(7):
            care_service.create_checkin(
                s, uid, CheckinCreateIn(note="并发测试"), today=sim_start + timedelta(days=offset)
            )

    barrier = threading.Barrier(2)

    def worker() -> str:
        session = ctx.db.session_factory()
        try:
            barrier.wait(timeout=5)
            care_service.claim_streak_reward(session, uid, 7, today=TODAY)
            session.commit()
            return "ok"
        except UCError as exc:
            session.rollback()
            return exc.code
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: worker(), range(2)))
    assert sorted(results) == ["REWARD_ALREADY_CLAIMED", "ok"], results

    points = client.get("/api/v1/user-center/points", headers=headers).json()
    # 100 见面礼 + 7*5 打卡 + 20 七天奖励；只加一次
    assert points["balance"] == 155
    with ctx.db.session() as s:
        assert s.scalar(select(func.count()).select_from(UCStreakRewardClaim).where(UCStreakRewardClaim.user_id == uid, UCStreakRewardClaim.milestone == 7)) == 1
        reward_ledgers = s.scalars(
            select(UCPointLedger).where(UCPointLedger.user_id == uid, UCPointLedger.entry_type == "streak_reward")
        ).all()
        assert len(reward_ledgers) == 1 and reward_ledgers[0].amount == 20
        account_entries = points["entries"]
        assert len(account_entries) == 1 + 7 + 1


def test_21_day_plan_completes_and_milestones_claim_once(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "fullplan")
    uid = data["user"]["id"]
    sim_start = TODAY - timedelta(days=20)
    with ctx.db.session() as s:
        care_service.create_plan(s, uid, PlanCreateIn(title="21 天修护", goal="repair_damage"), today=sim_start)
        for offset in range(21):
            result = care_service.create_checkin(
                s, uid, CheckinCreateIn(note=""), today=sim_start + timedelta(days=offset)
            )
        plan = s.scalar(select(UCCarePlan).where(UCCarePlan.user_id == uid))
        assert plan.status == "completed"
        assert len(plan_completed_checkins(s, uid)) == 21
    assert result["plan"]["status"] == "completed" and result["plan"]["completed_days"] == 21 and result["plan"]["progress_percent"] == 100
    assert result["current_streak"] == 21
    assert result["newly_claimable_milestones"] == [3, 7, 14, 21]
    listed = client.get("/api/v1/user-center/plans", headers=headers).json()
    assert listed["active_plan"] is None and len(listed["history"]) == 1
    assert listed["history"][0]["status"] == "completed" and listed["history"][0]["completed_days"] == 21
    # 完成后可开启新一期计划
    new_plan = client.post("/api/v1/user-center/plans", headers=headers, json={"title": "第二期", "goal": "hairline"})
    assert new_plan.status_code == 201
    # 四个档位逐一领取；重复调用全部 409
    for milestone, points in [(3, 10), (7, 20), (14, 40), (21, 80)]:
        resp = client.post("/api/v1/user-center/checkins/rewards/claim", headers=headers, json={"milestone": milestone})
        assert resp.status_code == 200, resp.text
        assert resp.json()["points_awarded"] == points
        dup = client.post("/api/v1/user-center/checkins/rewards/claim", headers=headers, json={"milestone": milestone})
        assert dup.status_code == 409 and dup.json()["error"]["code"] == "REWARD_ALREADY_CLAIMED"
    points = client.get("/api/v1/user-center/points", headers=headers).json()
    assert points["balance"] == 100 + 21 * 5 + 10 + 20 + 40 + 80


def plan_completed_checkins(session, uid):
    return session.scalars(select(UCCheckin).where(UCCheckin.user_id == uid)).all()


# ============================== 优惠券 / 会员 / 邀请未配置 ==============================
def test_coupons_claim_stock_and_payment_unconfigured(ctx: Ctx):
    client = ctx.client
    headers, _ = make_user(client, "couponuser")
    listing = client.get("/api/v1/user-center/coupons", headers=headers).json()
    assert listing["payment"]["configured"] is False and listing["payment"]["status"] == "unconfigured"
    assert [c["template_code"] for c in listing["my_coupons"]] == ["WELCOME15"]
    assert listing["usable_count"] == 1
    templates = {t["code"]: t for t in listing["available_templates"]}
    assert templates["WELCOME15"]["claimed"] is True and templates["FULL99"]["can_claim"] is True
    full99_before = templates["FULL99"]["stock"]

    claimed = client.post(f"/api/v1/user-center/coupons/{templates['FULL99']['id']}/claim", headers=headers)
    assert claimed.status_code == 201, claimed.text
    coupon = claimed.json()["coupon"]
    assert coupon["template_code"] == "FULL99" and coupon["status"] == "unused" and coupon["expires_at"]
    dup = client.post(f"/api/v1/user-center/coupons/{templates['FULL99']['id']}/claim", headers=headers)
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "COUPON_ALREADY_CLAIMED"
    after = client.get("/api/v1/user-center/coupons", headers=headers).json()
    assert after["usable_count"] == 2
    full99_after = next(t for t in after["available_templates"] if t["code"] == "FULL99")
    assert full99_after["stock"] == full99_before - 1
    overview = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert overview["stats"]["coupons_usable"] == 2
    assert client.post("/api/v1/user-center/coupons/not-exist/claim", headers=headers).status_code == 404

    # 支付未接入：会员购买明确返回 503 未配置，且不改变会员状态
    pre = client.get("/api/v1/user-center/membership", headers=headers).json()
    assert pre["current"]["active"] is False and pre["current"]["plan_code"] == "free"
    sub = client.post("/api/v1/user-center/membership/subscribe", headers=headers, json={"plan_code": "plus"})
    assert sub.status_code == 503
    assert sub.json()["error"]["code"] == "PAYMENT_NOT_CONFIGURED"
    assert sub.json()["error"]["details"]["configured"] is False
    post = client.get("/api/v1/user-center/membership", headers=headers).json()
    assert post["current"]["active"] is False
    assert client.post("/api/v1/user-center/membership/subscribe", headers=headers, json={"plan_code": "free"}).status_code == 404
    assert client.post("/api/v1/user-center/membership/subscribe", headers=headers, json={"plan_code": "nope"}).status_code == 404


def test_membership_invites_wechat_status_are_explicitly_unconfigured(ctx: Ctx):
    client = ctx.client
    demo = auth_header(client, "demo")
    member = client.get("/api/v1/user-center/membership", headers=demo).json()
    assert member["current"]["active"] is True and member["current"]["plan_code"] == "plus"
    assert member["current"]["days_remaining"] == 20 and member["payment"]["configured"] is False
    assert [p["code"] for p in member["plans"]] == ["free", "plus", "pro"]
    assert member["plans"][1]["is_current"] is True and member["plans"][2]["is_current"] is False
    assert len(member["plans"][1]["benefits"]) == 5

    invites = client.get("/api/v1/user-center/invites", headers=demo).json()
    assert invites["invite_count"] == 1 and invites["registered_count"] == 1
    reward = invites["reward"]
    assert reward["configured"] is False and reward["status"] == "unconfigured"
    assert reward["code"] == "INVITE_REWARD_NOT_CONFIGURED"
    claim = client.post("/api/v1/user-center/invites/claim", headers=demo)
    assert claim.status_code == 503 and claim.json()["error"]["code"] == "INVITE_REWARD_NOT_CONFIGURED"
    # 未配置不会产生任何奖励积分
    points = client.get("/api/v1/user-center/points", headers=demo).json()
    assert points["balance"] == 125

    status = client.get("/api/v1/user-center/integrations/status", headers=demo).json()["integrations"]
    for key, expected_code in (
        ("wechat", "WECHAT_NOT_CONFIGURED"),
        ("payment", "PAYMENT_NOT_CONFIGURED"),
        ("invite_reward", "INVITE_REWARD_NOT_CONFIGURED"),
    ):
        assert status[key]["configured"] is False and status[key]["status"] == "unconfigured"
        assert status[key]["code"] == expected_code and status[key]["message"]
    assert status["sms"]["configured"] is True and status["sms"]["mode"] == "local_dev"
    wechat = client.post("/api/v1/user-center/integrations/wechat/bind", headers=demo)
    assert wechat.status_code == 503 and wechat.json()["error"]["code"] == "WECHAT_NOT_CONFIGURED"
    assert wechat.json()["error"]["details"]["configured"] is False
    # 未配置状态也在 overview 中返回，前端可实时展示
    overview = client.get("/api/v1/user-center/overview", headers=demo).json()
    assert overview["integrations"]["payment"]["status"] == "unconfigured"
    assert overview["membership"]["plan_name"] == "养护会员" and overview["membership"]["active"] is True


# ============================== 通知 / 反馈 ==============================
def test_notifications_read_flow_and_ownership(ctx: Ctx):
    client = ctx.client
    demo = auth_header(client, "demo")
    other = auth_header(client, "xiaoman")
    listing = client.get("/api/v1/user-center/notifications", headers=demo).json()
    assert listing["total"] >= 5 and listing["unread_count"] == 3
    unread = client.get("/api/v1/user-center/notifications?filter=unread", headers=demo).json()
    assert len(unread["items"]) == 3 and all(not item["is_read"] for item in unread["items"])
    assert client.get("/api/v1/user-center/notifications?filter=bad", headers=demo).status_code == 400
    target = unread["items"][0]
    # 他人不能标记我的通知
    denied = client.post(f"/api/v1/user-center/notifications/{target['id']}/read", headers=other)
    assert denied.status_code == 404 and denied.json()["error"]["code"] == "NOTIFICATION_NOT_FOUND"
    read = client.post(f"/api/v1/user-center/notifications/{target['id']}/read", headers=demo).json()
    assert read["notification"]["is_read"] is True and read["unread_count"] == 2
    # 幂等重复标记不报错
    again = client.post(f"/api/v1/user-center/notifications/{target['id']}/read", headers=demo)
    assert again.status_code == 200 and again.json()["unread_count"] == 2
    overview_mid = client.get("/api/v1/user-center/overview", headers=demo).json()
    assert overview_mid["stats"]["unread_notifications"] == 2
    all_read = client.post("/api/v1/user-center/notifications/read-all", headers=demo).json()
    assert all_read["unread_count"] == 0 and all_read["updated"] == 2
    assert client.get("/api/v1/user-center/notifications?filter=unread", headers=demo).json()["items"] == []
    assert client.get("/api/v1/user-center/overview", headers=demo).json()["stats"]["unread_notifications"] == 0
    # 他人未读数不受影响
    assert client.get("/api/v1/user-center/notifications", headers=other).json()["unread_count"] == 1


def test_feedback_submit_list_validation_and_isolation(ctx: Ctx):
    client = ctx.client
    headers, _ = make_user(client, "fbuser")
    other, _ = make_user(client, "fbother")
    initial = client.get("/api/v1/user-center/feedback", headers=headers).json()
    assert initial["total"] == 0 and len(initial["categories"]) == 5
    short = client.post("/api/v1/user-center/feedback", headers=headers, json={"category": "report", "content": "太短了"})
    assert short.status_code == 422
    bad_cat = client.post(
        "/api/v1/user-center/feedback", headers=headers, json={"category": "spam", "content": "这是一条长度足够的反馈内容"}
    )
    assert bad_cat.status_code == 422
    created = client.post(
        "/api/v1/user-center/feedback",
        headers=headers,
        json={"category": "report", "content": "报告里的历史对比希望可以导出为图片，方便保存。", "contact": "微信 test_fb"},
    )
    assert created.status_code == 201, created.text
    fb = created.json()["feedback"]
    assert fb["status"] == "open" and fb["category_label"] == "报告问题" and fb["reply"] is None
    listed = client.get("/api/v1/user-center/feedback", headers=headers).json()
    assert listed["total"] == 1 and listed["items"][0]["id"] == fb["id"]
    assert client.get("/api/v1/user-center/feedback", headers=other).json()["total"] == 0
    notifs = client.get("/api/v1/user-center/notifications", headers=headers).json()
    assert notifs["items"][0]["title"] == "意见反馈已提交"
    # 演示账号的预置反馈为已回复状态
    demo = auth_header(client, "demo")
    demo_fb = client.get("/api/v1/user-center/feedback", headers=demo).json()["items"]
    assert len(demo_fb) == 1 and demo_fb[0]["status"] == "replied" and demo_fb[0]["reply"]


# ============================== 隐私授权 / 数据删除 / 账号注销 ==============================
def test_privacy_consents_toggle_required_protection_and_persistence(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "privacyuser")
    consents = client.get("/api/v1/user-center/privacy/consents", headers=headers).json()
    states = {item["type"]: item for item in consents["items"]}
    assert states["privacy_policy"]["required"] is True and states["privacy_policy"]["granted"] is True
    assert states["marketing_messages"]["granted"] is False and states["marketing_messages"]["required"] is False
    assert consents["granted_count"] == 2 and consents["required_granted"] is True

    # 必选协议不可撤回
    deny = client.put("/api/v1/user-center/privacy/consents/privacy_policy", headers=headers, json={"granted": False})
    assert deny.status_code == 409 and deny.json()["error"]["code"] == "REQUIRED_CONSENT"
    # 可选授权开启 -> 落库 -> 关闭 -> 落库
    on = client.put("/api/v1/user-center/privacy/consents/marketing_messages", headers=headers, json={"granted": True})
    assert on.status_code == 200 and on.json()["consent"]["granted"] is True and on.json()["consent"]["granted_at"]
    assert on.json()["summary"]["granted_count"] == 3
    stored = client.get("/api/v1/user-center/privacy/consents", headers=headers).json()
    assert {i["type"]: i["granted"] for i in stored["items"]}["marketing_messages"] is True
    off = client.put("/api/v1/user-center/privacy/consents/marketing_messages", headers=headers, json={"granted": False})
    assert off.status_code == 200 and off.json()["consent"]["granted"] is False and off.json()["consent"]["revoked_at"]
    # 必选授权开启幂等
    keep = client.put("/api/v1/user-center/privacy/consents/terms_of_service", headers=headers, json={"granted": True})
    assert keep.status_code == 200 and keep.json()["consent"]["granted"] is True
    assert client.put("/api/v1/user-center/privacy/consents/not_exists", headers=headers, json={"granted": True}).status_code == 404


def test_data_deletion_removes_only_selected_owned_data(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "deleteuser")
    uid = data["user"]["id"]
    other, other_data = make_user(client, "keepuser")
    # 准备多类数据
    client.post("/api/v1/user-center/favorites", headers=headers, json={"item_type": "tip", "item_id": "tip-a", "title": "A"})
    client.post("/api/v1/user-center/favorites", headers=headers, json={"item_type": "tip", "item_id": "tip-b", "title": "B"})
    client.post("/api/v1/user-center/favorites", headers=other, json={"item_type": "tip", "item_id": "tip-a", "title": "A"})
    client.post("/api/v1/user-center/checkins", headers=headers, json={"note": "打卡"})
    client.post("/api/v1/user-center/plans", headers=headers, json={"title": "删除测试计划", "goal": "oil_control"})
    client.post("/api/v1/user-center/feedback", headers=headers, json={"category": "other", "content": "这是一条会被数据删除的反馈内容"})
    # 给该用户写入报告数据（通过数据库，模拟阶段四报告落库）
    with ctx.db.session() as s:
        from app.user_center.models import UCReport

        s.add(
            UCReport(
                user_id=uid,
                title="测试报告",
                source="analysis",
                report_date=TODAY,
                overall_score=70,
                metrics={"moisture": 70},
                summary="测试",
                recommendations=[],
            )
        )
    summary = client.get("/api/v1/user-center/privacy/data-summary", headers=headers).json()
    counts = {item["key"]: item["count"] for item in summary["items"]}
    assert counts == {"reports": 1, "favorites": 2, "checkins": 1, "notifications": 3, "feedback": 1}
    assert summary["plans_count"] == 1 and summary["all_count"] == 8

    bad = client.post("/api/v1/user-center/privacy/data-deletion", headers=headers, json={"scopes": ["unknown"]})
    assert bad.status_code == 422
    bad_scope = client.post("/api/v1/user-center/privacy/data-deletion", headers=headers, json={"scopes": []})
    assert bad_scope.status_code == 422

    deleted = client.post(
        "/api/v1/user-center/privacy/data-deletion", headers=headers, json={"scopes": ["reports", "favorites", "checkins"]}
    )
    assert deleted.status_code == 200, deleted.text
    body = deleted.json()
    assert body["scopes"] == ["reports", "favorites", "checkins"]
    assert body["deleted_counts"]["reports"] == 1 and body["deleted_counts"]["favorites"] == 2
    assert body["deleted_counts"]["checkins"] == 1 and body["deleted_counts"]["plans"] == 1
    overview = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert overview["stats"]["reports"] == 0 and overview["stats"]["favorites"] == 0
    assert overview["stats"]["checkin_days"] == 0 and overview["plan"] is None
    assert overview["stats"]["points_balance"] == 105  # 积分流水保留
    assert overview["stats"]["coupons_usable"] == 1  # 优惠券保留
    assert client.get("/api/v1/user-center/feedback", headers=headers).json()["total"] == 1  # 未选反馈保留
    assert client.get("/api/v1/user-center/notifications", headers=headers).json()["total"] == 3  # 未选通知保留
    # 其他用户数据不受影响
    assert client.get("/api/v1/user-center/favorites", headers=other).json()["total"] == 1

    # 删除剩余全部类别（all）
    remaining = client.get("/api/v1/user-center/privacy/data-summary", headers=headers).json()
    assert {i["key"]: i["count"] for i in remaining["items"]} == {
        "reports": 0,
        "favorites": 0,
        "checkins": 0,
        "notifications": 3,
        "feedback": 1,
    }
    all_deleted = client.post("/api/v1/user-center/privacy/data-deletion", headers=headers, json={"scopes": ["all"]})
    assert all_deleted.status_code == 200
    assert all_deleted.json()["deleted_counts"] == {"reports": 0, "favorites": 0, "notifications": 3, "feedback": 1, "checkins": 0, "plans": 0}
    assert client.get("/api/v1/user-center/notifications", headers=headers).json()["total"] == 0
    assert client.get("/api/v1/user-center/feedback", headers=headers).json()["total"] == 0
    assert client.get("/api/v1/user-center/overview", headers=headers).status_code == 200
    # 数据删除后仍可登录与继续使用
    assert client.post("/api/v1/auth/login", json={"username": "deleteuser", "password": PWD}).status_code == 200


def test_account_deletion_requires_password_confirmation_and_erases_everything(ctx: Ctx):
    client = ctx.client
    demo = auth_header(client, "demo")
    headers, data = make_user(client, "goodbye", nickname="再见", invite_code="HAIRBEE8")
    uid = data["user"]["id"]
    client.post("/api/v1/user-center/favorites", headers=headers, json={"item_type": "tip", "item_id": "tip-x", "title": "X"})
    client.post("/api/v1/user-center/checkins", headers=headers, json={"note": "最后一天"})
    client.post("/api/v1/user-center/plans", headers=headers, json={"title": "告别计划", "goal": "hairline"})
    client.post("/api/v1/user-center/feedback", headers=headers, json={"category": "account", "content": "这是一条注销前提交的反馈内容"})
    invite_before = client.get("/api/v1/user-center/invites", headers=demo).json()
    assert invite_before["invite_count"] == 2

    wrong_pwd = client.post("/api/v1/user-center/account/delete", headers=headers, json={"password": "Wrong-" + secrets.token_hex(3), "confirmation": "确认注销"})
    assert wrong_pwd.status_code == 400 and wrong_pwd.json()["error"]["code"] == "INVALID_PASSWORD"
    wrong_text = client.post("/api/v1/user-center/account/delete", headers=headers, json={"password": PWD, "confirmation": "注销"})
    assert wrong_text.status_code == 400 and wrong_text.json()["error"]["code"] == "CONFIRMATION_MISMATCH"
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    deleted = client.post("/api/v1/user-center/account/delete", headers=headers, json={"password": PWD, "confirmation": "确认注销"})
    assert deleted.status_code == 200, deleted.text
    result = deleted.json()
    assert result["request_id"] and result["deleted_counts"]["user"] == 1
    assert result["deleted_counts"]["favorites"] == 1 and result["deleted_counts"]["reports"] == 0
    assert result["deleted_counts"]["care_plans"] == 1 and result["deleted_counts"]["checkins"] == 1
    # 令牌立即失效，账号无法再登录
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "goodbye", "password": PWD}).status_code == 401
    with ctx.db.session() as s:
        assert s.get(UCUser, uid) is None
        assert s.scalar(select(func.count()).select_from(UCCheckin).where(UCCheckin.user_id == uid)) == 0
        assert s.scalar(select(func.count()).select_from(UCReport).where(UCReport.user_id == uid)) == 0
        assert s.scalar(select(func.count()).select_from(UCInviteCode).where(UCInviteCode.user_id == uid)) == 0
        assert s.scalar(select(func.count()).select_from(UCCarePlan).where(UCCarePlan.user_id == uid)) == 0
        audits = s.scalars(select(UCAccountDeletionAudit)).all()
        assert len(audits) == 1 and "user_id" not in audits[0].deleted_counts
        # 被邀请人的匿名占位记录仍保留在邀请人名下
        record = s.scalar(select(UCInviteRecord).where(UCInviteRecord.inviter_id != uid, UCInviteRecord.invitee_label == "已注销用户"))
        assert record is not None and record.invitee_user_id is None
    # 邀请人的记录仍在，但被邀请人匿名化
    invite_after = client.get("/api/v1/user-center/invites", headers=demo).json()
    assert invite_after["invite_count"] == 2
    anonymized = next(r for r in invite_after["records"] if r["invitee_label"] == "已注销用户")
    assert anonymized["reward_status"] == "unconfigured"
    # 邀请人和另一个演示账号的数据不受影响
    assert client.get("/api/v1/auth/me", headers=demo).status_code == 200
    assert client.post("/api/v1/auth/login", json={"username": "xiaoman", "password": PWD}).status_code == 200
    assert client.get("/api/v1/user-center/overview", headers=demo).json()["stats"]["reports"] == 4


# ============================== 数据实时性与幂等初始化 ==============================
def test_overview_numbers_react_to_each_business_change(ctx: Ctx):
    client = ctx.client
    headers, data = make_user(client, "realtime")
    base = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert base["stats"] == {
        "favorites": 0,
        "reports": 0,
        "points_balance": 100,
        "coupons_usable": 1,
        "unread_notifications": 1,
        "invited_count": 0,
        "checkin_days": 0,
    }
    assert base["checkin"]["checked_in_today"] is False and base["membership"]["active"] is False

    # 1) 收藏
    client.post("/api/v1/user-center/favorites", headers=headers, json={"item_type": "article", "item_id": "art-1", "title": "文章"})
    # 2) 领券
    templates = client.get("/api/v1/user-center/coupons", headers=headers).json()["available_templates"]
    full99 = next(t for t in templates if t["code"] == "FULL99")
    client.post(f"/api/v1/user-center/coupons/{full99['id']}/claim", headers=headers)
    # 3) 打卡（+5 蜜豆，首日未触发连续奖励通知）
    client.post("/api/v1/user-center/checkins", headers=headers, json={"note": "今天开始"})
    # 4) 读一条通知（注册欢迎 + 领券通知共 2 条未读，读后剩 1 条）
    first_notif = client.get("/api/v1/user-center/notifications?filter=unread", headers=headers).json()["items"][0]
    client.post(f"/api/v1/user-center/notifications/{first_notif['id']}/read", headers=headers)
    after = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert after["stats"] == {
        "favorites": 1,
        "reports": 0,
        "points_balance": 105,
        "coupons_usable": 2,
        "unread_notifications": 1,
        "invited_count": 0,
        "checkin_days": 1,
    }
    assert after["checkin"]["checked_in_today"] is True and after["checkin"]["current_streak"] == 1
    # 被邀请人注册后邀请数 +1，邀请人收到一条新的邀请通知
    register(client, "realtimefriend", invite_code=client.get("/api/v1/user-center/invites", headers=headers).json()["invite_code"])
    updated = client.get("/api/v1/user-center/overview", headers=headers).json()
    assert updated["stats"]["invited_count"] == 1 and updated["stats"]["unread_notifications"] == 2


def test_seed_with_only_primary_password(tmp_path, monkeypatch):
    monkeypatch.setenv(seed_service.DEMO_PASSWORD_ENV, PWD)
    monkeypatch.delenv(seed_service.SECOND_PASSWORD_ENV, raising=False)
    db = UCDatabase(f"sqlite:///{(tmp_path / 'primary_seed_test.db').as_posix()}")
    db.init_schema()
    try:
        with db.session() as session:
            result = seed_service.seed_all(session, with_demo=True, today=TODAY)
            assert result["seeded"] is True
            assert result["demo_user_id"]
            assert result["second_user_id"] is None
            assert session.scalar(select(func.count()).select_from(UCUser)) == 1
            repeated = seed_service.seed_all(session, with_demo=True, today=TODAY)
            assert repeated["seeded"] is False
    finally:
        db.dispose()


def test_seed_is_idempotent_and_demo_data_consistent(ctx: Ctx):
    with ctx.db.session() as s:
        before = {
            "users": s.scalar(select(func.count()).select_from(UCUser)),
            "reports": s.scalar(select(func.count()).select_from(UCReport)),
            "checkins": s.scalar(select(func.count()).select_from(UCCheckin)),
            "claims": s.scalar(select(func.count()).select_from(UCStreakRewardClaim)),
        }
        seed_service.seed_all(s, with_demo=True, today=TODAY)
        seed_service.seed_all(s, with_demo=True, today=TODAY)
        after = {
            "users": s.scalar(select(func.count()).select_from(UCUser)),
            "reports": s.scalar(select(func.count()).select_from(UCReport)),
            "checkins": s.scalar(select(func.count()).select_from(UCCheckin)),
            "claims": s.scalar(select(func.count()).select_from(UCStreakRewardClaim)),
        }
    assert before == after and before == {"users": 2, "reports": 4, "checkins": 5, "claims": 0}
    demo = auth_header(ctx.client, "demo")
    points = ctx.client.get("/api/v1/user-center/points", headers=demo).json()
    assert points["balance"] == 125 and points["total_earned"] == 125 and points["total_spent"] == 0
    assert len(points["entries"]) == 6
    assert sum(e["amount"] for e in points["entries"]) == 125
    assert [e["balance_after"] for e in points["entries"]][::-1] == [100, 105, 110, 115, 120, 125]


def test_postgres_migration_sql_is_idempotent_non_destructive_and_uc_only():
    from pathlib import Path

    from app.models import Base

    sql_path = Path(__file__).resolve().parents[1] / "migrations" / "uc" / "0005_user_center.sql"
    assert sql_path.is_file(), "缺少个人中心 PostgreSQL 增量迁移 SQL"
    raw = sql_path.read_text(encoding="utf-8")
    sql = "\n".join(line for line in raw.splitlines() if not line.strip().startswith("--")).upper()
    for forbidden in ("DROP ", "TRUNCATE", "ALTER TABLE", "DELETE FROM", "INSERT INTO"):
        assert forbidden not in sql, f"迁移文件包含非增量语句：{forbidden}"

    uc_tables = sorted(name for name in Base.metadata.tables if name.startswith("uc_"))
    assert sql.count("CREATE TABLE IF NOT EXISTS UC_") == len(uc_tables)
    for table_name in uc_tables:
        assert f"CREATE TABLE IF NOT EXISTS {table_name.upper()}" in sql
    # 所有外键只指向 uc_ 本模块表，不依赖/修改其他任务的数据表
    for line in sql.splitlines():
        if "REFERENCES " in line:
            target = line.split("REFERENCES ", 1)[1].strip().split("(", 1)[0].strip()
            assert target.startswith("UC_"), f"跨模块外键依赖：{target}"


def test_user_center_inherits_production_environment(monkeypatch):
    from app.user_center.config import _build_config

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("UC_ENV", raising=False)
    monkeypatch.delenv("UC_JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="UC_JWT_SECRET"):
        _build_config()
    monkeypatch.setenv("UC_JWT_SECRET", secrets.token_urlsafe(48))
    cfg = _build_config()
    assert cfg.is_production and not cfg.expose_dev_code and not cfg.seed_demo
    monkeypatch.setenv("UC_ENV", "development")
    with pytest.raises(RuntimeError, match="UC_ENV"):
        _build_config()


def test_production_config_rejects_default_or_short_jwt_secret(monkeypatch):
    from app.user_center.config import DEFAULT_DEV_JWT_SECRET, _build_config

    monkeypatch.setenv("UC_ENV", "production")
    monkeypatch.setenv("UC_JWT_SECRET", DEFAULT_DEV_JWT_SECRET)
    with pytest.raises(RuntimeError):
        _build_config()
    monkeypatch.setenv("UC_JWT_SECRET", "short")
    with pytest.raises(RuntimeError):
        _build_config()
    monkeypatch.setenv("UC_JWT_SECRET", "p" * 40)
    cfg = _build_config()
    assert cfg.is_production and not cfg.expose_dev_code and cfg.seed_demo is False
