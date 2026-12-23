"""测试用输入 / 期望输出工厂。"""
from __future__ import annotations

from typing import Any

from app.ai.contracts import (
    ContentInput,
    ContentOutput,
    HairProfileInput,
    HairProfileOutput,
    KnowledgeSnippet,
    OrchestratorInput,
    OrchestratorOutput,
    PhotoEvidence,
    PreferenceSummary,
    RecommendationInput,
    RecommendationOutput,
    VisionInput,
    VisionOutput,
    VisionPhotoInput,
)
from app.ai.knowledge import KNOWLEDGE_DOCS
from app.domain.schemas import Questionnaire
from app.models import Analysis
from tests.ai.stub_provider import (
    _content_output,
    _orchestrator_output,
    _profile_output,
    _recommendation_output,
    _vision_output,
)

DEFAULT_OBSERVATIONS = [("top", 900, 1200), ("hairline", 900, 1200)]


def default_questionnaire(**overrides: Any) -> Questionnaire:
    data: dict[str, Any] = {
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
        "notes": "测试问卷",
    }
    data.update(overrides)
    return Questionnaire.model_validate(data)


def photo_evidences(observations=DEFAULT_OBSERVATIONS) -> list[PhotoEvidence]:
    out: list[PhotoEvidence] = []
    for idx, item in enumerate(observations, start=1):
        view, width, height = item
        out.append(
            PhotoEvidence(
                photo_id=f"photo-{idx}",
                view_type=view,
                width=width,
                height=height,
                local_quality_status="pass",
                local_quality_issues=[],
            )
        )
    return out


def orch_input(q: Questionnaire | None = None, photos: list[PhotoEvidence] | None = None) -> OrchestratorInput:
    return OrchestratorInput(questionnaire=q or default_questionnaire(), photos=photos or photo_evidences())


def plan_obj(q: Questionnaire | None = None) -> OrchestratorOutput:
    q = q or default_questionnaire()
    payload = {"questionnaire": q.model_dump(mode="json"), "photos": [p.model_dump(mode="json") for p in photo_evidences()]}
    return OrchestratorOutput.model_validate(_orchestrator_output(payload))


def vision_input() -> VisionInput:
    return VisionInput(
        plan_focus=["发缝与头皮可见度", "照片质量"],
        photos=[
            VisionPhotoInput(
                photo_id=p.photo_id,
                view_type=p.view_type,
                width=p.width,
                height=p.height,
                local_quality_status=p.local_quality_status,
                local_quality_issues=p.local_quality_issues,
            )
            for p in photo_evidences()
        ],
    )


def vision_obj() -> VisionOutput:
    payload = {"photos": [p.model_dump(mode="json") for p in vision_input().photos]}
    return VisionOutput.model_validate(_vision_output(payload))


def profile_input(q: Questionnaire | None = None) -> HairProfileInput:
    q = q or default_questionnaire()
    return HairProfileInput(questionnaire=q, plan=plan_obj(q), vision=vision_obj())


def profile_obj(q: Questionnaire | None = None) -> HairProfileOutput:
    q = q or default_questionnaire()
    inp = profile_input(q)
    payload = {
        "questionnaire": q.model_dump(mode="json"),
        "vision": inp.vision.model_dump(mode="json"),
        "plan": inp.plan.model_dump(mode="json"),
    }
    return HairProfileOutput.model_validate(_profile_output(payload))


def knowledge_snippets() -> list[KnowledgeSnippet]:
    return [
        KnowledgeSnippet(id=d["id"], title=d["title"], tags=list(d["tags"]), content=d["content"])
        for d in KNOWLEDGE_DOCS[:3]
    ]


def rec_input(q: Questionnaire | None = None) -> RecommendationInput:
    q = q or default_questionnaire()
    return RecommendationInput(
        profile=profile_obj(q),
        plan=plan_obj(q),
        preferences=PreferenceSummary(
            care_goals=q.care_goals,
            routine_preference=q.routine_preference,
            fragrance_preference=q.fragrance_preference,
            special_conditions=q.special_conditions,
        ),
        knowledge_context=knowledge_snippets(),
        vision_summary={"overall_usable": True, "scalp_visibility": "partial"},
    )


def rec_obj(q: Questionnaire | None = None) -> RecommendationOutput:
    q = q or default_questionnaire()
    inp = rec_input(q)
    payload = {
        "knowledge_context": [k.model_dump(mode="json") for k in inp.knowledge_context],
        "preferences": inp.preferences.model_dump(mode="json"),
    }
    return RecommendationOutput.model_validate(_recommendation_output(payload))


def content_input(q: Questionnaire | None = None) -> ContentInput:
    q = q or default_questionnaire()
    return ContentInput(
        profile=profile_obj(q),
        recommendations=rec_obj(q),
        plan=plan_obj(q),
        care_goals=q.care_goals,
        routine_preference=q.routine_preference,
    )


def content_obj() -> ContentOutput:
    return ContentOutput.model_validate(_content_output({}))


def seed_analysis(rt, nickname: str = "agent-test") -> str:
    """为直接调用智能体的单元测试创建满足外键约束的分析行。"""
    with rt.db.session() as session:
        analysis = Analysis(nickname=nickname, state="queued")
        session.add(analysis)
        session.flush()
        return analysis.id


def image_data_urls(ids: list[str] | None = None) -> dict[str, str]:
    ids = ids or ["photo-1", "photo-2"]
    return {pid: "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAX/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAAAAX/xAAUEQEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCdABmX/9k=" for pid in ids}
