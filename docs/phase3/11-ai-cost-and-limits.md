# 11-ai-cost-and-limits

🟡 部分完成

[官方价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)每百万 token 按缓存命中输入、未命中输入、输出三项计。Flash 高峰 0.04、2、8 元，Pro 高峰 0.30、9、27 元，空闲半价。例：Flash 高峰未命中 10,000 输入和 2,000 输出约 0.036 元，不含视觉和向量。项目用 usage 与 AI_PRICING_JSON 估算，Pro 需显式定价，非供应商账单。[官方并发](https://api-docs.deepseek.com/zh-cn/quick_start/rate_limit/)分别 2500、500，超限 429。

生产 AI_MAX_CONCURRENCY 默认 1，AI_DAILY_USER_CALLS 默认 25，生产示例中 AI_DAILY_BUDGET_CNY 为 2 元，未设置时仍按 0 元关闭。文本和图片共用额度，每次 HTTP 尝试预留 0.30 元，最多放行 6 次，剩余 0.20 元不足下一次预留。一次分析可能请求多次。UTC 自然日，Redis 原子预留单次上限，失败不退，重试另计。Redis 不可用或未授权时拒绝请求。若单次实际费用超预留、价格改变或 Redis 丢失，可能超预算，仍需供应商侧限额与对账。
