# 10-model-capability-matrix

⚪ 待外部配置

[官方模型目录](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)列出 deepseek-flash（V4.1-Flash-1214，可理解图片）和 deepseek-v4-pro（不可接收图片），上下文 1M，最大输出 384K，支持 JSON 与流式。项目将 DEEPSEEK_MODEL 和 VISION_MODEL 分开选择。即使文本端配置 Flash，也不自动向其发送照片。仅独立 VISION 配置且执行成功才记录图像观察。向量检索另配 EMBEDDING，缺失时报告说明关键词降级。实际服务端模型权限未验。
