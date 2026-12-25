"""Round 2 / Agent A：顾问端点规则降级版验收测试（``app/integration/advisor_router.py``）。

覆盖
----
1. ``register(app)`` 幂等挂载，路径为 ``/api/v1/advisor/messages``；
2. 匿名 ``GET`` 返回契约结构（messages + suggestions + meta），且明确标注规则引擎；
3. ``POST`` 空文本 400（统一双信封）、正常文本返回 reply 结构；
4. 规则分支：出油 / 头屑 / 敏感 / 染烫 / 频率 / 成分 / 打卡 各自命中对应建议；
5. 商品 ID 只能来自真实商品库（本套件已发布演示数据集），推荐类问题命中 DEMO-P-*；
6. 限流：超过 10 次/分钟返回 429；
7. 登录用户：带 Bearer 时 ``meta.auth == "user"``，并读取个人中心最新报告做个性化开场。
"""

from __future__ import annotations

import uuid

import pytest

from conftest import auth_header


@pytest.fixture(scope="session")
def advisor_app(app):
    """确认顾问路由已通过 ``register(app)`` 挂载，且重复调用是幂等的。

    注：``conftest.app`` 已在创建 TestClient 前调用过一次 ``register``（模拟主控合并）；
    这里再调一次，用于回归「重复挂载不得产生重复路由」。
    """
    from app.integration.advisor_router import register

    register(app)  # 幂等：重复挂载不得产生重复路由
    # FastAPI 0.168+ 的 include_router 是惰性包装，用 OpenAPI 路径确认只注册了一次
    schema = app.openapi()
    assert "/api/v1/advisor/messages" in schema["paths"], sorted(schema["paths"])
    operations = schema["paths"]["/api/v1/advisor/messages"]
    assert set(operations) == {"get", "post"}, operations
    return app


@pytest.fixture(scope="session")
def advisor_client(client, advisor_app):
    """复用全局唯一 TestClient：一个 app 只能有一个已启动的 client（anyio portal 限制）。"""
    return client


def _post(client, text: str, headers: dict[str, str] | None = None):
    return client.post("/api/v1/advisor/messages", json={"text": text}, headers=headers or {})


def test_advisor_get_returns_frozen_contract(advisor_client):
    resp = advisor_client.get("/api/v1/advisor/messages")
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert set(body) >= {"messages", "suggestions", "meta"}
    assert isinstance(body["suggestions"], list) and body["suggestions"]
    assert len(body["messages"]) == 1
    intro = body["messages"][0]
    assert intro["role"] == "assistant"
    assert intro["text"]
    assert intro["disclaimer"] is True
    # 契约外的诚实性标注：明确不是模型输出
    assert intro["engine"] == "rule_engine"
    assert body["meta"]["engine"] == "rule_engine"
    assert body["meta"]["implementation"].startswith("agent-a-rule-fallback")
    assert body["meta"]["auth"] == "anonymous"
    assert body["meta"]["rate_limit"] == "10/min/IP"
    assert isinstance(body["meta"]["model_ready"], bool)
    assert body["meta"]["model_note"]


def test_advisor_post_empty_text_returns_400(advisor_client):
    resp = advisor_client.post("/api/v1/advisor/messages", json={"text": "   "})
    assert resp.status_code == 400, resp.text
    body = resp.json()
    assert body["code"] == 40000
    assert body["error"]["code"] == "EMPTY_MESSAGE"
    assert body["data"] is None
    assert body["request_id"]


@pytest.mark.parametrize(
    ("text", "expect_any"),
    [
        ("头皮出油快怎么办？", ("控油", "出油")),
        ("头屑反复还有点头皮发痒", ("头屑", "去屑")),
        ("头皮敏感泛红紧绷", ("敏感", "减负")),
        ("染烫后发尾干枯分叉", ("染烫", "发尾")),
        ("洗头频率要调整吗？", ("频率", "隔天")),
        ("水杨酸成分安全吗？", ("成分", "成分速查")),
        ("带我去打卡", ("打卡", "蜜豆")),
    ],
)
def test_advisor_rule_branches(advisor_client, text, expect_any):
    resp = _post(advisor_client, text)
    assert resp.status_code == 200, resp.text
    reply = resp.json()["reply"]
    assert reply["role"] == "assistant"
    assert reply["disclaimer"] is True
    assert any(keyword in reply["text"] for keyword in expect_any), reply["text"]
    assert isinstance(reply["productIds"], list)
    assert isinstance(reply["suggestions"], list)


def test_advisor_recommendation_query_uses_real_catalog(advisor_client, register_user):
    """填写发质资料后问推荐，返回的商品 ID 必须来自真实商品库（DEMO-P-*）。"""
    _, token = register_user("顾问回归用户")
    headers = auth_header(token)
    patched = advisor_client.patch(
        "/api/v1/user-center/profile", json={"hair_type": "fine", "scalp_type": "oily"}, headers=headers
    )
    assert patched.status_code == 200, patched.text

    resp = _post(advisor_client, "为什么给我推荐这款？", headers=headers)
    assert resp.status_code == 200, resp.text
    reply = resp.json()["reply"]
    assert reply["productIds"], reply["text"]
    for product_uid in reply["productIds"]:
        assert product_uid.startswith("DEMO-P-"), product_uid
    assert "匹配" in reply["text"] or "%" in reply["text"]
    assert reply["disclaimer"] is True


def test_advisor_rate_limit_returns_429(advisor_client):
    codes = []
    for index in range(12):
        # 每次换一个 X-Forwarded-For 无效：限流按真实 peer IP（TRUSTED_PROXY_HOPS=0）
        resp = _post(advisor_client, f"洗头频率要调整吗？第 {index} 次")
        codes.append(resp.status_code)
        if resp.status_code == 429:
            body = resp.json()
            assert body["code"] == 42900
            assert body["error"]["code"] == "RATE_LIMITED"
            break
    assert 429 in codes, codes
    assert codes.count(200) <= 10, codes


def test_advisor_logged_in_reads_latest_report(advisor_client, register_user, advisor_app):
    from datetime import date

    from app.user_center.models import UCReport
    from app.user_center.timeutil import utcnow

    _, token = register_user("顾问报告用户")
    headers = auth_header(token)
    me = advisor_client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200, me.text
    user_id = me.json()["user"]["id"]

    with advisor_app.state.db.session() as session:
        session.add(
            UCReport(
                id=str(uuid.uuid4()),
                user_id=user_id,
                title="顾问用回归报告",
                source="ai_analysis",
                source_ref="analysis-advisor-a",
                report_date=date.today(),
                overall_score=81,
                metrics={"moisture": 80, "elasticity": 82, "density": 79, "scalp_health": 83, "shine": 80, "frizz_control": 78},
                summary="顾问测试报告",
                recommendations=[],
                created_at=utcnow(),
            )
        )

    # 清掉该用户可能存在的历史（先前用例按 IP 维度写过），用不同 IP 维度无法区分，
    # 因此直接读取 GET：新用户的 user 维度历史为空，应生成个性化开场。
    resp = advisor_client.get("/api/v1/advisor/messages", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["meta"]["auth"] == "user"
    assert "顾问用回归报告" in body["messages"][0]["text"]
    assert "81" in body["messages"][0]["text"]
