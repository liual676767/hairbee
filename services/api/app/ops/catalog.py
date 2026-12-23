"""Declarative catalog for the 22 operations-console resources.

The catalog is metadata only — every query still goes through parameterised
SQL and a server-side field whitelist in ``service.py``.
"""
from __future__ import annotations

from typing import Any


def F(key: str, label: str, kind: str = "text", *, write: bool = True, required: bool = False,
      options: list[Any] | None = None, width: int | None = None, help: str | None = None) -> dict[str, Any]:
    d: dict[str, Any] = {"key": key, "label": label, "type": kind, "write": write, "required": required}
    if options is not None:
        d["options"] = [o if isinstance(o, dict) else {"value": o, "label": o} for o in options]
    if width:
        d["width"] = width
    if help:
        d["help"] = help
    return d


STATUS_ACTIVE = [{"value": "active", "label": "启用"}, {"value": "disabled", "label": "停用"}]
REVIEW_STATUS = [
    {"value": "pending", "label": "待审核"}, {"value": "approved", "label": "已通过"},
    {"value": "rejected", "label": "已驳回"}, {"value": "needs_changes", "label": "需修改"},
]
COMMON_TIME = [F("created_at", "创建时间", "datetime", write=False, width=168), F("updated_at", "更新时间", "datetime", write=False, width=168)]

# Keep these in lockstep with app/recommendation/constants.py.  The admin console
# renders them directly from /ops/catalog, so a product edit can never present a
# value that the user-side recommendation engine does not understand.
PRODUCT_HAIR_TYPES = [
    ("straight_fine", "细软直发"), ("straight_medium", "中等直发"),
    ("straight_coarse", "粗硬直发"), ("wavy", "自然卷曲（波浪）"),
    ("curly", "卷发"), ("coily", "紧密小卷"),
]
PRODUCT_SCALP_TYPES = [
    ("very_oily", "出油很快（重度油性）"), ("oily", "偏油性"),
    ("normal", "中性"), ("dry", "偏干性"), ("unsure", "不确定"),
]
PRODUCT_EFFICACY_TAGS = [
    ("oil_control", "控油"), ("anti_dandruff", "去屑"),
    ("hair_loss_care", "掉发期头皮护理"), ("hairline", "发际线/发缝护理"),
    ("volume", "蓬松丰盈"), ("repair_damage", "染烫受损修护"),
    ("scalp_soothing", "舒缓头皮"), ("gentle_cleanse", "温和清洁"),
    ("hydrating", "保湿补水"), ("frizz_control", "改善毛躁"),
    ("color_protect", "护色"), ("strengthen", "强韧发丝"),
]
PRODUCT_FREE_FROM = [
    ("silicone", "无硅油"), ("sulfate", "无硫酸盐表活"),
    ("fragrance", "无香精"), ("alcohol", "无酒精"),
    ("paraben", "无尼泊金酯类防腐剂"), ("dye", "无人工色素"),
    ("essential_oil", "无植物精油"),
]
PRODUCT_CAUTIONS = [
    ("open_wound_avoid", "头皮破损/伤口避免使用"),
    ("pregnancy_consult", "孕期或哺乳期咨询医生"),
    ("sensitive_caution", "敏感头皮先做局部试用"),
    ("essential_oil_caution", "含植物精油，敏感人群留意"),
]


