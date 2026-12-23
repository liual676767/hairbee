-- 发小蜜 第十一阶段：性能与数据一致性索引（幂等，可重复执行；PostgreSQL 12+）
-- 用法：psql "$DATABASE_URL" -f migrations/phase11_indexes.sql
-- 说明：生产库建议在低峰期执行；大表可将 CREATE INDEX 改为 CREATE INDEX CONCURRENTLY（需在事务外执行）。

-- AI 分析 / 报告 / 调用日志：运营周期报表按 created_at 时间范围查询，恢复与孤儿清理按 state + updated_at 扫描
CREATE INDEX IF NOT EXISTS ix_analyses_created_at ON analyses (created_at);
CREATE INDEX IF NOT EXISTS ix_analyses_state_updated_at ON analyses (state, updated_at);
CREATE INDEX IF NOT EXISTS ix_reports_created_at ON reports (created_at);
CREATE INDEX IF NOT EXISTS ix_ai_calls_created_at ON ai_calls (created_at);
-- 预算护栏：按分析累计费用与调用次数
CREATE INDEX IF NOT EXISTS ix_ai_calls_analysis_status ON ai_calls (analysis_id, status);

-- 用户中心：反馈时间范围统计与待办反馈列表
CREATE INDEX IF NOT EXISTS ix_uc_feedback_created_at ON uc_feedback (created_at);
CREATE INDEX IF NOT EXISTS ix_uc_feedback_status_created ON uc_feedback (status, created_at);

-- 并发安全：每个用户最多一个 active 养护计划（若历史数据已存在重复 active 计划，需先人工归并后再生效）
CREATE UNIQUE INDEX IF NOT EXISTS uq_uc_care_plans_active_user ON uc_care_plans (user_id) WHERE status = 'active';

-- 运营洞察：上架商品按更新时间判断价格陈旧 / 完整度
CREATE INDEX IF NOT EXISTS ix_reco_products_active_updated ON reco_products (updated_at) WHERE is_active = TRUE;

-- 管理台：有效授权统计
CREATE INDEX IF NOT EXISTS ix_user_consents_granted_active ON user_consents (granted) WHERE granted = true AND revoked_at IS NULL;
