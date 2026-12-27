"""Offline checks for the production Flash template."""
import asyncio
import json
import os
from pathlib import Path

import httpx
import pytest
from dotenv import dotenv_values

from app.ai.gateway import AIGateway
from app.config import Settings


@pytest.fixture
def config(monkeypatch):
    prefixes = ("DEEPSEEK_", "VISION_", "AI_", "EMBEDDING_")
    for name in list(os.environ):
        if name.upper().startswith(prefixes):
            monkeypatch.delenv(name)
    values = dotenv_values(Path(__file__).resolve().parents[3] / ".env.production.example", interpolate=False)
    assert values["AI_DAILY_BUDGET_CNY"] == "2"
    assert values["DEEPSEEK_API_KEY"] == values["VISION_API_KEY"] == ""
    return {k: v for k, v in values.items() if k.startswith(("DEEPSEEK_", "VISION_"))}


def test_no_implicit_vision_access(config):
    config["DEEPSEEK_API_KEY"] = "offline-text"
    gateway = AIGateway(Settings(_env_file=None, APP_ENV="production", **config))
    assert gateway.is_available("text")
    assert not gateway.is_available("vision")
    assert not gateway.ready


@pytest.mark.parametrize("url", [
    "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "https://api.deepseek.com.invalid",
    "http://api.deepseek.com",
])
def test_reject_mismatched_provider(config, url):
    config.update(VISION_API_KEY="offline-vision", VISION_BASE_URL=url)
    with pytest.raises(ValueError, match="official production"):
        AIGateway(Settings(_env_file=None, APP_ENV="production", **config))


def test_model_switch_checks_destination(config):
    config.update(VISION_API_KEY="offline-vision", VISION_BASE_URL="https://example.invalid", VISION_MODEL="legacy")
    gateway = AIGateway(Settings(_env_file=None, APP_ENV="production", **config))
    with pytest.raises(ValueError, match="official production"):
        gateway.apply_model_override("vision", "vision", "deepseek-flash")
    assert gateway.configured_endpoints("vision")[0].model == "legacy"


def test_flash_request_shapes(config):
    config.update(DEEPSEEK_API_KEY="offline-text", VISION_API_KEY="offline-vision")
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    settings = Settings(_env_file=None, APP_ENV="test", **config)
    gateway = AIGateway(settings, transport=httpx.MockTransport(respond))
    text = [{"role": "user", "content": "Return JSON"}]
    image = {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}}
    asyncio.run(gateway.complete_text_json(text, dict))
    asyncio.run(gateway.complete_vision_json([{"role": "user", "content": [image]}], dict))
    assert len(requests) == 2
    for request, kind in zip(requests, ("text", "vision")):
        assert str(request.url) == "https://api.deepseek.com/chat/completions"
        assert request.headers["authorization"] == f"Bearer offline-{kind}"
        payload = json.loads(request.content)
        assert payload["model"] == "deepseek-flash"
        assert payload["thinking"] == {"type": "disabled"}
    assert json.loads(requests[1].content)["messages"][0]["content"] == [image]
