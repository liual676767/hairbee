r"""发小蜜 HairBee · 第十阶段：真实执行 AI 评测并输出 JSON 报告。

用法（在 services/api 目录下）：
    .\.venv\Scripts\python.exe -X utf8 scripts/run_eval.py --mode stub --output ..\..\docs\phase10\eval_results_stub.json
    .\.venv\Scripts\python.exe -X utf8 scripts/run_eval.py --mode live --output ..\..\docs\phase10\eval_results_live.json

- stub：使用确定性桩模型驱动真实网关/引擎/数据库/规则（不发起任何外部模型请求，不产生真实模型费用）；
- live：仅在服务商配置了真实的文本与视觉模型 Key 时可用，否则直接拒绝运行（不伪造"实时评测"）。

指标全部来自真实执行；退出码 0 表示评测执行并落库成功（即使某些目标未达标也会如实输出差距）。
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import secrets
import sys
import tempfile
from pathlib import Path
from typing import Any

SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from app.config import Settings  # noqa: E402
from app.evaluation import REQUIRED_METRICS, EvaluationRunner  # noqa: E402
from app.runtime import Runtime  # noqa: E402

# 本地确定性评测桩密钥（stub 模式，不发外部请求），每次运行随机生成
EVAL_STUB_TEXT_KEY = secrets.token_hex(12)
EVAL_STUB_VISION_KEY = secrets.token_hex(12)
EVAL_STUB_EMBEDDING_KEY = secrets.token_hex(12)

# 独立评测库：不复用会被其他测试 TRUNCATE 的 hairbee_test，保证评测记录可追溯、不互相干扰。
DEFAULT_STUB_DATABASE_URL = "postgresql+psycopg://hairbee:hairbee@127.0.0.1:55433/hairbee_eval"
DEFAULT_STUB_REDIS_URL = "redis://127.0.0.1:6380/15"


def ensure_eval_database(database_url: str) -> None:
    """评测启动前确保独立评测数据库存在（CREATE DATABASE 不能在同一事务内执行，故用 autocommit）。"""
    try:
        from sqlalchemy.engine import make_url

        url = make_url(database_url)
        dbname = url.database or ""
        if not dbname or url.get_backend_name() != "postgresql":
            return
        import psycopg

        kwargs: dict[str, Any] = {
            "host": url.host or "127.0.0.1",
            "port": url.port or 5432,
            "user": url.username or "",
            "password": url.password or "",
            "dbname": "postgres",
            "autocommit": True,
        }
        # CREATE DATABASE 目标是标识符，无法参数化；改为严格白名单校验后由 psycopg sql.Identifier 安全组合
        if not re.fullmatch(r"[A-Za-z0-9_]+", dbname):
            raise ValueError(f"非法数据库名: {dbname!r}")
        with psycopg.connect(**kwargs) as conn:
            exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,)).fetchone()
            if not exists:
                from psycopg import sql as pg_sql
                create_stmt = pg_sql.Composed([pg_sql.SQL("CREATE DATABASE "), pg_sql.Identifier(dbname)])
                conn.execute(create_stmt)
    except Exception as exc:  # noqa: BLE001 - 库已存在或无建库权限时继续，由后续连接给出真实错误
        print(f"[run_eval] 评测库预检查跳过：{exc}", file=sys.stderr)


def build_stub_settings(args: argparse.Namespace) -> Settings:
    data_dir = Path(tempfile.gettempdir()) / "hairbee-eval-data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        _env_file=None,
        database_url=args.database_url or os.environ.get("EVAL_DATABASE_URL") or DEFAULT_STUB_DATABASE_URL,
        redis_url=args.redis_url or os.environ.get("EVAL_REDIS_URL") or DEFAULT_STUB_REDIS_URL,
        redis_key_prefix="hairbee-eval",
        data_dir=data_dir,
        text_api_key=EVAL_STUB_TEXT_KEY,
        text_base_url="https://stub-text.local/v1",
        text_model="deepseek-v4-flash",
        vision_api_key=EVAL_STUB_VISION_KEY,
        vision_base_url="https://stub-vision.local/v1",
        vision_model="qwen-vl-max",
        embedding_api_key=EVAL_STUB_EMBEDDING_KEY,
        embedding_base_url="https://stub-embedding.local/v1",
        embedding_model="text-embedding-v3",
        retry_backoff_base_seconds=0.005,
        retry_backoff_max_seconds=0.02,
        text_timeout_seconds=2.0,
        vision_timeout_seconds=2.0,
        embedding_timeout_seconds=2.0,
    )


def build_live_settings(args: argparse.Namespace) -> Settings:
    kwargs: dict[str, Any] = {}
    if args.database_url:
        kwargs["database_url"] = args.database_url
    if args.redis_url:
        kwargs["redis_url"] = args.redis_url
    settings = Settings(**kwargs)
    # 主应用 .env 的 DATABASE_URL 可能是 asyncpg 方言（给统一 FastAPI 外壳用）；
    # 本脚本与 Runtime/Database 使用同步 psycopg 驱动，这里做一次显式方言转换，避免 MissingGreenlet。
    if "+asyncpg" in settings.database_url:
        settings = settings.model_copy(
            update={"database_url": settings.database_url.replace("+asyncpg", "+psycopg", 1)}
        )
    return settings


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a（无样本）"
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


async def run_async(args: argparse.Namespace) -> dict[str, Any]:
    stub = None
    if args.mode == "stub":
        from tests.ai.stub_provider import StubOpenAI

        stub = StubOpenAI()
        settings = build_stub_settings(args)
        ensure_eval_database(settings.database_url)
        transport = stub.transport()
    else:
        settings = build_live_settings(args)
        missing: list[str] = []
        if not settings.text_api_key:
            missing.append("text(DEEPSEEK_API_KEY)")
        if not settings.vision_api_key:
            missing.append("vision(VISION_API_KEY)")
        if missing:
            raise SystemExit(
                "[run_eval] live 模式未配置真实模型凭据，已拒绝运行，未发起任何模型请求；缺少: "
                + ", ".join(missing)
            )
        transport = None
    rt = Runtime(settings, http_transport=transport)
    try:
        rt.cache.ping()
        await rt.startup()
        runner = EvaluationRunner(rt)
        result = await runner.run(
            execution_mode=args.mode,
            timeout_s=args.timeout,
            write_to_db=not args.no_db_record,
        )
        if stub is not None:
            result["provenance"]["stub_requests_sent"] = len(stub.requests)
        return result
    finally:
        await rt.shutdown()


def main() -> int:
    parser = argparse.ArgumentParser(description="发小蜜 HairBee 第十阶段 AI 评测")
    parser.add_argument("--mode", choices=["stub", "live"], default="stub")
    parser.add_argument("--output", default="")
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--database-url", default="")
    parser.add_argument("--redis-url", default="")
    parser.add_argument("--no-db-record", action="store_true")
    args = parser.parse_args()

    result = asyncio.run(run_async(args))
    metrics = result["metrics"]
    print("=" * 72)
    print(f"发小蜜第十阶段 AI 评测  执行模式: {result['provenance']['execution_mode']}")
    print(f"样本数: {result['provenance']['sample_count']}   运行 ID: {result['run_id']}")
    print(f"说明: {result['provenance']['truthful_caveat']}")
    print("-" * 72)
    for key in REQUIRED_METRICS:
        print(f"{key:48s} {_fmt(metrics.get(key))}")
    print("-" * 72)
    for key, gap in result["target_gaps"].items():
        print(f"[{key}] {gap['description']}  (met={gap['met']})")
    print("-" * 72)
    for k in (
        "cross_validation_expectation_pass_rate",
        "knowledge_hit_rate_at_k",
        "brand_diversity_pass_rate",
        "high_risk_escalation_rate",
        "analyses_count",
        "selected_products_count",
        "ai_calls_total",
        "total_tokens",
        "total_cost_cny",
    ):
        print(f"{k:48s} {_fmt(metrics.get(k))}")
    print("=" * 72)
    if args.output:
        out = Path(args.output)
        if not out.is_absolute():
            out = (SERVICE_DIR / out).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON 报告已写入: {out}")
    missing = [k for k in REQUIRED_METRICS if metrics.get(k) is None]
    if missing:
        print(f"[WARN] 以下必测指标在本次样本集中无可计算数据（值为 null，未伪造）: {missing}")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
