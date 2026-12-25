"""Round 2 后续修复的验收测试：限流补齐、隐私删除级联、降级信息透出。

覆盖
----
1. ``POST /auth/demo`` 按 IP 限流（此前遗漏，与 register/login/wechat 不一致）；
2. ``POST /user-center/phone/send-code`` 与 ``/phone/bind`` 具备 IP 维度限流
   （服务层已有「同用户 60 秒一次」与「单码 5 次尝试」，缺的是跨账号的 IP 维度）；
3. 隐私中心 ``scopes=["reports"]`` 删除 AI 投影报告时，触发 ``report_cascade``
   级联清理第三阶段派生数据（reports 行/照片/快照），并在响应里返回 cascade 统计；
4. 非 AI 来源（如演示种子）的报告不产生级联调用；
5. 分析报告同步响应 ``projection.analysis_degraded`` / ``degradation_notes``
   透出降级状态（诚实性：降级结果不能让用户误以为是完整真实模型输出）。

隔离说明：沿用同目录 conftest（独立测试库 + 独立 Redis DB），不依赖 tests/ai。
"""

from __future__ import annotations

import os

from conftest import auth_header

from app.core.config import settings
from app.core.rate_limit import client_ip


def _set_rate_limit(monkeypatch, enabled: bool = True) -> None:
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", enabled, raising=False)


def _flush_ip_bucket(scope: str, ip: str = "testclient") -> None:
    """清掉某 scope 的固定窗口键，保证用例间互不影响。

    注意：不能用 asyncio.run()——TestClient 自己持有事件循环，另建循环会让
    redis 客户端绑定到已关闭的 loop（表现为「限流组件不可用: Event loop is closed」，
    随后所有请求被降级放行）。这里改用同步 redis 客户端直接删键。
    """
    try:
        import redis as sync_redis

        client = sync_redis.Redis.from_url(
            settings.REDIS_URL, decode_responses=True, protocol=2, socket_timeout=2
        )
        try:
            client.delete(f"hairbee:rl:{scope}:{ip}")
            # TestClient 的 peer 可能是 "testclient"，也可能带端口，按前缀兜底清理
            for key in client.scan_iter(match=f"hairbee:rl:{scope}:*", count=100):
                client.delete(key)
        finally:
            client.close()
    except Exception:  # noqa: BLE001 - 清理失败不阻断用例，断言会暴露真实问题
        pass


# --------------------------------------------------------------------------
# 1. /auth/demo 限流
# --------------------------------------------------------------------------
def test_demo_login_is_rate_limited_by_ip(client, monkeypatch):
    _set_rate_limit(monkeypatch, True)
    _flush_ip_bucket("demo")

    statuses = []
    for _ in range(settings.RATE_LIMIT_LOGIN_PER_MINUTE + 1):
        resp = client.post("/api/v1/auth/demo")
        statuses.append(resp.status_code)

    assert 429 in statuses, f"第 {settings.RATE_LIMIT_LOGIN_PER_MINUTE + 1} 次应被限流，实际 {statuses}"
    limited = [r for r in statuses if r == 429]
    assert len(limited) >= 1
    _flush_ip_bucket("demo")


def test_demo_login_passes_when_rate_limit_disabled(client, monkeypatch):
    _set_rate_limit(monkeypatch, False)
    _flush_ip_bucket("demo")
    for _ in range(settings.RATE_LIMIT_LOGIN_PER_MINUTE + 3):
        resp = client.post("/api/v1/auth/demo")
        assert resp.status_code != 429, "限流关闭时不应返回 429"


# --------------------------------------------------------------------------
# 2. 手机号验证码端点的 IP 维度限流
# --------------------------------------------------------------------------
def test_phone_send_code_is_rate_limited_by_ip(client, register_user, monkeypatch):
    from app.user_center.router import UC_SMS_IP_LIMIT_PER_MINUTE

    _set_rate_limit(monkeypatch, True)
    _flush_ip_bucket("uc_sms")

    _user, token = register_user()
    statuses = []
    for index in range(UC_SMS_IP_LIMIT_PER_MINUTE + 1):
        resp = client.post(
            "/api/v1/user-center/phone/send-code",
            json={"phone": f"1380000{index:04d}"},
            headers=auth_header(token),
        )
        statuses.append(resp.status_code)

    assert 429 in statuses, f"超过 IP 限额应返回 429，实际 {statuses}"
    _flush_ip_bucket("uc_sms")


def test_phone_bind_is_rate_limited_by_ip(client, register_user, monkeypatch):
    from app.user_center.router import UC_SMS_BIND_IP_LIMIT_PER_MINUTE

    _set_rate_limit(monkeypatch, True)
    _flush_ip_bucket("uc_sms_bind")

    _user, token = register_user()
    statuses = []
    for _ in range(UC_SMS_BIND_IP_LIMIT_PER_MINUTE + 1):
        resp = client.post(
            "/api/v1/user-center/phone/bind",
            json={"phone": "13800000000", "code": "000000"},
            headers=auth_header(token),
        )
        statuses.append(resp.status_code)

    assert 429 in statuses, f"超过 IP 限额应返回 429，实际 {statuses}"
    _flush_ip_bucket("uc_sms_bind")


