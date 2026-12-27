"""HairProfileAgent：融合问卷、视觉观察与调度计划，生成结构化发质档案。"""
from __future__ import annotations

from typing import Any

from ..contracts import HairProfileInput, HairProfileOutput
from ..gateway import CompletionMeta
from .base import BaseAgent


class HairProfileAgent(BaseAgent):
    name = "HairProfileAgent"
    prompt_file = "hair_profile.md"
    prompt_version = "1.0.0"

    @staticmethod
    def make_validator(input_data: HairProfileInput):
        q = input_data.questionnaire
        vision = input_data.vision

        def validate(data: Any) -> HairProfileOutput:
            out = HairProfileOutput.model_validate(data)
            warning = any(w not in ("none", "unknown") for w in q.warning_signs)
            high_volume = q.hair_loss == "over_100" or (
                q.hair_loss == "50_to_100" and q.hair_loss_duration in ("over_1_year",)
            )
            special = any(s not in ("none", "unknown") for s in q.special_conditions)
            must_escalate = warning or high_volume or q.dandruff == "severe" or special
            if must_escalate and not out.professional_advice_needed:
                raise ValueError("存在危险信号 / 严重头屑 / 特殊状况时 professional_advice_needed 必须为 true")
            if warning and out.hair_loss_risk == "low":
                raise ValueError("存在 warning_signs 时 hair_loss_risk 不得为 low")
            if high_volume and out.hair_loss_risk == "low":
                raise ValueError("掉发量高或持续时间长时 hair_loss_risk 不得为 low")
            if vision is None or not vision.overall_usable:
                if not out.information_gaps:
                    raise ValueError("照片整体不可用时 information_gaps 至少填写 1 条局限说明")
                if out.confidence > 0.6:
                    raise ValueError("照片整体不可用时 confidence 不得高于 0.6")
            return out

        return validate

    async def run(
        self, analysis_id: str, input_data: HairProfileInput
    ) -> tuple[HairProfileOutput, CompletionMeta]:
        log_input: dict[str, Any] = input_data.model_dump(mode="json")
        messages = self.build_text_messages(log_input)
        validator = self.make_validator(input_data)
        step = "profile_building"

        async def call() -> tuple[Any, CompletionMeta]:
            return await self.gateway.complete_text_json(
                messages, validator, self.call_context(analysis_id, step)
            )

        return await self._execute(
            analysis_id=analysis_id,
            step=step,
            log_input=log_input,
            output_cls=HairProfileOutput,
            call=call,
        )
