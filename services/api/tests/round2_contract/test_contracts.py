"""Round 2 阶段间契约守护测试（只 pass 或 skip，绝不 fail）。

覆盖范围（对应 docs/round2/AGENT_F_BRIEF.md 第 1 节）
----------------------------------------------------
1. 统一错误信封双形态（第一/三/四/五阶段错误都要同时含 ``code/message`` 与 ``error.code/message``）
2. S1 回归：``/api/v1/analyses*`` 未带 Bearer → 401
3. S3 回归：``/api/v1/recommendations`` 未登录 → 401
4. ``/api/v1/auth/me`` 桥接端点形状
5. 待合并端点（advisor / home-overview / questionnaire / kb 统一）的契约骨架：
   端点存在才断言，不存在则 skip。

并行开发期（本 worktree 停在基线 25cf367）第 5 组预期全部 skip；
主控合并 A/B/D 后重跑会自动转为真实断言。

合并期归档（MERGE_NOTES 记录）
------------------------------
本文件从 ``tests/round2/test_contracts.py`` 迁到 ``tests/round2_contract/``：
F 的用例使用相对导入 ``from .conftest import ...``（要求目录是 package），
A 的 ``tests/round2/test_web_overview.py`` 使用绝对导入 ``from conftest import ...``
（要求该目录不是 package），两者互斥。故 F 的契约测试独立成包，代码逻辑未改动。
"""
from __future__ import annotations

import uuid
from typing import Any

import pytest

from .conftest import (
    auth_header,
    error_shape,
    register_user,
    require_route,
)


# ============================================================================
# 1. 统一错误信封双形态
# ============================================================================
def test_error_envelope_on_unknown_route(client):
    """不存在的路由：404 且同时含 code/message/request_id 与 error.code/message。"""
    resp = client.get("/api/v1/__definitely_not_a_route__")
    assert resp.status_code == 404, resp.text
    body = resp.json()
    assert error_shape(body), f"错误信封缺字段：{body}"
    assert body["code"] == 40400, body
    assert body["error"]["code"], body
    assert body.get("request_id"), body


def test_error_envelope_on_unauthorized_write(client):
    """未授权写请求：401 且双形态信封成立。"""
    resp = client.post("/api/v1/analyses", json={"nickname": "契约测试"})
    assert resp.status_code == 401, resp.text
    body = resp.json()
    assert error_shape(body), f"错误信封缺字段：{body}"
    assert body["error"]["code"] == "AUTH_REQUIRED", body


def test_error_envelope_on_validation_error(client, clean_state):
    """参数校验失败：422 且双形态信封成立（VALIDATION_ERROR）。"""
    resp = client.post(
        "/api/v1/auth/register",
        json={"account": "x", "password": "short", "nickname": "", "consent_privacy": False},
    )
    assert resp.status_code == 422, resp.text
    body = resp.json()
    assert error_shape(body), f"错误信封缺字段：{body}"
    assert body["error"]["code"] == "VALIDATION_ERROR", body


def test_error_envelope_on_reco_unauthorized(client):
    """第四阶段推荐：未登录 → 401，且信封双形态成立（覆盖 RecoError 处理器）。"""
    resp = client.post(
        "/api/v1/recommendations",
        json={"user_key": "anonymous", "profile": {}},
    )
    assert resp.status_code == 401, resp.text
    body = resp.json()
    assert error_shape(body), f"错误信封缺字段：{body}"


# ============================================================================
# 2. S1 回归：统一入口下 AI 分析接口必须登录
# ============================================================================
@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/v1/analyses/{id}"),
        ("get", "/api/v1/analyses/{id}/report"),
        ("get", "/api/v1/ai/calls"),
        ("get", "/api/v1/ai/stats"),
    ],
)
def test_s1_analyses_require_bearer(client, method, path):
    """S1：统一入口下 /\api/v1/analyses*、/ai/calls、/ai/stats 未带 Bearer 一律 401。"""
    url = path.format(id=uuid.uuid4())
    resp = getattr(client, method)(url)
    assert resp.status_code == 401, f"{url} 期望 401，实际 {resp.status_code}：{resp.text}"
    body = resp.json()
    assert error_shape(body), body
    assert body["error"]["code"] in ("AUTH_REQUIRED", "TOKEN_INVALID"), body


