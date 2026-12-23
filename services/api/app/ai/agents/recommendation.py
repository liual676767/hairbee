"""RecommendationAgent：基于发质档案与 pgvector 检索知识生成护理建议。"""
from __future__ import annotations

from typing import Any

from ..contracts import RecommendationInput, RecommendationOutput
from ..gateway import CompletionMeta
from .base import BaseAgent


class RecommendationAgent(BaseAgent):
    name = "RecommendationAgent"
    prompt_file = "recommendation.md"
    prompt_version = "1.0.0"

    @staticmethod
    def make_validator(input_data: RecommendationInput):
        allowed = {snippet.id for snippet in input_data.knowledge_context}

        def validate(data: Any) -> RecommendationOutput:
            out = RecommendationOutput.model_validate(data)
            if len(set(out.knowledge_used)) != len(out.knowledge_used):
                raise ValueError("knowledge_used 不得重复引用同一知识 id")
            unknown = [kid for kid in out.knowledge_used if kid not in allowed]
            if unknown:
                raise ValueError(f"knowledge_used 引用了未提供的知识 id：{unknown}")
            return out

        return validate

    async def run(
        self, analysis_id: str, input_data: RecommendationInput
    ) -> tuple[RecommendationOutput, CompletionMeta]:
        log_input: dict[str, Any] = input_data.model_dump(mode="json")
        messages = self.build_text_messages(log_input)
        validator = self.make_validator(input_data)
        step = "recommending"

        async def call() -> tuple[Any, CompletionMeta]:
            return await self.gateway.complete_text_json(
                messages, validator, self.call_context(analysis_id, step)
            )

        return await self._execute(
            analysis_id=analysis_id,
            step=step,
            log_input=log_input,
            output_cls=RecommendationOutput,
            call=call,
        )