RESOURCES: dict[str, dict[str, Any]] = {
    "users": {
        "label": "用户管理", "table": "uc_users", "pk": "id", "pk_type": "text",
        "description": "统一用户中心账号档案（脱敏展示，不返回密码材料）",
        "search": ["username", "nickname", "phone"],
        "filters": ["status", "gender", "hair_type", "scalp_type"],
        "default_sort": "-created_at", "write_perm": ["users:manage"], "create": False, "delete": False,
        "fields": [
            F("id", "用户 ID", write=False, width=180), F("username", "账号", write=False, required=True),
            F("nickname", "昵称"), F("status", "账号状态", "select", options=STATUS_ACTIVE, required=True),
            F("gender", "性别", "select", options=[{"value": "female", "label": "女"}, {"value": "male", "label": "男"}, {"value": "other", "label": "其他"}, {"value": "secret", "label": "保密"}]),
            F("hair_type", "发质", "select", options=[{"value": "", "label": "未填写"}, {"value": "fine", "label": "细软"}, {"value": "medium", "label": "中等"}, {"value": "coarse", "label": "粗硬"}, {"value": "wavy", "label": "微卷"}, {"value": "curly", "label": "卷发"}]),
            F("scalp_type", "头皮", "select", options=[{"value": "", "label": "未填写"}, {"value": "oily", "label": "油性"}, {"value": "dry", "label": "干性"}, {"value": "normal", "label": "中性"}, {"value": "sensitive", "label": "敏感"}]),
            F("phone", "手机号（脱敏）", write=False), F("bio", "简介", "textarea"), F("created_at", "注册时间", "datetime", write=False, width=168),
            F("last_login_at", "最近登录", "datetime", write=False, width=168),
        ],
    },
    "analyses": {
        "label": "发质检测管理", "table": "analyses", "pk": "id", "pk_type": "text",
        "description": "每一条 AI 发质检测任务的真实状态、报告与问卷版本",
        "search": ["a.id", "a.nickname", "a.state"], "filters": ["a.state"],
        "default_sort": "-a.created_at", "readonly": True,
        "list_sql": (
            "SELECT a.id, a.nickname, a.state, a.error_code, a.error_message, a.degraded_services, a.missing_services, "
            "a.created_at, a.updated_at, a.started_at, a.completed_at, "
            "(SELECT COUNT(*)::int FROM reports r WHERE r.analysis_id = a.id) AS report_count, "
            "(SELECT r.status FROM reports r WHERE r.analysis_id = a.id ORDER BY r.version DESC LIMIT 1) AS latest_report_status, "
            "ql.version_tag AS questionnaire_version "
            "FROM analyses a LEFT JOIN ops_analysis_questionnaire_links ql ON ql.analysis_id = a.id "
        ),
        "base_alias": "a",
        "fields": [
            F("id", "检测编号", write=False, width=190), F("nickname", "昵称", write=False),
            F("state", "任务状态", "select", write=False, options=[
                {"value": "draft", "label": "草稿"}, {"value": "photos_ready", "label": "照片就绪"},
                {"value": "ready", "label": "待启动"}, {"value": "blocked_config", "label": "配置阻塞"},
                {"value": "queued", "label": "排队中"}, {"value": "planning", "label": "规划中"},
                {"value": "vision_analysis", "label": "视觉分析中"}, {"value": "profile_building", "label": "画像构建中"},
                {"value": "recommending", "label": "商品推荐中"}, {"value": "content_generating", "label": "内容生成中"},
                {"value": "completed", "label": "已完成"}, {"value": "completed_degraded", "label": "降级完成"},
                {"value": "failed", "label": "失败"},
            ]),
            F("latest_report_status", "最新报告", write=False), F("report_count", "报告数", "number", write=False),
            F("questionnaire_version", "问卷版本", write=False), F("error_code", "错误码", write=False),
            F("error_message", "错误说明", write=False, width=220), F("created_at", "创建时间", "datetime", write=False, width=168),
            F("completed_at", "完成时间", "datetime", write=False, width=168),
        ],
    },
    "reports": {
        "label": "发质报告管理", "table": "reports", "pk": "id", "pk_type": "text",
        "description": "分析报告版本、状态与 Markdown 正文",
        "search": ["r.id", "r.analysis_id", "a.nickname"],
        "filters": ["r.status", "r.analysis_id"], "default_sort": "-r.created_at",
        "list_sql": "SELECT r.*, a.nickname FROM reports r LEFT JOIN analyses a ON a.id = r.analysis_id ",
        "base_alias": "r", "readonly": True, "create": False,
        "fields": [
            F("id", "报告编号", write=False, width=190), F("analysis_id", "检测编号", write=False, width=190),
            F("nickname", "用户昵称", write=False), F("status", "报告状态", "select", write=False, options=[{"value": "final", "label": "正式报告"}, {"value": "degraded", "label": "降级报告"}]),
            F("version", "版本", "number", write=False), F("markdown", "报告正文", "textarea", write=False),
            F("content_json", "结构化内容", "json", write=False), F("created_at", "生成时间", "datetime", write=False, width=168),
        ],
    },
    "products": {
        "label": "商品管理", "table": "reco_products", "pk": "id", "pk_type": "text",
        "description": "真实商品库。修改并保存后立即刷新用户端商品详情与检索索引",
        "search": ["name", "brand", "brand_code", "category", "product_uid"],
        "filters": ["brand_code", "category", "review_status", "is_active", "dataset_version_id"],
        "default_sort": "-updated_at", "write_perm": ["products:manage"], "delete": False,
        "fields": [
            F("id", "商品 ID", write=False, width=180), F("product_uid", "商品编码", write=False, width=140),
            F("name", "商品名称", required=True, width=220),
            F("brand", "品牌", required=True), F("brand_code", "品牌编码"), F("category", "品类", "select", options=[{"value": "shampoo", "label": "洗发水"}, {"value": "conditioner", "label": "护发素"}, {"value": "scalp_serum", "label": "头皮精华"}, {"value": "hair_mask", "label": "发膜"}]),
            F("price_cents", "价格（分）", "number", required=True), F("net_content_ml", "净含量 ml", "number"),
            F("target_hair_types", "适用发质", "tags", options=PRODUCT_HAIR_TYPES),
            F("target_scalp_types", "适用头皮", "tags", options=PRODUCT_SCALP_TYPES),
            F("efficacy_tags", "功效标签", "tags", options=PRODUCT_EFFICACY_TAGS),
            F("free_from", "无添加", "tags", options=PRODUCT_FREE_FROM),
            F("fragrance_level", "香精等级", "select", options=[{"value": "", "label": "未填写"}, {"value": "none", "label": "无香精"}, {"value": "low", "label": "低"}, {"value": "medium", "label": "中"}, {"value": "high", "label": "高"}]),
            F("ph_value", "pH 值", "number"), F("irritation_risk", "刺激风险", "select", options=[{"value": "", "label": "未填写"}, {"value": "low", "label": "低"}, {"value": "medium", "label": "中"}, {"value": "high", "label": "高"}, {"value": "unknown", "label": "未知"}]),
            F("cautions_tags", "注意事项标签", "tags", options=PRODUCT_CAUTIONS),
            F("claim_type", "宣称类型"), F("claim_text", "功效宣称"),
            F("registration_no", "备案号"), F("registration_status", "备案状态"), F("age_min", "最低年龄", "number"),
            F("usage", "使用方法", "textarea"), F("cautions", "注意事项", "textarea"), F("description", "商品描述", "textarea"),
            F("purchase_url", "购买链接", width=220), F("data_source", "数据来源", write=False),
            F("is_demo", "示例数据", "boolean", write=False), F("review_status", "审核状态", "select", options=REVIEW_STATUS),
            F("is_active", "上架", "boolean"), F("dataset_version_id", "数据集版本", "number", write=False),
            F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "brands": {
        "label": "商品品牌管理", "table": "ops_brands", "pk": "id", "pk_type": "int",
        "description": "品牌资料与状态管理", "search": ["name", "code", "description"], "filters": ["status"],
        "default_sort": "sort_order", "write_perm": ["products:manage"],
        "fields": [
            F("id", "ID", "number", write=False, width=80), F("name", "品牌名称", required=True), F("code", "品牌编码", required=True),
            F("logo_url", "Logo 地址"), F("description", "品牌介绍", "textarea"), F("status", "状态", "select", options=STATUS_ACTIVE),
            F("sort_order", "排序", "number"), F("created_at", "创建时间", "datetime", write=False, width=168),
        ],
    },
    "ingredients": {
        "label": "成分数据库管理", "table": "ops_ingredients", "pk": "id", "pk_type": "int",
        "description": "标准 INCI 成分、功能与安全标记", "search": ["inci_name", "display_name", "canonical_group", "description"],
        "filters": ["status", "risk_level", "canonical_group"], "default_sort": "inci_name", "write_perm": ["products:manage", "knowledge:manage"],
        "fields": [
            F("id", "ID", "number", write=False, width=80), F("inci_name", "INCI 名称", required=True), F("display_name", "中文名称"),
            F("canonical_group", "成分分组"), F("functions", "功能标签", "tags"), F("safety_flags", "安全标记", "tags"),
            F("description", "说明", "textarea"), F("risk_level", "风险等级", "select", options=[{"value": "unknown", "label": "未知"}, {"value": "low", "label": "低"}, {"value": "medium", "label": "中"}, {"value": "high", "label": "高"}]),
            F("status", "状态", "select", options=STATUS_ACTIVE), F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "knowledge": {
        "label": "四大专业知识库", "table": "reco_kb_documents", "pk": "id", "pk_type": "int",
        "description": "成分 / 头皮毛发 / 法规 / 养护流程知识库；保存后自动分块、向量化并检索验证",
        "search": ["title", "content", "doc_uid", "section"], "filters": ["kb_code", "review_status", "is_active"],
        "default_sort": "-updated_at", "write_perm": ["knowledge:manage"],
        "fields": [
            F("id", "ID", "number", write=False, width=70), F("doc_uid", "文档 UID"), F("kb_code", "知识域", "select", required=True, options=[
                {"value": "ingredient", "label": "成分知识"}, {"value": "scalp_hair", "label": "头皮毛发"}, {"value": "regulation", "label": "法规合规"}, {"value": "care_routine", "label": "养护流程"}]),
            F("title", "标题", required=True, width=220), F("section", "章节"), F("tags", "标签", "tags"),
            F("content", "知识正文", "textarea", required=True, width=320), F("source_citation", "来源引用"),
            F("verification_note", "核验说明", "textarea"), F("review_status", "审核状态", "select", options=REVIEW_STATUS),
            F("is_active", "启用", "boolean"), F("dataset_version_id", "数据集版本", "number", write=False),
            F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "agents": {
        "label": "智能体管理", "table": "ops_agent_configs", "pk": "agent_key", "pk_type": "text",
        "description": "五个专业智能体的角色、模型与启停配置", "search": ["agent_key", "display_name", "description"],
        "filters": ["enabled", "role"], "default_sort": "agent_key", "write_perm": ["agents:manage"],
        "create": False, "delete": False,
        "fields": [
            F("agent_key", "智能体标识", write=False, required=True), F("display_name", "名称", required=True),
            F("description", "职责说明", "textarea"), F("role", "角色"), F("enabled", "启用", "boolean"),
            F("model_key", "首选模型", "select", options=["", "deepseek-v4-flash", "deepseek-chat", "qwen-vl-max", "text-embedding-v3"]),
            F("prompt_override", "提示词补充", "textarea", help="为空时使用代码内置提示词；任何覆盖均须经审核"),
            F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "models": {
        "label": "AI 模型配置", "table": "ops_model_configs", "pk": "id", "pk_type": "int",
        "description": "文本、视觉、向量模型及估算单价；默认文本模型优先 DeepSeek V4 Flash",
        "search": ["model_key", "display_name", "provider", "model_name"], "filters": ["modality", "enabled", "is_default"],
        "default_sort": "-is_default", "write_perm": ["settings:manage"],
        "fields": [
            F("id", "ID", "number", write=False, width=70), F("model_key", "模型键", required=True), F("display_name", "显示名称", required=True),
            F("provider", "提供方", required=True), F("model_name", "模型 ID", required=True),
            F("modality", "模态", "select", options=["text", "vision", "embedding"]),
            F("input_price_per_million", "输入价 / 百万 Token", "number"), F("output_price_per_million", "输出价 / 百万 Token", "number"),
            F("image_price_per_call", "图片处理 / 次", "number"), F("embedding_price_per_million", "向量化 / 百万 Token", "number"),
            F("currency", "币种"), F("is_default", "默认模型", "boolean"), F("enabled", "启用", "boolean"),
            F("is_estimated", "估算费用", "boolean"), F("price_source", "价格来源", "select", options=["estimated", "contract", "invoice", "manual"]),
            F("notes", "计费说明", "textarea"), F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "reco": {
        "label": "推荐算法配置", "table": "ops_reco_configs", "pk": "id", "pk_type": "int",
        "description": "九维推荐权重与多样性约束；保存即生成新规则版本，新推荐任务自动使用",
        "search": [], "filters": [], "default_sort": "id", "write_perm": ["recommendation:manage", "settings:manage"],
        "create": False, "delete": False, "single": True,
        "fields": [
            F("id", "ID", "number", write=False), F("rule_version", "规则版本", write=False),
            F("weights", "九维权重", "json"), F("diversity", "多样性约束", "json"),
            F("updated_by", "更新人", write=False), F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "questionnaires": {
        "label": "问卷管理", "table": "ops_questionnaire_versions", "pk": "id", "pk_type": "int",
        "description": "问卷版本与字段配置；草稿可编辑，发布后快照不可变，新检测绑定当前已发布版本",
        "search": ["version_tag", "title", "description"], "filters": ["status", "is_current"], "default_sort": "-id",
        "write_perm": ["content:manage", "agents:manage"], "delete_perm": ["settings:manage"],
        "fields": [
            F("id", "ID", "number", write=False, width=70), F("version_tag", "版本号", write=False),
            F("title", "标题", required=True), F("description", "说明", "textarea"),
            F("fields", "字段定义", "json", help="字段数组，每项含 key/label/type/enabled/required"),
            F("status", "状态", "select", write=False, options=[{"value": "draft", "label": "草稿"}, {"value": "published", "label": "已发布"}, {"value": "archived", "label": "已归档"}]),
            F("is_current", "当前生效", "boolean", write=False), F("created_by", "创建人", write=False),
            F("created_at", "创建时间", "datetime", write=False, width=168), F("published_at", "发布时间", "datetime", write=False, width=168),
        ],
    },
    "care": {
        "label": "养护计划管理", "table": "uc_care_plans", "pk": "id", "pk_type": "text",
        "description": "用户养护计划进度、周期与任务完成统计",
        "search": ["p.id", "p.title", "p.goal", "u.nickname"], "filters": ["p.status"], "default_sort": "-p.created_at",
        "list_sql": (
            "SELECT p.*, u.username, u.nickname, "
            "(SELECT COUNT(*)::int FROM uc_care_tasks t WHERE t.plan_id = p.id) AS task_total, "
            "(SELECT COUNT(DISTINCT c.day_number)::int FROM uc_checkins c WHERE c.plan_id = p.id) AS task_done "
            "FROM uc_care_plans p LEFT JOIN uc_users u ON u.id = p.user_id "
        ),
        "base_alias": "p", "write_perm": ["membership:manage", "users:manage"], "create": False, "delete": False,
        "fields": [
            F("id", "计划 ID", write=False, width=180), F("user_id", "用户 ID", write=False, width=180), F("nickname", "用户", write=False),
            F("title", "计划标题", required=True), F("goal", "养护目标", "textarea"), F("start_date", "开始日期", "date"),
            F("duration_days", "周期（天）", "number"), F("status", "状态", "select", options=[{"value": "active", "label": "进行中"}, {"value": "completed", "label": "已完成"}, {"value": "ended", "label": "已结束"}]),
            F("task_total", "任务数", "number", write=False), F("task_done", "已完成", "number", write=False),
            F("created_at", "创建时间", "datetime", write=False, width=168),
        ],
    },
    "points": {
        "label": "蜜豆积分管理", "table": "uc_point_accounts", "pk": "user_id", "pk_type": "text",
        "description": "蜜豆账户余额与收支汇总；积分调整会写入流水并记审计", "search": ["a.user_id", "u.nickname", "u.username"],
        "filters": [], "default_sort": "-a.updated_at", "write_perm": ["membership:manage"], "custom_write": True,
        "create": False, "delete": False,
        "list_sql": "SELECT a.*, u.username, u.nickname FROM uc_point_accounts a LEFT JOIN uc_users u ON u.id = a.user_id ",
        "base_alias": "a",
        "fields": [
            F("user_id", "用户 ID", write=False, width=180), F("username", "账号", write=False), F("nickname", "昵称", write=False),
            F("balance", "可用蜜豆", "number", write=False), F("total_earned", "累计获得", "number", write=False),
            F("total_spent", "累计使用", "number", write=False), F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "memberships": {
        "label": "会员管理", "table": "uc_memberships", "pk": "user_id", "pk_type": "text",
        "description": "用户会员订阅状态、方案与有效期",
        "search": ["m.user_id", "u.nickname", "u.username", "m.plan_code"], "filters": ["m.status", "m.plan_code"], "default_sort": "-m.expires_at",
        "list_sql": "SELECT m.*, u.username, u.nickname, pm.name AS plan_name FROM uc_memberships m LEFT JOIN uc_users u ON u.id = m.user_id LEFT JOIN uc_membership_plans pm ON pm.code = m.plan_code ",
        "base_alias": "m", "write_perm": ["membership:manage"], "create": False, "delete": False,
        "fields": [
            F("user_id", "用户 ID", write=False, width=180), F("nickname", "昵称", write=False), F("plan_code", "会员方案", "select", options=[{"value": "free", "label": "免费版"}, {"value": "plus", "label": "Plus 会员"}, {"value": "pro", "label": "Pro 会员"}]),
            F("plan_name", "方案名称", write=False), F("status", "状态", "select", options=[{"value": "active", "label": "生效中"}, {"value": "expired", "label": "已到期"}, {"value": "cancelled", "label": "已取消"}]),
            F("started_at", "开始时间", "datetime"), F("expires_at", "到期时间", "datetime"), F("auto_renew", "自动续费", "boolean"),
            F("source", "来源", write=False), F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "coupons": {
        "label": "优惠券管理", "table": "uc_coupon_templates", "pk": "id", "pk_type": "int",
        "description": "优惠券模板、库存与领取统计", "search": ["code", "title", "description"], "filters": ["status", "coupon_type"], "default_sort": "sort_order",
        "write_perm": ["membership:manage", "content:manage"],
        "fields": [
            F("id", "ID", "number", write=False, width=70), F("code", "券码（唯一）", required=True), F("title", "券名称", required=True),
            F("description", "说明", "textarea"), F("coupon_type", "类型", "select", options=[{"value": "cash", "label": "现金券"}]),
            F("amount_cents", "面额（分）", "number"), F("min_spend_cents", "门槛（分）", "number"), F("valid_days", "有效天数", "number"),
            F("stock", "库存", "number"), F("claimed_count", "已领取", "number", write=False),
            F("status", "状态", "select", options=[{"value": "active", "label": "生效中"}, {"value": "disabled", "label": "已停用"}, {"value": "expired", "label": "已过期"}]), F("sort_order", "排序", "number"),
            F("created_at", "创建时间", "datetime", write=False, width=168),
        ],
    },
    "partners": {
        "label": "商业合作管理", "table": "ops_business_partners", "pk": "id", "pk_type": "text",
        "description": "品牌、渠道与服务商合作线索与进度", "search": ["name", "partner_type", "contact_name", "note"], "filters": ["partner_type", "status"],
        "default_sort": "-updated_at", "write_perm": ["commerce:manage", "products:manage", "settings:manage"],
        "fields": [
            F("id", "ID", write=False, width=180), F("name", "合作方名称", required=True), F("partner_type", "类型", "select", options=[{"value": "brand", "label": "品牌方"}, {"value": "channel", "label": "渠道方"}, {"value": "institution", "label": "机构"}, {"value": "service_provider", "label": "服务商"}, {"value": "media", "label": "媒体"}, {"value": "other", "label": "其他"}]),
            F("contact_name", "联系人"), F("contact_phone", "联系电话"), F("status", "状态", "select", options=[{"value": "lead", "label": "线索"}, {"value": "contacted", "label": "已联系"}, {"value": "negotiating", "label": "洽谈中"}, {"value": "signed", "label": "已签约"}, {"value": "paused", "label": "已暂停"}, {"value": "lost", "label": "已流失"}]),
            F("stage", "阶段说明"), F("note", "跟进记录", "textarea"), F("created_at", "创建时间", "datetime", write=False, width=168),
            F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "content": {
        "label": "内容运营管理", "table": "ops_content_items", "pk": "id", "pk_type": "text",
        "description": "运营内容与 AI 营销草稿；AI 生成内容默认进入待审核，审核通过后才可发布",
        "search": ["title", "summary", "body", "channel"], "filters": ["status", "content_type", "channel", "source"],
        "default_sort": "-created_at", "write_perm": ["content:manage"],
        "fields": [
            F("id", "ID", write=False, width=180), F("title", "标题", required=True), F("content_type", "类型", "select", options=[{"value": "article", "label": "文章"}, {"value": "guide", "label": "指南"}, {"value": "faq", "label": "常见问题"}, {"value": "card", "label": "知识卡片"}, {"value": "campaign", "label": "活动"}, {"value": "post", "label": "动态"}]),
            F("channel", "渠道", "select", options=[{"value": "community", "label": "社区"}, {"value": "wechat", "label": "微信"}, {"value": "xiaohongshu", "label": "小红书"}, {"value": "in_app", "label": "应用内"}, {"value": "sms", "label": "短信"}, {"value": "other", "label": "其他"}]),
            F("summary", "摘要", "textarea"), F("body", "正文", "textarea", width=320),
            F("status", "状态", "select", write=False, options=[{"value": "draft", "label": "草稿"}, {"value": "pending_review", "label": "待审核"}, {"value": "approved", "label": "已通过"}, {"value": "published", "label": "已发布"}, {"value": "rejected", "label": "已驳回"}, {"value": "offline", "label": "已下线"}]),
            F("source", "来源", "select", write=False, options=[{"value": "manual", "label": "人工创建"}, {"value": "assistant", "label": "小蜜助手"}, {"value": "import", "label": "导入"}]),
            F("created_by", "创建人", write=False), F("reviewed_by", "审核人", write=False), F("review_note", "审核意见", "textarea", write=False),
            F("scheduled_at", "计划发布时间", "datetime", write=False), F("published_at", "发布时间", "datetime", write=False, width=168),
            F("created_at", "创建时间", "datetime", write=False, width=168),
        ],
    },
    "feedback": {
        "label": "用户反馈管理", "table": "uc_feedback", "pk": "id", "pk_type": "text",
        "description": "用户反馈分类、处理状态与回复", "search": ["f.id", "f.content", "f.contact", "u.nickname"], "filters": ["f.status", "f.category"],
        "default_sort": "-f.created_at", "list_sql": "SELECT f.*, u.username, u.nickname FROM uc_feedback f LEFT JOIN uc_users u ON u.id = f.user_id ",
        "base_alias": "f", "write_perm": ["users:manage", "content:manage", "settings:manage"],
        "create": False, "delete": False,
        "fields": [
            F("id", "ID", write=False, width=180), F("user_id", "用户 ID", write=False, width=180), F("nickname", "用户", write=False),
            F("category", "分类", "select", options=[{"value": "suggestion", "label": "建议"}, {"value": "report", "label": "报告"}, {"value": "checkin", "label": "打卡"}, {"value": "account", "label": "账号"}, {"value": "other", "label": "其他"}]),
            F("content", "反馈内容", "textarea", width=300), F("contact", "联系方式"), F("status", "状态", "select", options=[{"value": "open", "label": "待处理"}, {"value": "replied", "label": "已回复"}, {"value": "closed", "label": "已关闭"}]),
            F("reply", "回复内容", "textarea", width=260), F("replied_at", "回复时间", "datetime", write=False, width=168),
            F("created_at", "提交时间", "datetime", write=False, width=168),
        ],
    },
    "settings": {
        "label": "系统设置", "table": "ops_settings", "pk": "key", "pk_type": "text",
        "description": "运营参数与阈值（预算、价格有效期、信息完整度等）", "search": ["key", "description"], "filters": [],
        "default_sort": "key", "write_perm": ["settings:manage"], "create": False, "delete": False, "custom_write": True,
        "fields": [
            F("key", "设置键", write=False, required=True), F("value", "值", "json"), F("description", "说明", write=False),
            F("updated_by", "更新人", write=False), F("updated_at", "更新时间", "datetime", write=False, width=168),
        ],
    },
    "audit": {
        "label": "操作审计", "table": "audit_logs", "pk": "id", "pk_type": "text",
        "description": "管理员与系统关键操作审计（只读）", "search": ["l.action", "l.resource", "l.resource_id", "l.actor_type"],
        "filters": ["l.action", "l.resource", "l.actor_type"], "default_sort": "-l.created_at", "readonly": True,
        "list_sql": "SELECT l.id, l.actor_id, l.actor_type, l.action, l.resource, l.resource_id, l.detail, l.ip, l.request_id, l.created_at, u.username AS actor_username FROM audit_logs l LEFT JOIN admin_users u ON u.id = l.actor_id ",
        "base_alias": "l", "write_perm": ["audit:view"],
        "fields": [
            F("id", "ID", write=False, width=180), F("created_at", "时间", "datetime", write=False, width=168),
            F("actor_username", "操作者", write=False), F("actor_type", "类型", write=False), F("action", "动作", write=False, width=200),
            F("resource", "资源", write=False), F("resource_id", "资源 ID", write=False, width=180),
            F("detail", "详情", "json", write=False, width=300), F("request_id", "请求 ID", write=False, width=150),
        ],
    },
}

# Ordered navigation as specified by the phase-7 brief.
NAV_ORDER = [
    "overview", "users", "analyses", "reports", "products", "brands", "ingredients", "knowledge",
    "agents", "models", "reco", "questionnaires", "care", "points", "memberships", "coupons",
    "partners", "content", "feedback", "settings", "audit", "cost", "assistant", "monitor",
]