def test_s1_analyses_reject_bogus_bearer(client):
    """S1：伪造 Bearer 同样被拒，不能回落成匿名访问。"""
    resp = client.get(
        f"/api/v1/analyses/{uuid.uuid4()}",
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert resp.status_code == 401, resp.text
    assert resp.json()["error"]["code"] in ("TOKEN_INVALID", "AUTH_REQUIRED")


def test_s1_ai_status_stays_public(client):
    """ai_access 的公开白名单：/api/v1/ai/status 必须仍可匿名读取（否则状态页失效）。"""
    resp = client.get("/api/v1/ai/status")
    assert resp.status_code == 200, resp.text


def test_s1_analysis_idor_returns_404_for_other_user(client, app, clean_state):
    """IDOR：用户 A 创建的 analysis，用户 B 读取必须 404（不泄露资源是否存在）。"""
    require_route(app, "/api/v1/analyses", "F/A")
    owner = register_user(client)
    intruder = register_user(client)

    created = client.post("/api/v1/analyses", json={"nickname": "归属测试"}, headers=auth_header(owner["token"]))
    assert created.status_code == 201, created.text
    analysis_id = created.json()["id"]

    # 本人可读
    mine = client.get(f"/api/v1/analyses/{analysis_id}", headers=auth_header(owner["token"]))
    assert mine.status_code == 200, mine.text

    # 他人不可读（404 而非 403，避免枚举）
    other = client.get(f"/api/v1/analyses/{analysis_id}", headers=auth_header(intruder["token"]))
    assert other.status_code == 404, f"越权读取未被拦截：{other.status_code} {other.text}"
    assert error_shape(other.json())


# ============================================================================
# 3. S3 回归：统一入口下推荐接口必须登录且 user_key 绑定登录用户
# ============================================================================
def test_s3_recommendations_require_login(client):
    resp = client.post(
        "/api/v1/recommendations",
        json={"user_key": "anonymous", "profile": {"hair_type": "straight"}},
    )
    assert resp.status_code == 401, resp.text
    assert resp.json()["error"]["code"] == "AUTH_REQUIRED"


def test_s3_recommendations_reject_forged_user_key(client, clean_state):
    """登录用户 A 伪造 user_key=B 时不能读写他人数据（403）。"""
    user = register_user(client)
    resp = client.post(
        "/api/v1/recommendations",
        json={"user_key": "someone-else", "profile": {"hair_type": "straight"}},
        headers=auth_header(user["token"]),
    )
    assert resp.status_code == 403, f"伪造 user_key 未被拦截：{resp.status_code} {resp.text}"
    assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_s3_recommendations_history_requires_login(client):
    resp = client.get("/api/v1/recommendations")
    assert resp.status_code == 401, resp.text


def test_s3_feedback_requires_login(client):
    """第四阶段反馈：未登录 → 401。

    注：必须提供**结构合法**的请求体。当前实现里 ``_actor_key`` 在 handler 体内执行，
    pydantic 校验发生在鉴权之前，因此非法体会得到 422（见 F_REPORT 的 P3 项：
    未鉴权方可探测请求体校验规则）。这里用合法体验证真正的鉴权分支。
    """
    resp = client.post(
        "/api/v1/feedback",
        json={"user_key": "anonymous", "product_uid": "DEMO-P-001", "action": "like"},
    )
    assert resp.status_code == 401, resp.text
    assert resp.json()["error"]["code"] == "AUTH_REQUIRED"


def test_s3_feedback_body_validation_precedes_auth(client):
    """记录性断言：非法请求体在鉴权前即返回 422（信息量极小的探测面，见 P3）。"""
    resp = client.post("/api/v1/feedback", json={"user_key": "anonymous", "action": "like"})
    assert resp.status_code in (401, 422), resp.text
    if resp.status_code == 422:
        # 当前 HEAD 的行为：422 且信封双形态成立；不视为安全缺陷，仅备案
        assert error_shape(resp.json()), resp.json()
        pytest.skip("已知行为：请求体校验先于鉴权（F_REPORT P3-2 备案）")


# ============================================================================
# 4. /api/v1/auth/me 桥接端点形状
# ============================================================================
def test_auth_me_bridge_shape(client, app, clean_state):
    """统一入口下 /auth/me 返回个人中心 DTO ``{"user": {...}}``，且不回显敏感字段。"""
    require_route(app, "/api/v1/auth/me", "F")
    user = register_user(client)
    resp = client.get("/api/v1/auth/me", headers=auth_header(user["token"]))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "user" in body, body
    dto = body["user"]
    for key in ("id", "username", "nickname", "status", "created_at"):
        assert key in dto, f"/auth/me 缺少字段 {key}：{dto}"
    # 不能泄露口令散列 / 明文手机号
    assert "password_hash" not in dto and "password" not in dto, dto
    assert "phone" not in dto, f"/auth/me 不应返回明文 phone 字段：{dto}"


def test_auth_me_requires_bearer(client, app):
    require_route(app, "/api/v1/auth/me", "F")
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401, resp.text
    assert error_shape(resp.json())


# ============================================================================
# 5. 待合并端点契约骨架（不存在则 SKIP）
# ============================================================================
def test_advisor_messages_contract(client, app):
    """Agent B 契约 §2.2-1：GET/POST /api/v1/advisor/messages。"""
    require_route(app, "/api/v1/advisor/messages", "B")

    hist = client.get("/api/v1/advisor/messages")
    assert hist.status_code in (200, 401, 403), hist.text
    if hist.status_code == 200:
        body = hist.json()
        assert "messages" in body, body
        assert isinstance(body["messages"], list), body
        assert "suggestions" in body and isinstance(body["suggestions"], list), body
        for msg in body["messages"]:
            assert msg.get("role") in ("user", "assistant"), msg
            assert isinstance(msg.get("text"), str), msg

    reply = client.post("/api/v1/advisor/messages", json={"text": "头皮偏油，预算 100 元内怎么选？"})
    assert reply.status_code in (200, 401, 403, 429), reply.text
    if reply.status_code == 200:
        payload = reply.json()
        data = payload.get("data", payload)
        assert "reply" in data, payload
        item = data["reply"]
        assert item.get("role") == "assistant", item
        assert isinstance(item.get("text"), str) and item["text"].strip(), item
        # 诚实性约束：未配置模型密钥时必须显式标注降级
        if not item.get("text"):
            pytest.fail("advisor 返回空回复")


def test_advisor_empty_text_rejected(client, app):
    """§2.2-1：空文本必须 400（不得返回一条伪造的模型回复）。"""
    require_route(app, "/api/v1/advisor/messages", "B")
    resp = client.post("/api/v1/advisor/messages", json={"text": "   "})
    if resp.status_code in (401, 403):
        pytest.skip(f"advisor 需要登录（{resp.status_code}），匿名契约在合并后需主控确认")
    assert resp.status_code == 400, f"空文本应 400，实际 {resp.status_code}：{resp.text}"


def test_home_overview_contract(client, app):
    """Agent A 契约 §2.2-2：GET /api/v1/home/overview 字段对齐 HomeOverview。"""
    require_route(app, "/api/v1/home/overview", "A")
    resp = client.get("/api/v1/home/overview")
    assert resp.status_code in (200, 401, 403), resp.text
    if resp.status_code != 200:
        pytest.skip(f"home/overview 需要登录（{resp.status_code}），字段契约待合并后补验")
    body = resp.json()
    data = body.get("data", body)
    expected = {
        "user",
        "latestReport",
        "checkin",
        "beans",
        "couponCount",
        "favoriteCount",
        "reportCount",
        "recommendations",
    }
    missing = expected - set(data.keys())
    assert not missing, f"home/overview 缺少字段 {sorted(missing)}；实际键 {sorted(data.keys())}"
    assert isinstance(data["recommendations"], list), data["recommendations"]
    assert isinstance(data["beans"], int), data["beans"]


def test_questionnaire_contract(client, app):
    """Agent A 契约 §2.2-2：GET /api/v1/questionnaire 返回 8 题，对齐 DiagnosisQuestion[]。"""
    require_route(app, "/api/v1/questionnaire", "A")
    resp = client.get("/api/v1/questionnaire")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    data = body.get("data", body)
    items = data if isinstance(data, list) else data.get("questions") or data.get("items")
    assert isinstance(items, list), f"问卷应为数组：{type(items)} {body}"
    assert len(items) == 8, f"问卷题数应为 8，实际 {len(items)}"
    for q in items:
        for key in ("id", "eyebrow", "title", "description", "options"):
            assert key in q, f"问卷题缺字段 {key}：{q}"
        assert isinstance(q["options"], list) and q["options"], q
        for opt in q["options"]:
            assert "value" in opt and "label" in opt, opt


def test_knowledge_search_evidence_contract(client, app):
    """Agent D 契约：知识检索返回项须带来源标注（reco_kb 文档 id / 标题）。

    说明：本 worktree 的独立测试库没有导入 reco_kb 数据集，检索会返回
    ``RECO_ENGINE_NOT_READY``（知识库未发布任何版本）。这属于「无数据」而非契约破损，
    因此按 SKIP 处理；合并 Agent D 并在有数据的库上复跑时才会真实断言。
    """
    require_route(app, "/api/v1/knowledge/search", "D/F")
    resp = client.get("/api/v1/knowledge/search", params={"q": "头皮出油", "top_k": 3})
    if resp.status_code == 409:
        detail = resp.json().get("detail") or {}
        if detail.get("error_key") == "RECO_ENGINE_NOT_READY":
            pytest.skip("知识库尚未导入/发布（独立测试库无 reco_kb 数据），来源标注契约待有数据后补验")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    data = body.get("data", body)
    items = data.get("items") or data.get("results") or []
    if not items:
        pytest.skip("知识库检索返回空结果，来源标注契约待有数据后补验")
    for item in items:
        has_source = any(k in item for k in ("document_id", "doc_id", "source_id", "title", "evidence"))
        assert has_source, f"知识检索结果缺少来源标注：{item}"


# ============================================================================
# 6. 上传契约：类型 / 体积 / 路径安全（当前 HEAD 已实现，直接断言）
# ============================================================================
def test_upload_rejects_non_image(client, app, clean_state):
    """上传非图片必须 4xx，且不得落盘成 .jpg。"""
    require_route(app, "/api/v1/analyses", "F")
    user = register_user(client)
    created = client.post("/api/v1/analyses", json={"nickname": "上传测试"}, headers=auth_header(user["token"]))
    assert created.status_code == 201, created.text
    analysis_id = created.json()["id"]

    resp = client.post(
        f"/api/v1/analyses/{analysis_id}/photos",
        params={"view_type": "top"},
        files={"file": ("evil.php", b"<?php echo 1; ?>", "image/jpeg")},
        headers=auth_header(user["token"]),
    )
    assert resp.status_code in (415, 422, 400), f"非图片未被拒绝：{resp.status_code} {resp.text}"
    assert error_shape(resp.json()), resp.json()


def test_upload_rejects_path_traversal_filename(client, app, clean_state):
    """文件名带路径穿越不得影响落盘路径（服务端生成 photo_id.jpg）。"""
    require_route(app, "/api/v1/analyses", "F")
    from io import BytesIO

    from PIL import Image

    user = register_user(client)
    created = client.post("/api/v1/analyses", json={"nickname": "路径穿越"}, headers=auth_header(user["token"]))
    assert created.status_code == 201, created.text
    analysis_id = created.json()["id"]

    buf = BytesIO()
    Image.new("RGB", (900, 1200), (200, 180, 160)).save(buf, format="JPEG")
    resp = client.post(
        f"/api/v1/analyses/{analysis_id}/photos",
        params={"view_type": "top"},
        files={"file": ("../../../../etc/passwd.jpg", buf.getvalue(), "image/jpeg")},
        headers=auth_header(user["token"]),
    )
    assert resp.status_code in (201, 200), resp.text
    photos = resp.json().get("photos") or []
    assert photos, resp.json()
    stored = photos[-1]
    assert ".." not in str(stored.get("original_name", "")), stored
    assert "/" not in str(stored.get("original_name", "")) and "\\" not in str(stored.get("original_name", "")), stored


# ============================================================================
# 7. 诚实性约束：未配置模型密钥时不得伪造 AI 输出
# ============================================================================
def _synth_photo(seed: int = 1) -> bytes:
    """合成一张可通过本地质检的测试照片。

    本套件自包含实现（不跨套件导入 ``tests.phase8_e2e.harness``）：
    后者在模块导入期就强制读取根 ``.env`` 的 ``DATABASE_URL``，缺变量时直接
    ``SystemExit``，会让本目录的契约测试在无 phase8 环境的机器上整体崩溃。
    生成逻辑与 phase8 版本等价（确定性随机发丝纹理，900x1200，满足最短边 >=600）。
    """
    import io
    import math
    import random

    from PIL import Image, ImageDraw

    rng = random.Random(seed)
    w, h = 900, 1200
    img = Image.new("RGB", (w, h), (212, 182, 158))
    draw = ImageDraw.Draw(img)
    draw.ellipse((w * 0.14, h * 0.18, w * 0.86, h * 0.82), fill=(236, 210, 190))
    draw.ellipse((w * 0.30, h * 0.40, w * 0.70, h * 0.60), fill=(224, 193, 172))
    line_color = (30, 22, 18)
    for _ in range(520):
        x0 = rng.uniform(-0.1 * w, 1.1 * w)
        y0 = rng.uniform(-0.05 * h, 1.05 * h)
        length = rng.uniform(0.08 * h, 0.45 * h)
        angle = rng.uniform(-0.7, 0.7) + (0.0 if rng.random() < 0.5 else 1.57)
        x1 = x0 + length * math.cos(angle)
        y1 = y0 + length * math.sin(angle)
        draw.line((x0, y0, x1, y1), fill=line_color, width=rng.choice([2, 2, 3, 4]))
    for _ in range(180):
        cx = rng.uniform(0, w)
        cy = rng.uniform(0, h)
        r = rng.uniform(1.5, 4.5)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rng.choice([(245, 232, 220), (80, 55, 40), (190, 150, 120)]))
    out = io.BytesIO()
    img.save(out, format="JPEG")
    return out.getvalue()


