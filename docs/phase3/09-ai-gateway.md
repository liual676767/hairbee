# 09-ai-gateway

🟡 部分完成

复用 app.ai.gateway.AIGateway。POST https://api.deepseek.com/chat/completions，Bearer 只从服务端环境读取，传 model、messages、max_tokens、stream=false，文本要求 json_object，解析后再做 Pydantic 与内容校验。空白或坏 JSON 在限制次数内修复，鉴权失败终止，超时和限流退避重试。生产按 HTTP 尝试计预算，日志不留上游错误正文或智能体原始输入输出。

⚪ 待外部配置。未消耗真实供应商额度，需单独验证文本、视觉与 Embedding 的实际模型及响应。参见[官方接口](https://api-docs.deepseek.com/zh-cn/api/create-chat-completion/)和[JSON 约束](https://api-docs.deepseek.com/zh-cn/guides/json_mode/)。
