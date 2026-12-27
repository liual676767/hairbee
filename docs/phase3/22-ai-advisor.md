# 22-ai-advisor

🟡 部分完成

/api/v1/advisor/messages 支持 GET、POST {text}、DELETE。生产须登录，发送前核验敏感授权，模型不可用返回 503。RC2 生产模式按用户和 X-Advisor-Session 双键存于 uc_advisor_sessions，每会话保留最近 20 条成功交流消息。GET /api/v1/advisor/sessions 每页 20 个会话，仅返回编号、时间、条数。切换时按编号重新读取。写入前复查授权并拒绝不一致的历史快照。支持按当前会话删除、个人导出和注销级联清理。既有 Redis 对话没有自动迁移。开发模式保留原 Redis 行为。已使用测试消息验证数据库隔离与删除，未调用供应商。仍未完成真实流式输出与中止生成。