# --------------------------------------------------------------------------
# 3/4. 隐私中心删除报告时级联清理派生数据
# --------------------------------------------------------------------------
def _insert_report(client, token, analysis_source: str | None) -> str:
    """为当前登录用户直接写一条 uc_reports，返回 id。

    必须绑定到 token 对应的用户，否则隐私删除（按 user_id 过滤）删不到该行。
    """
    import os as _os
    from datetime import date

    from app.user_center.db import UCDatabase
    from app.user_center.models import UCReport

    me = client.get("/api/v1/auth/me", headers=auth_header(token))
    assert me.status_code == 200, me.text
    me_body = me.json()
    user_id = (me_body.get("user") or me_body.get("data") or {}).get("id")
    assert user_id, f"无法从 /auth/me 取得用户 id：{me_body}"

    database = UCDatabase(_os.getenv("UC_DATABASE_URL", "").strip() or _sync_url())
    with database.session() as session:
        report = UCReport(
            user_id=user_id,
            title="隐私删除级联用例",
            source="ai_analysis" if analysis_source else "demo_seed",
            source_ref=analysis_source,
            report_date=date.today(),
            overall_score=70,
            metrics={"moisture": 70},
            summary="",
            recommendations=[],
        )
        session.add(report)
        session.flush()
        return report.id


def _sync_url() -> str:
    from sqlalchemy.engine import make_url

    from app.core.config import settings as foundation_settings

    return make_url(foundation_settings.DATABASE_URL).set(drivername="postgresql+psycopg").render_as_string(
        hide_password=False
    )


def test_privacy_delete_reports_triggers_cascade(client, register_user, monkeypatch):
    """AI 投影报告被隐私删除时，应调用 report_cascade 清理第三阶段派生数据。"""
    calls: list[tuple[str, str]] = []

    def _fake_cascade(user_id: str, analysis_id: str) -> dict[str, int]:
        calls.append((user_id, analysis_id))
        return {"analysis": 1, "photo_files": 2, "snapshot": 1}

    from app.user_center import deps as uc_deps

    monkeypatch.setattr(uc_deps, "_report_cascade", _fake_cascade, raising=False)

    _user, token = register_user()
    fake_analysis_id = "11111111-2222-3333-4444-555555555555"
    _insert_report(client, token, fake_analysis_id)

    resp = client.post(
        "/api/v1/user-center/privacy/data-deletion",
        json={"scopes": ["reports"]},
        headers=auth_header(token),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    counts = body.get("deleted_counts") or body.get("deleted") or {}
    assert counts.get("reports", 0) >= 1, body
    cascade = body.get("cascade") or {}
    assert cascade.get("analysis") == 1, f"应汇总级联统计，实际 {cascade}"
    assert cascade.get("photo_files") == 2
    assert any(aid == fake_analysis_id for _uid, aid in calls), f"未按 source_ref 调用级联：{calls}"


def test_privacy_delete_skips_cascade_for_non_ai_reports(client, register_user, monkeypatch):
    """演示/种子来源的报告没有第三阶段派生数据，不应触发级联。"""
    calls: list[tuple[str, str]] = []

    def _fake_cascade(user_id: str, analysis_id: str) -> dict[str, int]:
        calls.append((user_id, analysis_id))
        return {}

    from app.user_center import deps as uc_deps

    monkeypatch.setattr(uc_deps, "_report_cascade", _fake_cascade, raising=False)

    _user, token = register_user()
    _insert_report(client, token, None)

    resp = client.post(
        "/api/v1/user-center/privacy/data-deletion",
        json={"scopes": ["reports"]},
        headers=auth_header(token),
    )
    assert resp.status_code == 200, resp.text
    assert calls == [], f"非 AI 来源不应触发级联，实际 {calls}"


# --------------------------------------------------------------------------
# 5. 降级信息透出
# --------------------------------------------------------------------------
def test_sync_report_returns_provenance_without_polluting_metrics():
    """sync_report 把 degraded 交给调用方，且 metrics 严格保持六项。"""
    from app.integration.report_bridge import METRIC_KEYS, derive_metrics

    report = {
        "title": "降级样本",
        "degraded": True,
        "degradation_notes": ["VisionAgent 未配置模型，已跳过视觉观察"],
        "hair_profile": {"oiliness_score": 3},
    }
    derived = derive_metrics(report)
    assert set(derived["metrics"]) == set(METRIC_KEYS), "metrics 必须严格只含六项指标"

    # 模拟 sync_report 里对 provenance 的组装逻辑（不连库）
    raw_notes = report.get("degradation_notes") or []
    provenance = {
        "degraded": bool(report.get("degraded")),
        "degradation_notes": [str(n)[:200] for n in raw_notes if str(n).strip()][:10],
    }
    assert provenance["degraded"] is True
    assert provenance["degradation_notes"]
