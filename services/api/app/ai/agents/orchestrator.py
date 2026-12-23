"""OrchestratorAgent：生成个性化多智能体分析计划与风险提示。"""
from __future__ import annotations

from typing import Any

from ..contracts import OrchestratorInput, OrchestratorOutput
from ..gateway import CompletionMeta
from .base import BaseAgent


class OrchestratorAgent(BaseAgent):
    name = "OrchestratorAgent"
    prompt_file = "orchestrator.md"
    prompt_version = "1.0.0"

    async def run(
        self, analysis_id: str, input_data: OrchestratorInput
    ) -> tuple[OrchestratorOutput, CompletionMeta]:
        log_input: dict[str, Any] = input_data.model_dump(mode="json")
        messages = self.build_text_messages(log_input)

        def validate(data: Any) -> OrchestratorOutput:
            return OrchestratorOutput.model_validate(data)

        step = "planning"

        async def call() -> tuple[Any, CompletionMeta]:
            return await self.gateway.complete_text_json(
                messages, validate, self.call_context(analysis_id, step)
            )

        return await self._execute(
            analysis_id=analysis_id,
            step=step,
            log_input=log_input,
            output_cls=OrchestratorOutput,
            call=call,
        )
