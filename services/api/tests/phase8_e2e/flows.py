"""全链路联调公用业务流程（只走统一网关的真实 HTTP 接口）。"""
from __future__ import annotations

import time
from typing import Any

from . import harness
from .harness import ADMIN_PASSWORD, ADMIN_USERNAME, RECO_ADMIN_TOKEN, dig, unwrap

PASSWORD = "HairBee@Phase8"
TERMINAL_ANALYSIS_STATES = {"completed", "completed_degraded", "failed", "blocked_config", "cancelled"}


def data_of(payload: Any) -> Any:
    return unwrap(payload)


def register_user(api, tag: str, nickname: str = "蜜友小禾", password: str = PASSWORD, consent: bool = True) -> dict:
    account = f"{tag}@example.com"
    status, payload, _ = api.call("POST", "/api/v1/auth/register", json_body={
        "account": account, "password": password, "nickname": nickname, "consent_privacy": consent})
    data = unwrap(payload) or {}
    token = dig(data, "token", "access_token")
    user = dig(data, "user") or {}
    return {"status": status, "payload": payload, "data": data, "token": token, "user": user,
            "user_id": user.get("id") if isinstance(user, dict) else None, "account": account, "password": password}


def login(api, account: str, password: str) -> dict:
    status, payload, _ = api.call("POST", "/api/v1/auth/login", json_body={"account": account, "password": password})
    data = unwrap(payload) or {}
    return {"status": status, "payload": payload, "data": data, "token": dig(data, "token", "access_token"),
            "user": dig(data, "user") or {}}


def admin_login(api) -> dict:
    status, payload, _ = api.call("POST", "/api/v1/admin/auth/login", json_body={
        "username": ADMIN_USERNAME, "password": ADMIN_PASSWORD})
    data = unwrap(payload) or {}
    return {"status": status, "payload": payload, "data": data, "token": dig(data, "token", "access_token"),
            "admin": dig(data, "admin") or dig(data, "user") or {}}


def reco_call(api, admin_token: str | None, method: str, path: str, json_body: Any = None, params: dict | None = None):
    extra = {"X-Admin-Token": RECO_ADMIN_TOKEN}
    return api.call(method, path, token=admin_token, headers=extra, json_body=json_body, params=params)


