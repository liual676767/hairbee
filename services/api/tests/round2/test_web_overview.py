"""Round 2 / Agent A：``GET /api/v1/home/overview`` 与 ``GET /api/v1/questionnaire`` 验收测试。

覆盖
----
1. 匿名 overview：HTTP 200 + ``demo_mode: true`` 中性结构，不伪造报告/推荐/统计；
2. 登录后 overview：字段精确对齐 Web ``HomeOverview``，统计数字与 ``/user-center/overview`` 同源一致；
3. 打卡与报告写入后 overview 实时反映（打卡状态、最新报告摘要）；
4. 填写发质资料后 ``recommendations`` 来自真实已发布商品库（非编造）；
5. 无效令牌返回 401 且同时具备两套错误信封字段；
6. questionnaire 返回 8 题且结构对齐 ``DiagnosisQuestion``。
"""

from __future__ import annotations

import uuid

from conftest import auth_header

HOME_FIELDS = {
    "user",
    "latestReport",
    "checkin",
    "beans",
    "couponCount",
    "favoriteCount",
    "reportCount",
    "recommendations",
    "demo_mode",
}
CHECKIN_FIELDS = {
    "today",
    "todayChecked",
    "streak",
    "displayDay",
    "cycleDay",
    "cycleLength",
    "progressPercent",
    "nextReward",
    "totalCheckins",
    "completedCycles",
    "milestones",
    "week",
}
QUESTION_IDS = [
    "scalpOil",
    "comfort",
    "dandruff",
    "treatment",
    "washFrequency",
    "climate",
    "stress",
    "budget",
]
PROFILE_IDS = {"oil_control", "sensitive_care", "anti_dandruff", "repair_damaged", "volume_balance"}


def _error_body(resp) -> dict:
    body = resp.json()
    assert {"code", "message", "data", "request_id", "error"} <= set(body), body
    assert body["data"] is None
    assert body["error"]["code"] and body["error"]["message"]
    return body


# ------------------------------------------------------------------ 匿名
def test_anonymous_overview_returns_neutral_demo_structure(client):
    resp = client.get("/api/v1/home/overview")
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert HOME_FIELDS <= set(body), sorted(set(body))
    assert body["demo_mode"] is True
    assert body["latestReport"] is None
    assert body["recommendations"] == []
    assert body["beans"] == 0 and body["couponCount"] == 0 and body["favoriteCount"] == 0
    assert body["reportCount"] == 0
    assert body["user"] == {"handle": "访客", "uid": "", "phone": "", "member": "未登录", "joinedAt": ""}

    checkin = body["checkin"]
    assert CHECKIN_FIELDS <= set(checkin), sorted(set(checkin))
    assert checkin["cycleLength"] == 21
    assert checkin["todayChecked"] is False
    assert checkin["streak"] == 0
    assert checkin["totalCheckins"] == 0
    assert [m["day"] for m in checkin["milestones"]] == [7, 14, 21]
    assert len(checkin["week"]) == 7
    assert checkin["week"][-1]["isToday"] is True
    assert resp.headers.get("X-Request-ID")


