"""ContentAgent：把档案与建议转化为可执行的 7 日养护内容。"""
from __future__ import annotations

from typing import Any

from ..contracts import ContentInput, ContentOutput
from ..gateway import CompletionMeta
from .base import BaseAgent


class ContentAgent(BaseAgent):
    name = "ContentAgent"
    prompt_file = "content.md"
    prompt_version = "1.0.0"

    async def run(self, analysis_id: str, input_data: ContentInput) -> tuple[ContentOutput, CompletionMeta]:
        log_input: dict[str, Any] = input_data.model_dump(mode="json")
        messages = self.build_text_messages(log_input)

        def validate(data: Any) -> ContentOutput:
            return ContentOutput.model_validate(data)

        step = "content_generating"

        async def call() -> tuple[Any, CompletionMeta]:
            return await self.gateway.complete_text_json(
                messages, validate, self.call_context(analysis_id, step)
            )

        return await self._execute(
            analysis_id=analysis_id,
            step=step,
            log_input=log_input,
            output_cls=ContentOutput,
            call=call,
        )
