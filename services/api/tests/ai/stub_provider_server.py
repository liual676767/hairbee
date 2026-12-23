"""将 StubOpenAI 包装成独立 HTTP 服务，仅用于接口联调 / 真实 HTTP 端到端测试。

明确声明：这是测试桩服务，模拟 OpenAI 兼容协议；不代表任何真实模型，
生产环境禁止把 API 地址指向本服务。
"""
from __future__ import annotations

import os

import httpx
from fastapi import FastAPI, Request, Response

from tests.ai.stub_provider import StubOpenAI

app = FastAPI(title="HairBee Stub OpenAI-compatible provider (TEST ONLY)")
stub = StubOpenAI()
_initial_delay = float(os.environ.get("STUB_DELAY_SECONDS", "0") or 0)
if _initial_delay > 0:
    stub.sleep_seconds["deepseek-v4-flash"] = _initial_delay
    stub.sleep_seconds["qwen-vl-max"] = _initial_delay


@app.post("/__stub__/config")
async def configure(request: Request) -> dict:
    """测试辅助：设置每次文本 / 视觉桩调用的延迟（秒），便于观察前端真实进度。"""
    body = await request.json()
    delay = float(body.get("delay_seconds", 0) or 0)
    stub.sleep_seconds["deepseek-v4-flash"] = delay
    stub.sleep_seconds["qwen-vl-max"] = delay
    return {"delay_seconds": delay}


@app.post("/v1/{path:path}")
async def proxy(path: str, request: Request) -> Response:
    body = await request.body()
    req = httpx.Request(
        method="POST",
        url=f"http://stub.local/v1/{path}",
        headers={"authorization": request.headers.get("authorization", "")},
        content=body,
    )
    resp = await stub.handler(req)
    return Response(content=resp.content, status_code=resp.status_code, media_type="application/json")


@app.get("/__stub__/requests")
async def requests_log() -> dict:
    return {"count": len(stub.requests), "requests": stub.requests}
