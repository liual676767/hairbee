"""VisionAgent：独立视觉模型适配，输出非诊断性的照片观察。"""
from __future__ import annotations

from typing import Any

from ..contracts import VisionInput, VisionOutput
from ..gateway import CompletionMeta
from .base import BaseAgent


class VisionAgent(BaseAgent):
    name = "VisionAgent"
    prompt_file = "vision.md"
    prompt_version = "1.0.0"

    @staticmethod
    def make_validator(input_data: VisionInput):
        expected_ids = [p.photo_id for p in input_data.photos]

        def validate(data: Any) -> VisionOutput:
            out = VisionOutput.model_validate(data)
            got_ids = [p.photo_id for p in out.photos]
            if sorted(got_ids) != sorted(expected_ids):
                raise ValueError("photos 的 photo_id 必须与输入照片一一对应，不得遗漏或编造")
            for photo in out.photos:
                if photo.quality == "poor" and photo.usable:
                    raise ValueError(f"照片 {photo.photo_id} 的 quality 为 poor 时 usable 必须为 false")
            if out.overall_usable != any(p.usable for p in out.photos):
                raise ValueError("overall_usable 必须等于“至少一张照片 usable=true”")
            return out

        return validate

    async def run(
        self,
        analysis_id: str,
        input_data: VisionInput,
        image_data_urls: dict[str, str],
    ) -> tuple[VisionOutput, CompletionMeta]:
        log_input: dict[str, Any] = input_data.model_dump(mode="json")
        # 不把 Base64 写入日志 / input_json
        content: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": (
                    "请依据系统提示词观察以下头皮 / 头发照片，并只返回符合输出 schema 的 JSON 对象。"
                    "输入元数据 JSON：\n" + self._json_payload(log_input)
                ),
            }
        ]
        for photo in input_data.photos:
            if photo.photo_id not in image_data_urls:
                raise ValueError(f"缺少照片图像数据：{photo.photo_id}")
            content.append({"type": "text", "text": f"照片 photo_id={photo.photo_id}，view_type={photo.view_type}："})
            content.append({"type": "image_url", "image_url": {"url": image_data_urls[photo.photo_id]}})

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": content},
        ]
        validator = self.make_validator(input_data)
        step = "vision_analysis"

        async def call() -> tuple[Any, CompletionMeta]:
            return await self.gateway.complete_vision_json(
                messages, validator, self.call_context(analysis_id, step)
            )

        return await self._execute(
            analysis_id=analysis_id,
            step=step,
            log_input=log_input,
            output_cls=VisionOutput,
            call=call,
        )
