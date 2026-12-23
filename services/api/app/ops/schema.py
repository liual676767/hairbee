"""Idempotent schema + seed for the Phase-7 operations control plane.

Only additive CREATE TABLE IF NOT EXISTS / INSERT ... ON CONFLICT DO NOTHING.
Existing Phase 1–6 tables and rows are never dropped or rewritten here.
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.recommendation.constants import DEFAULT_WEIGHTS

DDL: list[str] = [
    """
    CREATE TABLE IF NOT EXISTS ops_model_configs (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        model_key varchar(100) NOT NULL UNIQUE,
        display_name varchar(160) NOT NULL,
        provider varchar(80) NOT NULL,
        model_name varchar(120) NOT NULL,
        modality varchar(24) NOT NULL DEFAULT 'text',
        input_price_per_million numeric(14,6) NOT NULL DEFAULT 0,
        output_price_per_million numeric(14,6) NOT NULL DEFAULT 0,
        image_price_per_call numeric(14,6) NOT NULL DEFAULT 0,
        embedding_price_per_million numeric(14,6) NOT NULL DEFAULT 0,
        currency varchar(8) NOT NULL DEFAULT 'CNY',
        is_default boolean NOT NULL DEFAULT false,
        enabled boolean NOT NULL DEFAULT true,
        price_source varchar(24) NOT NULL DEFAULT 'estimated',
        is_estimated boolean NOT NULL DEFAULT true,
        notes text NOT NULL DEFAULT '',
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_agent_configs (
        agent_key varchar(80) PRIMARY KEY,
        display_name varchar(120) NOT NULL,
        description text NOT NULL DEFAULT '',
        role text NOT NULL DEFAULT '',
        enabled boolean NOT NULL DEFAULT true,
        model_key varchar(100) NOT NULL DEFAULT '',
        prompt_override text NOT NULL DEFAULT '',
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_reco_configs (
        id integer PRIMARY KEY,
        rule_version varchar(80) NOT NULL,
        weights jsonb NOT NULL,
        diversity jsonb NOT NULL DEFAULT '{}'::jsonb,
        updated_by varchar(120) NOT NULL DEFAULT 'system',
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_questionnaire_versions (
        id bigserial PRIMARY KEY,
        version_tag varchar(80) NOT NULL UNIQUE,
        title varchar(200) NOT NULL,
        description text NOT NULL DEFAULT '',
        fields jsonb NOT NULL DEFAULT '[]'::jsonb,
        status varchar(24) NOT NULL DEFAULT 'draft',
        is_current boolean NOT NULL DEFAULT false,
        created_by varchar(120) NOT NULL DEFAULT 'system',
        created_at timestamptz NOT NULL DEFAULT now(),
        published_at timestamptz
    )
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS uq_ops_questionnaire_current
    ON ops_questionnaire_versions ((is_current)) WHERE is_current = TRUE
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_analysis_questionnaire_links (
        analysis_id varchar(64) PRIMARY KEY,
        template_id bigint NOT NULL REFERENCES ops_questionnaire_versions(id),
        version_tag varchar(80) NOT NULL,
        submitted_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
        created_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_settings (
        key varchar(100) PRIMARY KEY,
        value jsonb NOT NULL,
        description varchar(300) NOT NULL DEFAULT '',
        updated_by varchar(120) NOT NULL DEFAULT 'system',
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_brands (
        id bigserial PRIMARY KEY,
        name varchar(160) NOT NULL,
        code varchar(80) NOT NULL UNIQUE,
        logo_url text NOT NULL DEFAULT '',
        description text NOT NULL DEFAULT '',
        status varchar(24) NOT NULL DEFAULT 'active',
        sort_order integer NOT NULL DEFAULT 0,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_ingredients (
        id bigserial PRIMARY KEY,
        inci_name varchar(200) NOT NULL UNIQUE,
        display_name varchar(200) NOT NULL DEFAULT '',
        canonical_group varchar(100) NOT NULL DEFAULT '',
        functions jsonb NOT NULL DEFAULT '[]'::jsonb,
        safety_flags jsonb NOT NULL DEFAULT '[]'::jsonb,
        description text NOT NULL DEFAULT '',
        risk_level varchar(24) NOT NULL DEFAULT 'unknown',
        status varchar(24) NOT NULL DEFAULT 'active',
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_business_partners (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        name varchar(200) NOT NULL,
        partner_type varchar(60) NOT NULL DEFAULT 'other',
        contact_name varchar(80) NOT NULL DEFAULT '',
        contact_phone varchar(80) NOT NULL DEFAULT '',
        status varchar(24) NOT NULL DEFAULT 'lead',
        stage varchar(80) NOT NULL DEFAULT '',
        note text NOT NULL DEFAULT '',
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_content_items (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        title varchar(240) NOT NULL,
        content_type varchar(40) NOT NULL DEFAULT 'article',
        channel varchar(40) NOT NULL DEFAULT 'community',
        summary text NOT NULL DEFAULT '',
        body text NOT NULL DEFAULT '',
        status varchar(24) NOT NULL DEFAULT 'draft',
        source varchar(40) NOT NULL DEFAULT 'manual',
        created_by varchar(120) NOT NULL DEFAULT 'system',
        reviewed_by varchar(120) NOT NULL DEFAULT '',
        review_note text NOT NULL DEFAULT '',
        scheduled_at timestamptz,
        published_at timestamptz,
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ops_assistant_reports (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        report_type varchar(60) NOT NULL,
        title varchar(240) NOT NULL,
        summary text NOT NULL DEFAULT '',
        sections jsonb NOT NULL DEFAULT '[]'::jsonb,
        metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
        status varchar(24) NOT NULL DEFAULT 'pending_review',
        generation_mode varchar(80) NOT NULL DEFAULT 'database_rules',
        model_key varchar(100) NOT NULL DEFAULT '',
        data_as_of timestamptz NOT NULL DEFAULT now(),
        created_by varchar(120) NOT NULL DEFAULT 'system',
        reviewed_by varchar(120) NOT NULL DEFAULT '',
        reviewed_at timestamptz,
        review_note text NOT NULL DEFAULT '',
        created_at timestamptz NOT NULL DEFAULT now(),
        updated_at timestamptz NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ops_assistant_reports_type_time ON ops_assistant_reports (report_type, created_at DESC)",
]


QUESTION_FIELDS: list[dict[str, Any]] = [
    {"key": "age_range", "label": "年龄区间", "type": "single", "enabled": True, "required": True},
    {"key": "gender", "label": "性别", "type": "single", "enabled": True, "required": True},
    {"key": "hair_type", "label": "发质类型", "type": "single", "enabled": True, "required": True},
    {"key": "scalp_oiliness", "label": "头皮出油程度", "type": "single", "enabled": True, "required": True},
    {"key": "wash_frequency", "label": "洗头频率", "type": "single", "enabled": True, "required": True},
    {"key": "dandruff", "label": "头屑程度", "type": "single", "enabled": True, "required": True},
    {"key": "scalp_itching", "label": "头皮瘙痒", "type": "single", "enabled": True, "required": True},
    {"key": "scalp_sensitivity", "label": "头皮敏感度", "type": "single", "enabled": True, "required": True},
    {"key": "hair_loss", "label": "掉发量", "type": "single", "enabled": True, "required": True},
    {"key": "hair_loss_duration", "label": "掉发持续时间", "type": "single", "enabled": True, "required": True},
    {"key": "thinning_areas", "label": "稀疏部位", "type": "multi", "enabled": True, "required": True},
    {"key": "chemical_treatment", "label": "化学处理史", "type": "multi", "enabled": True, "required": True},
    {"key": "warning_signs", "label": "警示信号", "type": "multi", "enabled": True, "required": True},
    {"key": "sleep_hours", "label": "睡眠时长", "type": "single", "enabled": True, "required": True},
    {"key": "stress_level", "label": "压力水平", "type": "single", "enabled": True, "required": True},
    {"key": "diet_pattern", "label": "饮食习惯", "type": "single", "enabled": True, "required": True},
    {"key": "care_goals", "label": "养护目标", "type": "multi", "enabled": True, "required": True},
    {"key": "routine_preference", "label": "护理偏好", "type": "single", "enabled": True, "required": True},
    {"key": "fragrance_preference", "label": "香型偏好", "type": "single", "enabled": True, "required": True},
    {"key": "special_conditions", "label": "特殊情况", "type": "multi", "enabled": True, "required": True},
    {"key": "notes", "label": "补充说明", "type": "textarea", "enabled": True, "required": False},
]

AGENT_SEEDS = [
    ("OrchestratorAgent", "任务编排智能体", "显式状态机调度五个专业角色，记录每次执行与降级原因。", "workflow"),
    ("VisionAgent", "视觉特征智能体", "调用独立视觉模型提取头皮与发丝视觉特征，低置信度不猜测。", "perception"),
    ("HairProfileAgent", "问卷画像智能体", "将问卷答案提取为结构化用户诉求与约束标签。", "profiling"),
    ("RecommendationAgent", "商品解释智能体", "只基于真实候选商品解释匹配点，不新增或改写商品、价格与链接。", "recommendation"),
    ("ContentAgent", "洗护方案智能体", "基于知识证据输出洗护方案，并经过合规规则审核。", "content"),
]

MODEL_SEEDS = [
    ("deepseek-v4-flash", "DeepSeek V4 Flash", "deepseek", "deepseek-v4-flash", "text", 2.0, 8.0, 0.0, 0.0, True, True, "内置参考单价，仅用于估算；以厂商实际账单为准"),
    ("deepseek-chat", "DeepSeek Chat", "deepseek", "deepseek-chat", "text", 2.0, 8.0, 0.0, 0.0, False, True, "内置参考单价，仅用于估算"),
    ("qwen-vl-max", "通义千问 VL Max", "dashscope", "qwen-vl-max", "vision", 3.0, 9.0, 0.0, 0.0, False, True, "视觉调用按 Token 估算；图片处理费可在此补充"),
    ("text-embedding-v3", "text-embedding-v3", "dashscope", "text-embedding-v3", "embedding", 0.0, 0.0, 0.0, 0.5, False, True, "向量化参考单价，仅用于估算"),
]

SETTING_SEEDS = [
    ("ai_monthly_budget_cny", 500, "每月 AI 预算（元，估算口径）"),
    ("ai_daily_budget_cny", 50, "每日 AI 预算（元，估算口径）"),
    ("product_price_stale_days", 90, "商品价格超过多少天视为过期"),
    ("product_completeness_threshold", 80, "商品信息完整度达标阈值（0-100）"),
    ("price_check_brands", 0, "价格巡检覆盖品牌数，0 表示全部品牌"),
]


def _j(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def ensure_ops_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        for stmt in DDL:
            conn.execute(text(stmt))
        for key, name, provider, model, modality, inp, outp, img, emb, is_default, is_est, notes in MODEL_SEEDS:
            conn.execute(
                text(
                    "INSERT INTO ops_model_configs "
                    "(model_key, display_name, provider, model_name, modality, input_price_per_million, "
                    " output_price_per_million, image_price_per_call, embedding_price_per_million, "
                    " is_default, is_estimated, price_source, notes) "
                    "VALUES (:k,:dn,:p,:m,:mod,:i,:o,:img,:emb,:d,:e,'estimated',:n) "
                    "ON CONFLICT (model_key) DO NOTHING"
                ),
                {"k": key, "dn": name, "p": provider, "m": model, "mod": modality, "i": inp, "o": outp, "img": img, "emb": emb, "d": is_default, "e": is_est, "n": notes},
            )
        for key, name, desc, role in AGENT_SEEDS:
            conn.execute(
                text(
                    "INSERT INTO ops_agent_configs (agent_key, display_name, description, role) "
                    "VALUES (:k,:n,:d,:r) ON CONFLICT (agent_key) DO NOTHING"
                ),
                {"k": key, "n": name, "d": desc, "r": role},
            )
        conn.execute(
            text(
                "INSERT INTO ops_reco_configs (id, rule_version, weights, diversity, updated_by) "
                "VALUES (1, 'reco-rules-v1', CAST(:w AS jsonb), CAST(:d AS jsonb), 'system') "
                "ON CONFLICT (id) DO NOTHING"
            ),
            {"w": _j(DEFAULT_WEIGHTS), "d": _j({"max_per_brand": 1, "max_per_category": 2, "similarity_threshold": 0.85})},
        )
        for key, value, desc in SETTING_SEEDS:
            conn.execute(
                text(
                    "INSERT INTO ops_settings (key, value, description, updated_by) VALUES (:k, CAST(:v AS jsonb), :d, 'system') "
                    "ON CONFLICT (key) DO NOTHING"
                ),
                {"k": key, "v": _j(value), "d": desc},
            )
        has_current = conn.execute(text("SELECT 1 FROM ops_questionnaire_versions WHERE is_current = TRUE LIMIT 1")).first()
        if not has_current:
            max_id = conn.execute(text("SELECT COALESCE(MAX(id), 0) FROM ops_questionnaire_versions")).scalar_one()
            tag = f"v{int(max_id) + 1}"
            conn.execute(
                text(
                    "INSERT INTO ops_questionnaire_versions (version_tag, title, description, fields, status, is_current, created_by, published_at) "
                    "VALUES (:t, :title, :desc, CAST(:fields AS jsonb), 'published', TRUE, 'system', now()) ON CONFLICT (version_tag) DO NOTHING"
                ),
                {"t": tag, "title": "发质检测问卷", "desc": "Phase 7 版本化问卷基线；新提交会记录当前版本。", "fields": _j(QUESTION_FIELDS)},
            )
        # Foundation-only test databases may not install the recommendation
        # tables.  Brand/ingredient backfill is best-effort and must not break
        # startup of the unified app in that layout.
        if conn.execute(text("SELECT to_regclass('public.reco_products')")).scalar():
            conn.execute(
                text(
                    "INSERT INTO ops_brands (name, code, description) "
                    "SELECT DISTINCT ON (brand_code) brand, brand_code, '由现有商品品牌自动归集' FROM reco_products "
                    "WHERE brand_code IS NOT NULL AND brand_code <> '' ORDER BY brand_code, name "
                    "ON CONFLICT (code) DO NOTHING"
                )
            )
        if conn.execute(text("SELECT to_regclass('public.reco_product_ingredients')")).scalar():
            conn.execute(
                text(
                    "INSERT INTO ops_ingredients (inci_name, display_name, canonical_group, functions, safety_flags) "
                    "SELECT DISTINCT ON (inci_name) inci_name, COALESCE(NULLIF(display_name,''), inci_name), COALESCE(canonical_group, ''), "
                    "COALESCE(functions, '[]'::jsonb), COALESCE(safety_flags, '[]'::jsonb) "
                    "FROM reco_product_ingredients ORDER BY inci_name, position ON CONFLICT (inci_name) DO NOTHING"
                )
            )


def ops_schema_status(engine: Engine) -> dict[str, Any]:
    tables = [r[0] for r in engine.connect().execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'ops_%' ORDER BY 1")).all()]
    return {"tables": tables, "count": len(tables)}