# ------------------------------------------------------------------ 登录
def test_logged_in_overview_matches_user_center_stats(client, register_user):
    _, token = register_user("首页回归用户")
    headers = auth_header(token)

    overview_resp = client.get("/api/v1/user-center/overview", headers=headers)
    assert overview_resp.status_code == 200, overview_resp.text
    uc = overview_resp.json()

    resp = client.get("/api/v1/home/overview", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["demo_mode"] is False
    assert HOME_FIELDS <= set(body)
    # 与个人中心同一统计源
    assert body["beans"] == uc["stats"]["points_balance"]
    assert body["couponCount"] == uc["stats"]["coupons_usable"]
    assert body["favoriteCount"] == uc["stats"]["favorites"]
    assert body["reportCount"] == uc["stats"]["reports"]
    assert body["checkin"]["streak"] == uc["checkin"]["current_streak"]
    assert body["checkin"]["todayChecked"] == uc["checkin"]["checked_in_today"]
    assert body["checkin"]["totalCheckins"] == uc["stats"]["checkin_days"]
    assert body["server_date"] == uc["server_date"]

    user = body["user"]
    assert set(user) == {"handle", "uid", "phone", "member", "joinedAt"}
    assert user["handle"] == "首页回归用户"
    assert user["uid"]
    assert user["member"]
    assert user["joinedAt"]

    # 新账号尚无报告与画像：明确返回空，不伪造
    assert body["latestReport"] is None
    assert body["recommendations"] == []
    assert body["recommendations_note"]


def test_overview_reflects_checkin_report_and_recommendations(client, register_user, app):
    _, token = register_user("首页数据用户")
    headers = auth_header(token)

    # 1) 真实打卡（写 uc_checkins）
    checked = client.post("/api/v1/user-center/checkins", json={"note": "回归打卡"}, headers=headers)
    assert checked.status_code == 201, checked.text

    # 2) 写入一条个人中心报告投影（模拟分析报告已同步；不经过 AI 模块，避免伪造模型结果）
    from datetime import date

    from app.user_center.models import UCReport
    from app.user_center.timeutil import local_today, utcnow

    uc_db = app.state.db
    auth_me = client.get("/api/v1/auth/me", headers=headers)
    assert auth_me.status_code == 200, auth_me.text
    user_id = auth_me.json()["user"]["id"]
    report_id = str(uuid.uuid4())
    with uc_db.session() as session:
        session.add(
            UCReport(
                id=report_id,
                user_id=user_id,
                title="回归测试报告",
                source="ai_analysis",
                source_ref="analysis-round2-a",
                report_date=date.today(),
                overall_score=78,
                metrics={
                    "moisture": 80,
                    "elasticity": 76,
                    "density": 72,
                    "scalp_health": 74,
                    "shine": 79,
                    "frizz_control": 70,
                },
                summary="回归测试用的报告投影摘要",
                recommendations=[{"title": "温和清洁", "content": "隔天洗一次"}],
                created_at=utcnow(),
            )
        )

    # 3) 填写发质资料，让推荐有条件走真实商品库
    profile = client.patch(
        "/api/v1/user-center/profile",
        json={"hair_type": "fine", "scalp_type": "oily"},
        headers=headers,
    )
    assert profile.status_code == 200, profile.text

    resp = client.get("/api/v1/home/overview", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["checkin"]["todayChecked"] is True
    assert body["checkin"]["today"] == local_today().isoformat()
    assert body["checkin"]["streak"] >= 1
    assert body["checkin"]["totalCheckins"] >= 1
    assert body["beans"] >= 105  # 100 见面礼 + 5 打卡
    assert body["reportCount"] == 1

    latest = body["latestReport"]
    assert latest is not None
    assert latest["id"] == report_id
    assert latest["title"] == "回归测试报告"
    assert latest["score"] == 78
    assert latest["analysisId"] == "analysis-round2-a"
    assert latest["metrics"]["moisture"] == 80
    # 投影摘要没有发质档案：必须显式为 null 并给出说明，不能编造
    assert latest["profile"] is None
    assert latest["isProjection"] is True
    assert latest["profileNote"]

    # 推荐来自真实已发布商品库（fixture 已导入并发布演示数据集）
    recs = body["recommendations"]
    assert isinstance(recs, list) and recs, body["recommendations_note"]
    for item in recs:
        assert {"product", "fitScore", "reasons", "matchedIngredients"} <= set(item)
        product = item["product"]
        assert product["id"].startswith("DEMO-P-")
        assert product["name"] and product["brand"]
        assert product["price"] > 0
        assert product["capacity"].endswith("ml")
        assert 0 <= item["fitScore"] <= 100
        assert isinstance(item["reasons"], list) and item["reasons"]
    # 同一商品的视觉键是稳定派生值，不是随机数
    assert recs[0]["product"]["visual"]["palette"] in {"blush", "sage", "amber", "oat", "honey", "ivory"}
    assert recs[0]["product"]["visual"]["shape"] in {"pump", "apothecary", "amber", "tube", "squat"}


def test_overview_rejects_invalid_token_with_dual_envelope(client):
    resp = client.get("/api/v1/home/overview", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401, resp.text
    body = _error_body(resp)
    assert body["code"] == 40100 or body["code"] == 40102
    assert body["error"]["code"] in {"TOKEN_INVALID", "AUTH_REQUIRED", "TOKEN_EXPIRED"}


# ------------------------------------------------------------------ 问卷
def test_questionnaire_returns_eight_questions_matching_web_contract(client):
    resp = client.get("/api/v1/questionnaire")
    assert resp.status_code == 200, resp.text
    body = resp.json()

    questions = body["questions"]
    assert body["total"] == 8 == len(questions)
    assert [q["id"] for q in questions] == QUESTION_IDS
    assert body["profileOrder"] == [
        "oil_control",
        "sensitive_care",
        "anti_dandruff",
        "repair_damaged",
        "volume_balance",
    ]
    assert body["version"] and body["source"]

    for q in questions:
        assert set(q) >= {"id", "label", "eyebrow", "title", "description", "options"}
        assert q["label"] == q["title"]
        assert q["eyebrow"] and q["title"] and q["description"]
        assert len(q["options"]) == 4
        values = [opt["value"] for opt in q["options"]]
        assert len(values) == len(set(values)), f"选项值重复：{q['id']}"
        for opt in q["options"]:
            assert opt["value"] and opt["label"]
            assert isinstance(opt["effects"], dict)
            assert set(opt["effects"]) <= PROFILE_IDS, opt["effects"]
            assert all(1 <= int(weight) <= 3 for weight in opt["effects"].values())

    # 预算题不影响发质判断（前端契约要求 effects 全空）
    budget = next(q for q in questions if q["id"] == "budget")
    assert all(opt["effects"] == {} for opt in budget["options"])

    # 题目内容不得包含商品/价格/销量等编造字段
    dumped = str(body)
    for banned in ("¥", "价格：", "销量", "已售"):
        assert banned not in dumped
