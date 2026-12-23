"""pytest 夹具：一次会话只启动一套「真实 HTTP 栈」（stub provider + 统一后端 + 独立库）。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from . import harness
from .harness import DOCS_DIR, TMP_DIR, Api, Env, Recorder

RESULTS_FILE = DOCS_DIR / "e2e-results.json"


@pytest.fixture(scope="session")
def _env():
    e = Env()
    e.start()
    yield e
    e.stop()


@pytest.fixture(scope="session")
def db(_env):
    return _env.db


@pytest.fixture(scope="session")
def api(_env):
    return _env.api


@pytest.fixture(scope="session")
def http(_env):
    return _env.api


@pytest.fixture(scope="session")
def rec(_env):
    r = Recorder(RESULTS_FILE)
    r.info(
        api_base=_env.api.base_url,
        database=harness.TEST_DB_NAME,
        redis=harness.TEST_REDIS_URL,
        stub_provider="tests.ai.stub_provider_server (TEST ONLY)",
        started=_env.db.scalar("select current_database()"),
        openapi_paths=len(_env.api.client.get("/openapi.json").json().get("paths", {})),
    )
    return r


@pytest.fixture(scope="session")
def state():
    """跨链路共享的会话状态（用户、令牌、报告、商品…），只在同一次运行内有效。"""
    return {}


def pytest_sessionfinish(session, exitstatus):
    try:
        from . import report

        if RESULTS_FILE.exists():
            report.build(RESULTS_FILE, DOCS_DIR)
    except Exception as exc:  # noqa: BLE001
        print(f"[phase8] 报告生成失败: {exc!r}", file=sys.stderr)
