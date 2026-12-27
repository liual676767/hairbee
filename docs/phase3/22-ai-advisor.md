# 22-ai-advisor

🟡 部分完成

/api/v1/advisor/messages 支持 GET、POST {text}、DELETE。生产须登录，发送前核验敏感授权，模型不可用返回 503。保留最近 20 条，Redis 24 小时滚动过期。DELETE 清除当前历史，未提供多会话索引、持久数据库历史、流式输出与中止生成。未进行真实模型多轮验收。
