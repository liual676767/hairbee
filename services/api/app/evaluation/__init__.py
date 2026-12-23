"""发小蜜 HairBee · 第十阶段：独立 AI 评测系统。

- `samples`: 独立于开发测试夹具的评测样本（版本化、可启停，存 `ai_eval_samples`）。
- `runner`: 真实执行评测（全管线 + 确定性组件检查），生成 11 项必测指标并落库 `ai_eval_runs`。
"""
from .samples import BUILTIN_EVAL_SAMPLES, SAMPLE_VERSION, ensure_samples, list_samples
from .runner import EvaluationRunner, REQUIRED_METRICS, TARGETS, compute_target_gaps

__all__ = [
    "BUILTIN_EVAL_SAMPLES",
    "SAMPLE_VERSION",
    "ensure_samples",
    "list_samples",
    "EvaluationRunner",
    "REQUIRED_METRICS",
    "TARGETS",
    "compute_target_gaps",
]
