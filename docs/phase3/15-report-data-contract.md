# 15-report-data-contract

🟡 部分完成

本人 GET /api/v1/user-center/analyses/{id}/report。report.id、analysis_id、created_at、version 追踪结果，report.content 下包括 hair_profile、recommendations、vision、sources、ai_trace.agents、cost、degradation_notes。无照片时 vision 与 cross_validation 为 null，不同步到要求数值的个人中心投影，仍可由本人分析列表重读。生产报告禁用演示候选和跨用户反馈。外发前仍需复核 Markdown、链接与内部字段脱敏。
