"""Phase 3 policy and live local database tests. No external providers."""
import pytest
from app.ai.production_policy import validate_claims, reserve
from app.ai.errors import AIBudgetExceededError, AIRateLimitError
from app.ai.gateway import CallContext, Endpoint
from app.domain.schemas import Questionnaire
from tests.ai.test_e2e_api import make_client


def test_claims():
    with pytest.raises(ValueError):
        validate_claims({"summary": "照片显示头皮偏干"}, text_only=True)
    with pytest.raises(ValueError):
        validate_claims({"summary": "头皮含水率为50%"})


def test_quota(monkeypatch, configured_settings):
    import redis
    monkeypatch.setattr("app.integration.ai_access.assert_sensitive_consent", lambda user_id: None)
    monkeypatch.setenv("AI_DAILY_BUDGET_CNY", "0")
    settings = configured_settings
    client = redis.Redis.from_url(settings.redis_url)
    ep = Endpoint("text", "deepseek", "deepseek-flash", "https://api.deepseek.com", "")
    ctx = CallContext(user_id="a")
    with pytest.raises(AIBudgetExceededError):
        reserve(settings, client, ctx, ep)
    monkeypatch.setenv("AI_DAILY_BUDGET_CNY", "0.60")
    monkeypatch.setenv("AI_DAILY_USER_CALLS", "1")
    reserve(settings, client, ctx, ep)
    with pytest.raises(AIRateLimitError):
        reserve(settings, client, ctx, ep)
    reserve(settings, client, CallContext(user_id="b"), ep)
    with pytest.raises(AIBudgetExceededError):
        reserve(settings, client, CallContext(user_id="c"), ep)
    client.close()


def test_questionnaire_only_no_key(settings_factory, stub, questionnaire_payload):
    settings = settings_factory(min_photos=0, required_photo_views="", text_api_key="", vision_api_key="")
    with make_client(settings, stub) as client:
        path = "/api/v1/analyses/" + client.post("/api/v1/analyses", json={}).json()["id"]
        q = {**questionnaire_payload, "hair_type": "unknown", "warning_signs": ["unknown"]}
        assert Questionnaire.model_validate(q).hair_type == "unknown"
        assert client.put(path + "/questionnaire", json=q).json()["state"] == "ready"
        snap = client.post(path + "/start").json()
        assert snap["state"] == "blocked_config"
        assert snap["missing_services"] == ["text"]


def test_single_photo_and_delete(settings_factory, stub, questionnaire_payload, photo_bytes):
    settings = settings_factory(min_photos=0, required_photo_views="", text_api_key="", vision_api_key="")
    with make_client(settings, stub) as client:
        path = "/api/v1/analyses/" + client.post("/api/v1/analyses", json={}).json()["id"]
        reply = client.post(path + "/photos?view_type=side", files={"file": ("photo.jpg", photo_bytes(seed=2), "image/jpeg")})
        photo = reply.json()["photos"][0]
        assert photo["quality_passed"]
        assert client.put(path + "/questionnaire", json=questionnaire_payload).json()["state"] == "ready"
        assert "vision" in client.post(path + "/start").json()["missing_services"]
        from app.services.analysis_service import delete_photo
        snapshot = delete_photo(client.app.state.runtime, path.split("/")[-1], photo["id"], owner_verified=True)
        assert snapshot["photos"] == []