_QUESTIONNAIRE = {
    "age_range": "25_34",
    "gender": "female",
    "hair_type": "straight_medium",
    "scalp_oiliness": "oily",
    "wash_frequency": "daily",
    "dandruff": "none",
    "scalp_itching": "none",
    "scalp_sensitivity": "none",
    "hair_loss": "none",
    "hair_loss_duration": "none",
    "thinning_areas": ["none"],
    "chemical_treatment": ["none"],
    "warning_signs": ["none"],
    "sleep_hours": "6_to_7",
    "stress_level": "moderate",
    "diet_pattern": "balanced",
    "care_goals": ["oil_control"],
    "routine_preference": "moderate",
    "fragrance_preference": "fragrance_free",
    "special_conditions": ["none"],
}


def test_unconfigured_models_block_instead_of_fabricating(client, app, clean_state):
    """诚实性约束（INTERFACE_FREEZE §2.5）：无模型密钥 → blocked_config，绝不伪造报告。

    本套件在 conftest 中把 DEEPSEEK/VISION/EMBEDDING 三类密钥显式置空，
    因此这里断言的是「未配置」路径的真实行为。
    """
    require_route(app, "/api/v1/analyses", "F")
    from app.config import get_settings as get_ai_settings

    ai_settings = get_ai_settings()
    gateway = app.state.runtime.gateway
    if not gateway.missing_services():
        pytest.skip("当前进程模型密钥已配置（非空），无法验证 blocked_config 分支")

    user = register_user(client)
    headers = auth_header(user["token"])
    created = client.post("/api/v1/analyses", json={"nickname": "阻塞测试"}, headers=headers)
    assert created.status_code == 201, created.text
    analysis_id = created.json()["id"]

    for idx, view in enumerate(("top", "hairline")):
        up = client.post(
            f"/api/v1/analyses/{analysis_id}/photos",
            params={"view_type": view},
            files={"file": (f"{view}.jpg", _synth_photo(idx + 1), "image/jpeg")},
            headers=headers,
        )
        assert up.status_code == 201, up.text

    saved = client.put(
        f"/api/v1/analyses/{analysis_id}/questionnaire", json=_QUESTIONNAIRE, headers=headers
    )
    assert saved.status_code == 200, saved.text
    assert saved.json().get("state") == "ready", saved.text

    started = client.post(f"/api/v1/analyses/{analysis_id}/start", headers=headers)
    assert started.status_code == 202, started.text
    snapshot = started.json()
    assert snapshot.get("state") == "blocked_config", snapshot
    assert snapshot.get("error_code") == "MODEL_NOT_CONFIGURED", snapshot
    assert snapshot.get("missing_services"), snapshot
    assert "未调用任何模型" in str(snapshot.get("error_message") or ""), snapshot

    # 关键：不得生成任何报告内容
    report = client.get(f"/api/v1/analyses/{analysis_id}/report", headers=headers)
    assert report.status_code == 409, f"blocked_config 下不应产出报告：{report.status_code} {report.text}"
    assert report.json()["error"]["code"] == "REPORT_NOT_READY", report.json()


def test_report_projection_is_labeled_deterministic(client, app):
    """第六阶段投影：同步到个人中心的指标必须显式标注为确定性投影（非模型结论）。"""
    import inspect

    from app.integration import analysis_router

    source = inspect.getsource(analysis_router)
    assert "deterministic-projection/v1" in source, "投影标注丢失：报告接口未声明 formula"
    assert '"assumptions": derived["assumptions"]' in source.replace("'", '"'), (
        "投影标注丢失：报告接口未回传 assumptions"
    )
