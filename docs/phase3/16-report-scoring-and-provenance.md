# 16-report-scoring-and-provenance

🟡 部分完成

无图或整体不可用时不生成个人中心评分。其余沿用 app/integration/report_bridge.py 的 deterministic-projection/v1，六维等权算术平均，具体映射与缺失假设见 derive_metrics 和 projection.assumptions。这是规则投影，不代表医学实测。正式 UI 应隐藏缺证据的值。报告 sources 按板块记录问卷自述、视觉与规则来源，逐句证据、缺失字段抑制及历史趋势仍需完善。
