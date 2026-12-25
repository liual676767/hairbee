"""AI 顾问对话端点测试（round2 · Agent B）。

覆盖范围（冻结契约 §2.2-1）
---------------------------
1. GET 默认建议（匿名、空历史）；
2. POST 空文本 → 400，且错误信封为双形态（code/message/error.code）；
3. POST 限流 10/min/IP → 第 11 次 429（真实 Redis 固定窗口，独立桶 rl:advisor:）；
4. 真实 LLM 路径：真实 AIGateway + httpx.MockTransport 本地 OpenAI 兼容桩（不连外网），
   校验商品/成分/链接白名单过滤、ai_calls 落库、系统提示词域约束；
5. 模型输出不合法 → 网关修复重试一次 → 仍失败则规则降级（disclaimer:true）；
6. 模型服务 5xx → 规则降级；
7. 未配置密钥 → 直接规则降级，不产生任何伪造的 ai_calls；
8. 会话历史轮次与 20 条上限、匿名会话 TTL；
9. 合法 Bearer → 会话绑定 user_id（TTL 24h），跨 session 头共享历史；
10. 非法 Bearer → 按匿名继续（不 401）；
11. 规则意图分类（从 apps/web/src/domain/advisor.ts 移植）的关键类别。

隔离说明：本文件不依赖 tests/ai 的 conftest（避免同名 conftest 冲突），
数据库使用 Agent B 独占的 hairbee_b_test，Redis 使用 127.0.0.1:56379/4，
每个用例前只清理本套件自己的 key 前缀与 ai_calls 表。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
import redis as sync_redis

SERVICE_DIR = Path(__file__).resolve().parents[2]
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://hairbee:hairbee_dev@127.0.0.1:55432/hairbee_b_test"
)
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:56379/4")
REDIS_PREFIX = "hairbee-b-r2"

# 必须在导入 app.* 之前固定数据库/Redis 指向，避免统一入口默认落到共享库
os.environ.setdefault("HAIRBEE_DATABASE_URL", TEST_DATABASE_URL)
os.environ.setdefault("REDIS_URL", TEST_REDIS_URL)
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LOG_JSON", "false")
os.environ.setdefault("LOG_LEVEL", "WARNING")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.ai.advisor_rules import ADVISOR_SUGGESTIONS, RULE_NOTICE, classify_intent  # noqa: E402
from app.config import Settings  # noqa: E402
from app.integration import advisor_router  # noqa: E402
from app.integration.advisor_router import register  # noqa: E402
from app.main import create_app  # noqa: E402

EXPECTED_SUGGESTIONS = [
    "为什么给我推荐这款？",
    "头皮出油快怎么办？",
    "洗头频率要调整吗？",
    "帮我安排这周的洗护",
]

AVAILABLE_PRODUCTS = [
    {"id": "prod-001", "name": "净澈控油蓬松洗发水", "brand": "岚序", "category": "shampoo", "price": 89, "tags": ["控油"]},
    {"id": "prod-002", "name": "舒缓屏障头皮洗发水", "brand": "沐屿", "category": "shampoo", "price": 108, "tags": ["舒缓"]},
]

STUB_REPLY = {
    "text": (
        "头皮出油快时，先把洗头频率稳定在每 1–2 天一次，水温接近体温；"
        "洗发水只重点清洁头皮，护发素避开发根。洗后及时吹干发根，枕套 3–4 天换一次，"
        "先连续用两周观察出油速度的变化，再决定是否调整产品。"
    ),
    "productIds": ["prod-001", "prod-999"],
    "ingredientIds": ["panthenol", "made-up-ingredient"],
    "suggestions": ["需要每天洗头吗？", "为什么发根还是塌？"],
    "link": {"label": "打开 21 天养护打卡", "to": "/checkin"},
}


class AdvisorStubProvider:
    """OpenAI 兼容本地桩：只服务本套件，绝不发真实网络请求。"""

    def __init__(self) -> None:
        self.mode = "ok"  # ok | invalid | http500
        self.requests: list[dict[str, Any]] = []

    async def handler(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        self.requests.append(
            {
                "path": request.url.path,
                "auth": request.headers.get("authorization"),
                "payload": payload,
            }
        )
        model = payload.get("model", "")
        if self.mode == "http500":
            return httpx.Response(500, json={"error": {"message": "stub upstream failure"}})
        if self.mode == "invalid":
            return self._completion(model, "这不是合法 JSON，只是桩返回的纯文本。", 60, 12)
        return self._completion(model, json.dumps(STUB_REPLY, ensure_ascii=False), 180, 90)

    @staticmethod
    def _completion(model: str, content: str, prompt_tokens: int, completion_tokens: int) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-advisor-stub",
                "object": "chat.completion",
                "model": model,
                "choices": [
                    {"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            },
        )

    def reset(self) -> None:
        self.mode = "ok"
        self.requests.clear()


def make_settings(tmp_path: Path, *, configured: bool) -> Settings:
    data: dict[str, Any] = dict(
        _env_file=None,
        database_url=TEST_DATABASE_URL,
        redis_url=TEST_REDIS_URL,
        redis_key_prefix=REDIS_PREFIX,
        data_dir=tmp_path / "data",
        retry_backoff_base_seconds=0.005,
        retry_backoff_max_seconds=0.02,
        text_timeout_seconds=2.0,
        vision_timeout_seconds=1.0,
        embedding_timeout_seconds=1.0,
        text_max_retries=0,
        vision_max_retries=0,
        embedding_max_retries=0,
        validation_max_retries=1,
        text_api_key="",
        vision_api_key="",
        embedding_api_key="",
    )
    if configured:
        data.update(
            text_api_key="test-text-key",
            text_base_url="https://advisor-stub.local/v1",
            text_model="deepseek-flash",
        )
    return Settings(**data)


def _assert_safe_test_db() -> None:
    db_name = TEST_DATABASE_URL.rsplit("/", 1)[-1].split("?", 1)[0]
    assert db_name.endswith("_test"), f"拒绝在非测试库上运行：{db_name}"


def _build_client(tmp_path: Path, *, configured: bool, with_spa: bool = False) -> SimpleNamespace:
    _assert_safe_test_db()
    settings = make_settings(tmp_path, configured=configured)
    stub = AdvisorStubProvider()
    app = create_app(settings, http_transport=httpx.MockTransport(stub.handler))
    if with_spa:
        # 模拟统一入口 app/main.py 末尾注册的前端 SPA catch-all（先于 register 注册）
        app.get("/{full_path:path}", include_in_schema=False)(lambda full_path: {"spa": full_path})
    register(app)
    register(app)  # 幂等：重复挂载不应产生第二份路由
    return SimpleNamespace(app=app, settings=settings, stub=stub)


@pytest.fixture(scope="module")
def rule_ctx(tmp_path_factory):
    """未配置文本模型的应用（规则降级为唯一路径）。"""
    tmp_path = tmp_path_factory.mktemp("advisor-rule")
    ctx = _build_client(tmp_path, configured=False)
    with TestClient(ctx.app) as client:
        ctx.client = client
        yield ctx


@pytest.fixture(scope="module")
def spa_ctx(tmp_path_factory):
    """拟真统一入口的注册顺序：SPA catch-all 先注册，顾问路由后挂载。"""
    tmp_path = tmp_path_factory.mktemp("advisor-spa")
    ctx = _build_client(tmp_path, configured=False, with_spa=True)
    with TestClient(ctx.app) as client:
        ctx.client = client
        yield ctx


@pytest.fixture(scope="module")
def llm_ctx(tmp_path_factory):
    """配置了文本模型 + 本地桩网关的应用（真实 AIGateway 调用路径）。"""
    tmp_path = tmp_path_factory.mktemp("advisor-llm")
    ctx = _build_client(tmp_path, configured=True)
    with TestClient(ctx.app) as client:
        ctx.client = client
        # 确认确实走“已配置”分支，避免环境变量意外让用例失真
        assert client.app.state.runtime.gateway.is_available("text") is True
        yield ctx


@pytest.fixture(autouse=True)
def _clean_state():
    """每个用例前清理本套件 Redis key 与 ai_calls（不 TRUNCATE 其他表 / 其他套件的表）。"""
    _assert_safe_test_db()
    client = sync_redis.Redis.from_url(TEST_REDIS_URL, decode_responses=True, protocol=2)
    leftovers = list(client.scan_iter(match=f"{REDIS_PREFIX}:*"))
    if leftovers:
        client.delete(*leftovers)
    client.close()
    engine = create_engine(TEST_DATABASE_URL, future=True)
    with engine.begin() as conn:
        # 首次运行（AI 表尚未 create_all）时 ai_calls 可能不存在，跳过即可
        exists = conn.execute(text("SELECT to_regclass('public.ai_calls') IS NOT NULL")).scalar()
        if exists:
            conn.execute(text("DELETE FROM ai_calls"))
    engine.dispose()
    yield


@pytest.fixture(autouse=True)
def _disable_rate_limit(monkeypatch):
    """默认关闭限流，避免用例之间共用同一测试 IP 的计数窗口；限流用例单独开启。"""
    monkeypatch.setattr(advisor_router, "_rate_limit_enabled", lambda: False)


@pytest.fixture(autouse=True)
def _reset_stub(llm_ctx):
    llm_ctx.stub.reset()
    yield
    llm_ctx.stub.reset()


def _ai_calls() -> list[dict[str, Any]]:
    engine = create_engine(TEST_DATABASE_URL, future=True)
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT agent, step, modality, provider, model, status, error_code "
                "FROM ai_calls ORDER BY created_at"
            )
        ).mappings().all()
    engine.dispose()
    return [dict(r) for r in rows]


def _redis_ttl(relative_key: str) -> int:
    client = sync_redis.Redis.from_url(TEST_REDIS_URL, decode_responses=True, protocol=2)
    try:
        return int(client.ttl(f"{REDIS_PREFIX}:{relative_key}") or -2)
    finally:
        client.close()


# --------------------------------------------------------------------------- 1. GET 默认建议
def test_get_messages_returns_default_suggestions_for_anonymous(rule_ctx):
    with rule_ctx.client as client:
        response = client.get("/api/v1/advisor/messages")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["messages"] == []
    assert body["suggestions"] == EXPECTED_SUGGESTIONS, "默认建议必须与冻结契约 / 前端 mock 文案一致"


# --------------------------------------------------------------------------- 2. 空文本 400
@pytest.mark.parametrize("payload", [{"text": ""}, {"text": "   \n\t "}, {}, {"text": None}])
def test_post_empty_text_returns_400_with_dual_envelope(rule_ctx, payload):
    with rule_ctx.client as client:
        response = client.post("/api/v1/advisor/messages", json=payload)
    assert response.status_code == 400, response.text
    body = response.json()
    # 双形态信封：第一/四阶段数值码 + 第三/五阶段字符串码
    assert body["code"] == 42200
    assert body["message"]
    assert body["data"] is None
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["details"]["field"] == "text"
    assert "request_id" in body["error"]


def test_post_too_long_text_returns_400(rule_ctx):
    with rule_ctx.client as client:
        response = client.post("/api/v1/advisor/messages", json={"text": "油" * 1001})
    assert response.status_code == 400
    assert response.json()["error"]["details"]["reason"] == "too_long"


def test_post_tolerates_extra_body_fields(rule_ctx):
    """前端/小程序可能附带额外键；契约只约束 text，多余字段不应把对话打成 422。"""
    with rule_ctx.client as client:
        response = client.post(
            "/api/v1/advisor/messages",
            json={"text": "你好", "sessionId": "abc", "reportId": "r-1"},
        )
    assert response.status_code == 200, response.text
    assert response.json()["reply"]["disclaimer"] is True


# --------------------------------------------------------------------------- 3. 限流 429
def test_post_rate_limited_after_ten_requests_per_minute(rule_ctx, monkeypatch):
    monkeypatch.setattr(advisor_router, "_rate_limit_enabled", lambda: True)
    with rule_ctx.client as client:
        for index in range(10):
            ok = client.post("/api/v1/advisor/messages", json={"text": f"头皮出油快怎么办？第 {index} 次"})
            assert ok.status_code == 200, f"第 {index + 1} 次请求应放行：{ok.text}"
        limited = client.post("/api/v1/advisor/messages", json={"text": "头皮出油快怎么办？"})
    assert limited.status_code == 429, limited.text
    body = limited.json()
    assert body["code"] == 42900
    assert body["error"]["code"] == "RATE_LIMITED"
    assert body["error"]["details"]["limit_per_minute"] == 10
    retry_after = limited.headers.get("Retry-After")
    assert retry_after is not None and 1 <= int(retry_after) <= 60
    ttl = _redis_ttl("rl:advisor:testclient")
    assert 0 < ttl <= 60


# --------------------------------------------------------------------------- 4. 真实 LLM 路径
def test_real_llm_path_through_gateway_and_stub(llm_ctx):
    with llm_ctx.client as client:
        response = client.post(
            "/api/v1/advisor/messages",
            json={"text": "头皮出油快怎么办？", "available_products": AVAILABLE_PRODUCTS},
        )
        assert response.status_code == 200, response.text
        reply = response.json()["reply"]

    assert reply["role"] == "assistant"
    assert reply["text"] == STUB_REPLY["text"], "真实路径必须原样返回模型正文，不得被规则文本替换"
    assert "disclaimer" not in reply, "真实模型回复不得带规则降级标记"
    assert RULE_NOTICE not in reply["text"]
    # 输出侧白名单强约束：越界商品 / 成分被丢弃
    assert reply["productIds"] == ["prod-001"]
    assert reply["ingredientIds"] == ["panthenol"]
    assert reply["link"] == {"label": "打开 21 天养护打卡", "to": "/checkin"}

    # 确实以真实 HTTP 语义打到了本地桩（OpenAI 兼容 /v1/chat/completions）
    assert len(llm_ctx.stub.requests) == 1
    call = llm_ctx.stub.requests[0]
    assert call["path"] == "/v1/chat/completions"
    assert call["auth"] == "Bearer test-text-key"
    assert call["payload"]["model"] == "deepseek-flash"
    system_prompt = call["payload"]["messages"][0]
    assert system_prompt["role"] == "system"
    assert "只谈头发" in system_prompt["content"], "系统提示词必须限定发质洗护域"
    user_payload = json.loads(call["payload"]["messages"][-1]["content"].split("\n", 1)[1])
    assert [p["id"] for p in user_payload["available_products"]] == ["prod-001", "prod-002"]
    assert "panthenol" in user_payload["allowed_ingredient_ids"]
    assert "/checkin" in user_payload["allowed_links"]

    # 每次真实调用必须落 ai_calls（无 analysis_id 的顾问调用）
    calls = _ai_calls()
    assert calls, "真实模型调用必须写入 ai_calls"
    assert calls[-1]["agent"] == "AdvisorAgent"
    assert calls[-1]["step"] == "advisor_reply"
    assert calls[-1]["modality"] == "text"
    assert calls[-1]["status"] == "success"
    assert calls[-1]["model"] == "deepseek-flash"


# --------------------------------------------------------------------------- 5. 输出非法 → 重试 → 降级
def test_invalid_model_output_retries_once_then_degrades(llm_ctx):
    llm_ctx.stub.mode = "invalid"
    with llm_ctx.client as client:
        response = client.post("/api/v1/advisor/messages", json={"text": "我头屑很多，怎么办？"})
    assert response.status_code == 200, response.text
    reply = response.json()["reply"]
    assert reply["disclaimer"] is True
    assert RULE_NOTICE in reply["text"]
    # 网关 validation_max_retries=1 → 首次 + 一次修复重试
    assert len(llm_ctx.stub.requests) == 2
    repair_prompt = llm_ctx.stub.requests[1]["payload"]["messages"][-1]["content"]
    assert "未通过结构化校验" in repair_prompt
    calls = _ai_calls()
    assert [c["status"] for c in calls] == ["invalid_output", "invalid_output"]


# --------------------------------------------------------------------------- 6. 上游失败 → 降级
def test_upstream_failure_degrades_to_rule_reply(llm_ctx):
    llm_ctx.stub.mode = "http500"
    with llm_ctx.client as client:
        response = client.post("/api/v1/advisor/messages", json={"text": "染烫后头发很干怎么办？"})
    assert response.status_code == 200, response.text
    reply = response.json()["reply"]
    assert reply["disclaimer"] is True
    assert RULE_NOTICE in reply["text"]
    assert reply["ingredientIds"] == ["keratin", "panthenol"]
    assert any(c["status"] == "error" for c in _ai_calls()), "上游失败也必须留失败调用日志"


# --------------------------------------------------------------------------- 7. 未配置密钥 → 规则降级
def test_unconfigured_model_uses_rule_reply_without_fake_calls(rule_ctx):
    with rule_ctx.client as client:
        response = client.post("/api/v1/advisor/messages", json={"text": "头皮出油快怎么办？"})
    assert response.status_code == 200, response.text
    reply = response.json()["reply"]
    assert reply["disclaimer"] is True
    assert RULE_NOTICE in reply["text"]
    assert "出油" in reply["text"] and "1–2 天" in reply["text"]
    assert reply["suggestions"], "降级回复也应提供追问建议"
    assert reply["productIds"] == [], "未提供商品白名单时不得自造商品 ID"
    assert _ai_calls() == [], "未配置模型时不得产生任何模型调用日志（禁止伪造）"


# --------------------------------------------------------------------------- 8. 历史轮次与上限
def test_history_rounds_are_persisted_and_capped_at_twenty(rule_ctx):
    headers = {"X-Advisor-Session": "sess-round2-history-0001"}
    with rule_ctx.client as client:
        for index in range(11):
            response = client.post(
                "/api/v1/advisor/messages",
                json={"text": f"帮我安排这周的洗护（第 {index + 1} 轮）"},
                headers=headers,
            )
            assert response.status_code == 200, response.text
        history = client.get("/api/v1/advisor/messages", headers=headers).json()
    messages = history["messages"]
    assert len(messages) == 20, "会话历史只保留最近 20 条"
    assert [m["role"] for m in messages] == ["user", "assistant"] * 10
    assert messages[-2]["text"] == "帮我安排这周的洗护（第 11 轮）"
    assert messages[-1]["role"] == "assistant"
    assert messages[-1]["disclaimer"] is True
    assert all(m["id"] and m["createdAt"] for m in messages)
    ttl = _redis_ttl("advisor:anon:sess-round2-history-0001")
    assert 1700 < ttl <= 1800, "匿名会话历史 TTL 应为 30 分钟"


def test_anonymous_without_session_header_falls_back_to_ip_key(rule_ctx):
    with rule_ctx.client as client:
        assert client.post("/api/v1/advisor/messages", json={"text": "你好"}).status_code == 200
        history = client.get("/api/v1/advisor/messages").json()
        assert client.post(
            "/api/v1/advisor/messages",
            json={"text": "你好"},
            headers={"X-Advisor-Session": "bad header with spaces"},
        ).status_code == 200
    assert len(history["messages"]) == 2
    assert _redis_ttl("advisor:anon:ip:testclient") > 0


# --------------------------------------------------------------------------- 9. 合法 Bearer
def test_valid_bearer_binds_history_to_user(llm_ctx, monkeypatch):
    from app.integration import auth_bridge

    monkeypatch.setattr(
        auth_bridge,
        "resolve_foundation_user",
        lambda token: {"id": "u-advisor-0001", "user_no": "U0001", "nickname": "小禾", "is_demo": False},
    )
    headers_a = {"Authorization": "Bearer valid-token", "X-Advisor-Session": "sess-user-a-0001"}
    headers_b = {"Authorization": "Bearer valid-token", "X-Advisor-Session": "sess-user-b-0002"}
    with llm_ctx.client as client:
        first = client.post("/api/v1/advisor/messages", json={"text": "你好"}, headers=headers_a)
        assert first.status_code == 200, first.text
        # 换一个前端会话头，但仍应命中共用的 user 级历史
        history = client.get("/api/v1/advisor/messages", headers=headers_b).json()
        anonymous = client.get("/api/v1/advisor/messages", headers={"X-Advisor-Session": "sess-user-a-0001"}).json()
    assert len(history["messages"]) == 2
    assert history["messages"][0]["text"] == "你好"
    assert anonymous["messages"] == []
    ttl = _redis_ttl("advisor:user:u-advisor-0001")
    assert 86000 < ttl <= 86400, "登录用户会话历史 TTL 应为 24 小时"


def test_invalid_bearer_is_treated_as_anonymous(rule_ctx):
    with rule_ctx.client as client:
        response = client.post(
            "/api/v1/advisor/messages",
            json={"text": "头皮出油快怎么办？"},
            headers={"Authorization": "Bearer not-a-real-token", "X-Advisor-Session": "sess-anon-fallback"},
        )
        history = client.get(
            "/api/v1/advisor/messages",
            headers={"Authorization": "Bearer not-a-real-token", "X-Advisor-Session": "sess-anon-fallback"},
        ).json()
    assert response.status_code == 200, "凭证无效时按匿名继续，不得返回 401"
    assert len(history["messages"]) == 2


def test_valid_bearer_uses_real_foundation_token_and_users_table(rule_ctx):
    """不 monkeypatch：真实签发第一阶段 access token + 真实查询 users 表完成身份桥接。"""
    import app.models.account as foundation_models  # noqa: F401  注册第一阶段表到 Base.metadata
    from app.core.database import Base as FoundationBase
    from app.core.security import create_access_token, hash_password

    engine = create_engine(TEST_DATABASE_URL, future=True)
    # 测试库若尚未执行 alembic（主控首次跑本套件时），用幂等 create_all 建基础表
    FoundationBase.metadata.create_all(engine, checkfirst=True)
    user_id = "7f2c4d0e-6a41-4b1f-9b8f-3f1d2c3b4a59"
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
        conn.execute(
            text(
                "INSERT INTO users (id, user_no, nickname, email, password_hash, status, is_demo, membership_level) "
                "VALUES (:id, :user_no, :nickname, :email, :pwd, 'active', false, 'normal')"
            ),
            {
                "id": user_id,
                "user_no": "UB0001",
                "nickname": "小禾",
                "email": "advisor-b@example.com",
                "pwd": hash_password("Advisor@2026"),
            },
        )
    engine.dispose()

    token, _expire = create_access_token(subject=user_id, user_type="user")
    headers = {"Authorization": f"Bearer {token}"}
    try:
        with rule_ctx.client as client:
            response = client.post("/api/v1/advisor/messages", json={"text": "你好"}, headers=headers)
            assert response.status_code == 200, response.text
            history = client.get("/api/v1/advisor/messages", headers=headers).json()
        assert len(history["messages"]) == 2, "真实令牌应把历史绑定到 advisor:user:{user_id}"
        assert _redis_ttl(f"advisor:user:{user_id}") > 86000
    finally:
        cleanup = create_engine(TEST_DATABASE_URL, future=True)
        with cleanup.begin() as conn:
            conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})
            conn.execute(text("DELETE FROM refresh_tokens WHERE user_id = :id"), {"id": user_id})
        cleanup.dispose()


# --------------------------------------------------------------------------- 11. 规则意图分类
@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("为什么给我推荐这款？", "recommendation"),
        ("头皮出油快怎么办？", "oil"),
        ("我头屑很多，还有点痒", "dandruff"),
        ("敏感头皮能用吗？", "sensitive"),
        ("染烫后发尾干枯分叉", "damaged"),
        ("细软塌怎么让颅顶蓬松", "volume"),
        ("洗头频率要调整吗？", "frequency"),
        ("预算 100 以内有什么选择", "budget"),
        ("硅油会堵毛囊吗？", "ingredient"),
        ("帮我安排这周的洗护", "plan"),
        ("多久能见效？", "duration"),
        ("早上洗还是晚上洗？", "wash_time"),
        ("你好", "greeting"),
        ("今天天气怎么样", "default"),
    ],
)
def test_rule_intent_classification(text, intent):
    assert ADVISOR_SUGGESTIONS == EXPECTED_SUGGESTIONS
    assert classify_intent(text) == intent


def test_rule_reply_never_pretends_to_be_model_output(rule_ctx):
    with rule_ctx.client as client:
        replies = [
            client.post("/api/v1/advisor/messages", json={"text": text}).json()["reply"]
            for text in ("为什么给我推荐这款？", "敏感头皮能用吗？", "预算 100 以内", "帮我安排这周的洗护")
        ]
    for reply in replies:
        assert reply["disclaimer"] is True
        assert RULE_NOTICE in reply["text"]
        assert reply["productIds"] == []  # 无白名单时不得出现商品 ID
        assert reply["suggestions"]


def test_rule_reply_only_cites_products_from_caller_whitelist(rule_ctx):
    """规则路径同样受白名单约束：只引用调用方传入的商品 ID，且不超预算。"""
    with rule_ctx.client as client:
        oily = client.post(
            "/api/v1/advisor/messages",
            json={"text": "头皮出油快怎么办？", "available_products": AVAILABLE_PRODUCTS},
        ).json()["reply"]
        budget = client.post(
            "/api/v1/advisor/messages",
            json={
                # 注意：「怎么选」在前端规则里属于「用法」意图（移植保真），预算类用纯预算句式
                "text": "预算 90 以内",
                "available_products": AVAILABLE_PRODUCTS
                + [{"id": "prod-777", "name": "清爽控油洗发水", "price": 45, "tags": ["控油"]}],
            },
        ).json()["reply"]
    allowed = {p["id"] for p in AVAILABLE_PRODUCTS}
    assert oily["productIds"] and set(oily["productIds"]) <= allowed
    # 预算意图优先挑 ≤90 元的白名单商品
    assert budget["productIds"] == ["prod-777"]
    assert budget["disclaimer"] is True


# --------------------------------------------------------------------------- 12. 挂载顺序鲁棒性
def test_register_beats_spa_catchall_when_mounted_after_it(spa_ctx):
    """统一入口在 create_app 末尾注册 SPA catch-all；顾问 GET 不得被其遮蔽。"""
    with spa_ctx.client as client:
        listing = client.get("/api/v1/advisor/messages")
        assert listing.status_code == 200, listing.text
        assert "suggestions" in listing.json(), "GET 必须命中顾问端点而不是 SPA 通配路由"
        posted = client.post("/api/v1/advisor/messages", json={"text": "你好"})
        assert posted.status_code == 200, posted.text
        # 静态资源仍由 SPA 兜底
        spa = client.get("/advisor")
        assert spa.status_code == 200 and spa.json() == {"spa": "advisor"}


# --------------------------------------------------------------------------- 13. 每日配额超限降级
def test_daily_model_quota_exceeded_degrades_to_rule_reply(llm_ctx, monkeypatch):
    monkeypatch.setattr(advisor_router, "ADVISOR_MODEL_DAILY_QUOTA", 2)
    headers = {"X-Advisor-Session": "sess-quota-0001"}
    with llm_ctx.client as client:
        first = client.post("/api/v1/advisor/messages", json={"text": "出油快怎么办"}, headers=headers).json()
        second = client.post("/api/v1/advisor/messages", json={"text": "还是出油"}, headers=headers).json()
        third = client.post("/api/v1/advisor/messages", json={"text": "继续出油"}, headers=headers).json()
    assert "disclaimer" not in first["reply"], "配额内应走真实模型"
    assert "disclaimer" not in second["reply"], "配额内应走真实模型"
    assert third["reply"]["disclaimer"] is True, "超出每日配额必须降级规则回复"
    assert RULE_NOTICE in third["reply"]["text"]
    assert len(llm_ctx.stub.requests) == 2, "超配额后不得再发起模型调用（费用护栏）"
    assert _redis_ttl("quota:advisor:anon:sess-quota-0001") > 86000