def _items(data: Any) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("items", "records", "rows", "reviews", "list", "datasets"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


def _version_id(data: Any) -> Any:
    if isinstance(data, dict):
        for key in ("version_id", "id"):
            if data.get(key) is not None:
                return data.get(key)
        for key in ("version", "dataset", "dataset_version"):
            value = data.get(key)
            if isinstance(value, dict) and value.get("id") is not None:
                return value.get("id")
    return None


def import_dataset(api, admin_token: str, dataset_type: str, version_tag: str, notes: str = "phase8 e2e") -> dict:
    status, payload, _ = reco_call(api, admin_token, "POST", "/api/v1/admin/recommendation/datasets/import",
                                   {"dataset_type": dataset_type, "version_tag": version_tag, "notes": notes})
    data = unwrap(payload)
    return {"status": status, "payload": payload, "data": data, "version_id": _version_id(data)}


def list_pending_reviews(api, admin_token: str, version_id: Any) -> dict:
    status, payload, _ = reco_call(api, admin_token, "GET",
                                   f"/api/v1/admin/recommendation/datasets/{version_id}/reviews",
                                   params={"decision": "pending"})
    data = unwrap(payload)
    return {"status": status, "payload": payload, "data": data, "items": _items(data)}


def decide_review(api, admin_token: str, record_id: Any, decision: str = "approved", reviewer: str = "联调审核员", note: str = "") -> dict:
    status, payload, _ = reco_call(api, admin_token, "POST",
                                   f"/api/v1/admin/recommendation/reviews/{record_id}/decision",
                                   {"decision": decision, "reviewer": reviewer, "note": note})
    return {"status": status, "payload": payload, "data": unwrap(payload)}


def approve_all_pending(api, admin_token: str, version_id: Any, max_rounds: int = 40) -> dict:
    """把某版本下 pending 的审核记录全部通过（必要时跳过无法识别的条目并记录）。"""
    approved = 0
    notes: list[str] = []
    for _ in range(max_rounds):
        resp = list_pending_reviews(api, admin_token, version_id)
        if resp["status"] != 200:
            notes.append(f"查询待审核失败: {resp['status']} {str(resp['payload'])[:200]}")
            return {"ok": False, "approved": approved, "notes": notes, "last_items": resp.get("items", [])}
        items = resp["items"]
        if not items:
            return {"ok": True, "approved": approved, "notes": notes, "last_items": []}
        progressed = False
        for item in items:
            record_id = item.get("id") if isinstance(item, dict) else None
            if record_id is None and isinstance(item, dict):
                record_id = item.get("record_id")
            if record_id is None:
                notes.append("审核条目缺少 id: " + str(item)[:160])
                continue
            decided = decide_review(api, admin_token, record_id, "approved")
            if decided["status"] == 200:
                approved += 1
                progressed = True
            else:
                notes.append(f"通过记录 {record_id} 失败: {decided['status']} {str(decided['payload'])[:160]}")
                item["_failed"] = True
        if not progressed:
            return {"ok": False, "approved": approved, "notes": notes, "last_items": items}
    return {"ok": False, "approved": approved, "notes": notes + ["超过最大审核轮次"], "last_items": []}


def publish_dataset(api, admin_token: str, version_id: Any, actor: str = "联调运营") -> dict:
    status, payload, _ = reco_call(api, admin_token, "POST",
                                   f"/api/v1/admin/recommendation/datasets/{version_id}/publish",
                                   {"actor": actor})
    return {"status": status, "payload": payload, "data": unwrap(payload)}


def get_dataset(api, admin_token: str, version_id: Any) -> dict:
    status, payload, _ = reco_call(api, admin_token, "GET", f"/api/v1/admin/recommendation/datasets/{version_id}")
    return {"status": status, "payload": payload, "data": unwrap(payload)}


def create_analysis(api, token: str, nickname: str = "蜜友小禾") -> dict:
    status, payload, _ = api.call("POST", "/api/v1/analyses", token=token, json_body={"nickname": nickname})
    data = payload if isinstance(payload, dict) else {}
    analysis_id = data.get("id") or data.get("analysis_id") or dig(data, "analysis", "id")
    return {"status": status, "payload": payload, "data": data, "analysis_id": analysis_id}


def upload_photo(api, token: str, analysis_id: str, view_type: str, photo: bytes, filename: str | None = None) -> dict:
    status, payload, _ = api.call("POST", f"/api/v1/analyses/{analysis_id}/photos", token=token,
                                  params={"view_type": view_type},
                                  files={"file": (filename or f"{view_type}.jpg", photo, "image/jpeg")})
    return {"status": status, "payload": payload, "data": payload}


def save_questionnaire(api, token: str, analysis_id: str, questionnaire: dict) -> dict:
    status, payload, _ = api.call("PUT", f"/api/v1/analyses/{analysis_id}/questionnaire", token=token, json_body=questionnaire)
    return {"status": status, "payload": payload, "data": payload}


def start_analysis(api, token: str, analysis_id: str) -> dict:
    status, payload, _ = api.call("POST", f"/api/v1/analyses/{analysis_id}/start", token=token)
    return {"status": status, "payload": payload, "data": payload}


def wait_analysis(api, token: str, analysis_id: str, timeout: float = 150.0, interval: float = 0.5) -> dict:
    observed: list[tuple[str, int]] = []
    deadline = time.monotonic() + timeout
    snap: dict = {}
    while time.monotonic() < deadline:
        status, payload, _ = api.call("GET", f"/api/v1/analyses/{analysis_id}", token=token)
        if status == 200 and isinstance(payload, dict):
            snap = payload
            progress = payload.get("progress") or {}
            pair = (str(payload.get("state")), int(progress.get("percent", 0) or 0))
            if not observed or observed[-1] != pair:
                observed.append(pair)
            if pair[0] in TERMINAL_ANALYSIS_STATES:
                break
        time.sleep(interval)
    else:
        return {"snap": snap, "observed": observed, "terminal": False, "timeout": True}
    return {"snap": snap, "observed": observed, "terminal": True, "timeout": False}


def run_full_ai_analysis(api, token: str, q: dict, nickname: str = "蜜友小禾") -> dict:
    """真实用户流程：建立分析→上传 top/hairline→问卷→提交→轮询至终态→取报告。"""
    out: dict[str, Any] = {"steps": {}}
    created = create_analysis(api, token, nickname)
    out["create"] = created
    aid = created["analysis_id"]
    out["analysis_id"] = aid
    if not aid:
        return out
    top = upload_photo(api, token, aid, "top", harness.make_photo(seed=1), "top.jpg")
    hair = upload_photo(api, token, aid, "hairline", harness.make_photo(seed=2), "hairline.jpg")
    out["steps"]["top"] = top
    out["steps"]["hairline"] = hair
    out["snapshot_after_photos"] = (upload_photo.__globals__["unwrap"](hair["payload"]) if isinstance(hair["payload"], dict) else None) or hair["data"]
    saved = save_questionnaire(api, token, aid, q)
    out["steps"]["questionnaire"] = saved
    started = start_analysis(api, token, aid)
    out["steps"]["start"] = started
    waited = wait_analysis(api, token, aid)
    out["wait"] = waited
    out["final"] = waited.get("snap") or {}
    status, report, _ = api.call("GET", f"/api/v1/analyses/{aid}/report", token=token)
    out["report_status"] = status
    out["report"] = report if isinstance(report, dict) else {}
    return out


def report_profile(report: dict) -> dict:
    """从 AI 报告（content）提取可用于精准推荐/顾问的结构化档案。"""
    content = report.get("content") or {}
    hair = content.get("hair_profile") or {}
    vision = content.get("vision") or {}
    answers = hair.get("questionnaire") or hair.get("answers") or content.get("questionnaire") or {}
    profile: dict[str, Any] = {}
    if isinstance(answers, dict):
        for key in ("age_range", "gender", "hair_type", "scalp_oiliness", "wash_frequency", "dandruff",
                    "scalp_itching", "scalp_sensitivity", "hair_loss", "hair_loss_duration", "thinning_areas",
                    "chemical_treatment", "warning_signs", "sleep_hours", "stress_level", "diet_pattern",
                    "care_goals", "routine_preference", "fragrance_preference", "special_conditions", "notes"):
            if key in answers and answers[key] is not None:
                profile[key] = answers[key]
    return {"hair_profile": hair, "vision": vision, "profile_fields": profile, "content": content}


def recommendation(api, token: str | None, profile: dict, user_key: str, options: dict | None = None, method: str = "POST") -> dict:
    body = {"user_key": user_key, "profile": profile, "options": options or {"limit": 3, "include_trace": True}}
    if method == "GET":
        status, payload, _ = api.call("GET", "/api/v1/recommendations", token=token, params={"user_key": user_key, "limit": (options or {}).get("limit", 3)})
    else:
        status, payload, _ = api.call("POST", "/api/v1/recommendations", token=token, json_body=body)
    return {"status": status, "payload": payload, "data": unwrap(payload), "raw": payload}


def uc_get(api, token: str, path: str, params: dict | None = None) -> dict:
    status, payload, _ = api.call("GET", "/api/v1/user-center" + path, token=token, params=params)
    return {"status": status, "payload": payload}


def uc_post(api, token: str, path: str, body: Any = None, method: str = "POST") -> dict:
    status, payload, _ = api.call(method, "/api/v1/user-center" + path, token=token, json_body=body)
    return {"status": status, "payload": payload}


def poll_until(predicate, timeout: float = 20.0, interval: float = 0.4):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        last = predicate()
        if last:
            return last
        time.sleep(interval)
    return last
