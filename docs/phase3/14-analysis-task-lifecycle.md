# 14-analysis-task-lifecycle

🟡 部分完成

draft → ready → queued → planning → 可选 vision_analysis → profile_building → recommending → content_generating → completed。配置缺失 blocked_config，模型核心失败 failed，检索或内容降级 completed_degraded。展示 state_label，不应把阶段序号换算成精确进度。POST /api/v1/user-center/analyses/{id}/cancel 取消当前单 worker 任务，记录 failed 和 ANALYSIS_CANCELLED；已送达供应商的请求可能计费。再次 POST start 重试。
