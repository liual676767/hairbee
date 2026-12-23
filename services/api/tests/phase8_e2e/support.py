"""第八阶段链路测试公用支撑：数据集引导、用户缓存、响应解析小工具。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import flows, harness
from .harness import dig, unwrap


def admin_token(api, state: dict) -> str | None:
    if state.get("admin_token"):
        return state["admin_token"]
    res = flows.admin_login(api)
    state["admin_login"] = res
    if res.get("token"):
        state["admin_token"] = res["token"]
    return res.get("token")


def list_datasets(api, admin_t: str, dataset_type: str) -> list[dict]:
    st, payload, _ = flows.reco_call(api, admin_t, "GET", "/api/v1/admin/recommendation/datasets",
                                     params={"dataset_type": dataset_type})
    data = unwrap(payload)
    if isinstance(data, list):
        return [d for d in data if isinstance(d, dict)]
    if isinstance(data, dict):
        for k in ("items", "datasets", "records"):
            if isinstance(data.get(k), list):
                return [d for d in data[k] if isinstance(d, dict)]
    return []


def published_version(api, admin_t: str, dataset_type: str) -> dict | None:
    for v in list_datasets(api, admin_t, dataset_type):
        if v.get("status") == "published" and v.get("is_current"):
            return v
    return None


def ensure_dataset(api, state: dict, dataset_type: str, tag: str) -> dict:
    """确保某数据集有当前已发布版本：已存在则复用；否则 导入→审核通过→发布。"""
    key = f"{dataset_type}_version_id"
    admin_t = admin_token(api, state)
    cur = published_version(api, admin_t, dataset_type)
    if cur is not None:
        state[key] = cur.get("id")
        return {"version_id": cur.get("id"), "reused": True, "version": cur}
    imp = flows.import_dataset(api, admin_t, dataset_type, tag, notes="phase8 e2e bootstrap")
    vid = imp.get("version_id")
    if not vid:
        return {"ok": False, "import": imp, "version_id": None, "reused": False}
    approve = flows.approve_all_pending(api, admin_t, vid)
    pub = flows.publish_dataset(api, admin_t, vid)
    state[key] = vid
    return {"version_id": vid, "import": imp, "approve": approve, "publish": pub, "reused": False}


def primary_user(api, state: dict) -> dict:
    if state.get("primary_user"):
        return state["primary_user"]
    u = flows.register_user(api, "phase8.main", "蜜友小禾")
    state["primary_user"] = u
    state["primary_token"] = u.get("token")
    state["primary_user_id"] = u.get("user_id")
    return u


def reco(api, method: str, path: str, json_body: Any = None, params: dict | None = None, token: str | None = None) -> dict:
    """调用推荐域公开接口（/api/v1/...），返回 status / payload / unwrap 后的 data。

    统一入口下 `/recommendations*` 需要登录（第十一阶段接入：推荐身份=基础域用户 id，
    只能读写自己的推荐记录）；公开商品/知识库查询仍可匿名。调用方按需传 token。
    """
    full = path if path.startswith("/api/v1") else "/api/v1" + path
    status, payload, _ = api.call(method, full, token=token, json_body=json_body, params=params)
    return {"status": status, "payload": payload, "data": unwrap(payload)}


def content_of(report: Any) -> dict:
    """报告接口可能直接返回内容，也可能返回 {id, content: {...}}；统一取出内容字典。"""
    if not isinstance(report, dict):
        return {}
    inner = report.get("content")
    if isinstance(inner, dict) and ("hair_profile" in inner or "retrieval" in inner or "vision" in inner):
        return inner
    return report


def err_code(payload: Any) -> Any:
    if isinstance(payload, dict):
        if isinstance(payload.get("error"), dict):
            return payload["error"].get("code")
        return payload.get("error_code") or payload.get("code")
    return None


def get_report(api, token: str, analysis_id: str) -> dict:
    status, payload, _ = api.call("GET", f"/api/v1/analyses/{analysis_id}/report", token=token)
    return {"status": status, "payload": payload, "content": content_of(payload)}


def uc(api, token: str, method: str, path: str, body: Any = None, params: dict | None = None) -> dict:
    # 允许调用方传入带 "/user-center" 前缀的完整路径，避免前缀重复拼接出 /api/v1/user-center/user-center/...
    if path.startswith("/user-center"):
        path = path[len("/user-center"):] or "/"
    elif path.startswith("/api/v1/user-center"):
        path = path[len("/api/v1/user-center"):] or "/"
    status, payload, _ = api.call(method, "/api/v1/user-center" + path, token=token, json_body=body, params=params)
    return {"status": status, "payload": payload, "data": unwrap(payload)}


def run_uc_analysis(api, token: str, q: dict, nickname: str = "蜜友小禾", timeout: float = 150.0,
                    photo_top: bytes | None = None, photo_hair: bytes | None = None) -> dict:
    """登录用户的完整 AI 分析流程（走 /api/v1/user-center/analyses 带归属校验的网关接口）。

    真实顺序：创建 → 上传 top / hairline → 问卷 → 提交 → 轮询 → 读取报告（同时投影到个人中心）。
    """
    import time as _time

    base = "/api/v1/user-center/analyses"
    out: dict[str, Any] = {"steps": {}, "observed": []}
    st, payload, _ = api.call("POST", base, token=token, json_body={"nickname": nickname})
    aid = payload.get("id") if isinstance(payload, dict) else None
    out.update(create_status=st, create=payload, analysis_id=aid)
    if not aid:
        return out
    top = api.call("POST", f"{base}/{aid}/photos", token=token, params={"view_type": "top"},
                   files={"file": ("top.jpg", photo_top or harness.make_photo(seed=1), "image/jpeg")})
    hair = api.call("POST", f"{base}/{aid}/photos", token=token, params={"view_type": "hairline"},
                    files={"file": ("hairline.jpg", photo_hair or harness.make_photo(seed=2), "image/jpeg")})
    out["steps"]["top"] = {"status": top[0], "payload": top[1]}
    out["steps"]["hairline"] = {"status": hair[0], "payload": hair[1]}
    qs = api.call("PUT", f"{base}/{aid}/questionnaire", token=token, json_body=q)
    out["steps"]["questionnaire"] = {"status": qs[0], "payload": qs[1]}
    start = api.call("POST", f"{base}/{aid}/start", token=token)
    out["steps"]["start"] = {"status": start[0], "payload": start[1]}
    deadline = _time.monotonic() + timeout
    snap: dict = {}
    while _time.monotonic() < deadline:
        s2, p2, _ = api.call("GET", f"{base}/{aid}", token=token)
        if s2 == 200 and isinstance(p2, dict):
            snap = p2
            pair = (str(p2.get("state")), int((p2.get("progress") or {}).get("percent", 0) or 0))
            if not out["observed"] or out["observed"][-1] != pair:
                out["observed"].append(pair)
            if pair[0] in flows.TERMINAL_ANALYSIS_STATES:
                break
        _time.sleep(0.5)
    out["snapshot"] = snap
    out["terminal"] = snap.get("state") in flows.TERMINAL_ANALYSIS_STATES
    rep = api.call("GET", f"{base}/{aid}/report", token=token)
    out["report_status"] = rep[0]
    bundle = rep[1] if isinstance(rep[1], dict) else {}
    out["report_bundle"] = bundle
    out["report"] = bundle.get("report") if isinstance(bundle.get("report"), dict) else bundle
    out["content"] = content_of(out["report"])
    out["personal_center"] = bundle.get("personal_center")
    out["projection"] = bundle.get("projection")
    return out


def dumps(obj: Any, limit: int = 700) -> str:
    try:
        return json.dumps(obj, ensure_ascii=False, default=str)[:limit]
    except Exception:  # noqa: BLE001
        return str(obj)[:limit]
