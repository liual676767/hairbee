"""Pytest 公共夹具：真实 PostgreSQL（测试库）+ 真实 Redis（测试 DB）+ 可编程模型桩。"""
from __future__ import annotations

import io
import os
import random
from typing import Any, Callable

import httpx
import pytest
import redis as redis_lib
from PIL import Image, ImageDraw, ImageFilter
from sqlalchemy import create_engine, text

from app.config import Settings
from app.db import Database
from app.models import Base
from app.runtime import Runtime
from tests.ai.stub_provider import StubOpenAI

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://hairbee:hairbee@127.0.0.1:55433/hairbee_test"
)
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://127.0.0.1:6380/15")


def _assert_safe_test_db(url: str) -> None:
    db_name = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not db_name.endswith("_test"):
        raise RuntimeError(f"拒绝在非测试数据库上运行测试：{db_name}（库名必须以 _test 结尾）")


@pytest.fixture(scope="session", autouse=True)
def _schema():
    # Register the shared UC metadata before create_all, not halfway through the suite.
    import app.user_center.models  # noqa: F401
    _assert_safe_test_db(TEST_DATABASE_URL)
    settings = Settings(
        _env_file=None,
        database_url=TEST_DATABASE_URL,
        redis_url=TEST_REDIS_URL,
        data_dir=os.path.join(os.environ.get("TEMP", "."), "hairbee_test_schema_data"),
    )
    db = Database(settings)
    db.init_schema()
    yield
    db.dispose()


@pytest.fixture(autouse=True)
def _clean_state(_schema):
    engine = create_engine(TEST_DATABASE_URL, future=True)
    table_names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))
    engine.dispose()
    client = redis_lib.Redis.from_url(TEST_REDIS_URL, decode_responses=True, protocol=2)
    client.flushdb()
    client.close()
    yield


@pytest.fixture
def settings_factory(tmp_path):
    def _make(**overrides: Any) -> Settings:
        data: dict[str, Any] = dict(
            _env_file=None,
            database_url=TEST_DATABASE_URL,
            redis_url=TEST_REDIS_URL,
            redis_key_prefix="hairbee-test",
            data_dir=tmp_path / "data",
            retry_backoff_base_seconds=0.005,
            retry_backoff_max_seconds=0.02,
            text_timeout_seconds=1.0,
            vision_timeout_seconds=1.0,
            embedding_timeout_seconds=1.0,
            text_max_retries=2,
            vision_max_retries=1,
            embedding_max_retries=1,
            validation_max_retries=1,
        )
        data.update(overrides)
        return Settings(**data)

    return _make


@pytest.fixture
def configured_settings(settings_factory):
    """指向本地桩服务的“已配置”设置。"""
    return settings_factory(
        text_api_key="test-text-key",
        text_base_url="https://stub-text.local/v1",
        text_model="deepseek-v4-flash",
        vision_api_key="test-vision-key",
        vision_base_url="https://stub-vision.local/v1",
        vision_model="qwen-vl-max",
        embedding_api_key="test-embedding-key",
        embedding_base_url="https://stub-embedding.local/v1",
        embedding_model="text-embedding-v3",
    )


@pytest.fixture
def stub() -> StubOpenAI:
    return StubOpenAI()


@pytest.fixture
async def runtime_factory(settings_factory):
    created: list[Runtime] = []

    def _make(settings: Settings | None = None, stub: StubOpenAI | None = None, transport=None) -> Runtime:
        cfg = settings or settings_factory()
        rt = Runtime(cfg, http_transport=transport or (stub.transport() if stub else None))
        rt.cache.ping()
        created.append(rt)
        return rt

    yield _make
    for rt in created:
        await rt.shutdown()


@pytest.fixture
async def runtime(configured_settings, stub, runtime_factory) -> Runtime:
    return runtime_factory(configured_settings, stub)


@pytest.fixture
def questionnaire_payload() -> dict[str, Any]:
    return {
        "age_range": "18_24",
        "gender": "female",
        "hair_type": "straight_fine",
        "scalp_oiliness": "oily",
        "wash_frequency": "every_other_day",
        "dandruff": "mild",
        "scalp_itching": "occasional",
        "scalp_sensitivity": "mild",
        "hair_loss": "under_50",
        "hair_loss_duration": "none",
        "thinning_areas": ["none"],
        "chemical_treatment": ["dye"],
        "warning_signs": ["none"],
        "sleep_hours": "6_to_7",
        "stress_level": "moderate",
        "diet_pattern": "irregular",
        "care_goals": ["oil_control", "volume"],
        "routine_preference": "moderate",
        "fragrance_preference": "fragrance_free",
        "special_conditions": ["none"],
        "notes": "最近熬夜较多，希望改善发根扁塌。",
    }


@pytest.fixture
def make_questionnaire(questionnaire_payload):
    def _make(**overrides: Any) -> dict[str, Any]:
        data = dict(questionnaire_payload)
        data.update(overrides)
        return data

    return _make


def make_photo_bytes(
    *,
    seed: int = 1,
    size: tuple[int, int] = (900, 1200),
    blur: float = 0.0,
    dark: bool = False,
    fmt: str = "JPEG",
) -> bytes:
    """生成带大量发丝边缘纹理的合成照片，用于测试本地质量检查（不是真实用户照片）。"""
    rng = random.Random(seed)
    w, h = size
    bg = (18, 14, 12) if dark else (212, 182, 158)
    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    if not dark:
        draw.ellipse((w * 0.14, h * 0.18, w * 0.86, h * 0.82), fill=(236, 210, 190))
        draw.ellipse((w * 0.30, h * 0.40, w * 0.70, h * 0.60), fill=(224, 193, 172))
    line_color = (30, 22, 18) if not dark else (8, 7, 7)
    for i in range(520):
        x0 = rng.uniform(-0.1 * w, 1.1 * w)
        y0 = rng.uniform(-0.05 * h, 1.05 * h)
        length = rng.uniform(0.08 * h, 0.45 * h)
        angle = rng.uniform(-0.7, 0.7) + (0.0 if rng.random() < 0.5 else 1.57)
        x1 = x0 + length * __import__("math").cos(angle)
        y1 = y0 + length * __import__("math").sin(angle)
        draw.line((x0, y0, x1, y1), fill=line_color, width=rng.choice([2, 2, 3, 4]))
    for _ in range(180):
        cx = rng.uniform(0, w)
        cy = rng.uniform(0, h)
        r = rng.uniform(1.5, 4.5)
        c = rng.choice([(245, 232, 220), (80, 55, 40), (190, 150, 120)]) if not dark else (30, 26, 24)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=c)
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur))
    out = io.BytesIO()
    img.save(out, format=fmt)
    return out.getvalue()


@pytest.fixture
def photo_bytes() -> Callable[..., bytes]:
    return make_photo_bytes
