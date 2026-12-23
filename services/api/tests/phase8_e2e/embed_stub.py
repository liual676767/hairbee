"""全链路联调专用：OpenAI 兼容的 1024 维确定性 embedding 测试桩（仅测试使用）。

说明：tests.ai.stub_provider_server 的 embedding 是 12 维（阶段三检索表设计）；
推荐引擎 pgvector 列固定 1024 维（对应 text-embedding-v3）。联调里用本桩模拟
一个真实的 1024 维 Embedding 服务，向量按文本内容确定性生成并做 L2 归一化，
使推荐引擎可以走 openai_compatible + 向量召回的真实 HTTP 路径。
"""
from __future__ import annotations

import hashlib
import math
import random

from fastapi import FastAPI, Request

app = FastAPI(title="HairBee phase8 embedding test double (TEST ONLY)")

DIM = 1024
_CACHE: dict[str, list[float]] = {}


def embed(text: str) -> list[float]:
    cached = _CACHE.get(text)
    if cached is not None:
        return cached
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest, "big"))
    values = [rng.gauss(0.0, 1.0) for _ in range(DIM)]
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    vec = [v / norm for v in values]
    _CACHE[text] = vec
    return vec


@app.post("/v1/embeddings")
async def embeddings(request: Request) -> dict:
    body = await request.json()
    raw = body.get("input", "")
    if isinstance(raw, str):
        texts = [raw]
    elif isinstance(raw, list):
        texts = [t if isinstance(t, str) else str(t) for t in raw]
    else:
        texts = [str(raw)]
    data = [{"object": "embedding", "index": i, "embedding": embed(t)} for i, t in enumerate(texts)]
    tokens = sum(max(1, len(t) // 2) for t in texts)
    return {"object": "list", "data": data, "model": body.get("model") or "text-embedding-v3",
            "usage": {"prompt_tokens": tokens, "total_tokens": tokens}}


@app.get("/health")
async def health() -> dict:
    return {"ok": True, "dim": DIM}
