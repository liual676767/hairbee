"""推荐域常量：受控词表、标签、成分别名目录、评分维度、审核禁用语与演示声明。"""
from __future__ import annotations

ENGINE_VERSION = "reco-1.0.0"

# ---------------------------------------------------------------------------
# 演示数据声明（写入数据库、响应与文档，禁止移除）
# ---------------------------------------------------------------------------
DEMO_PRODUCT_NOTICE = (
    "演示数据：本商品为虚构演示样本，品牌、价格、功效描述、备案/注册信息均为演示占位，"
    "不代表任何真实商品，不构成购买或医疗建议。"
)
DEMO_DATASET_BANNER = (
    "当前商品数据来自独立演示数据集 synthetic_demo_dataset_v1：所有品牌、商品、价格、功效均为虚构，"
    "仅用于演示与测试推荐流程；不包含任何真实品牌信息或购买链接。"
)
DEMO_DATA_SOURCE = "synthetic_demo_dataset_v1"
LOCAL_HASH_DEMO_NOTICE = (
    "向量召回使用本地哈希向量（local_hash / hash-ngram-1024-v1），仅用于离线演示与测试，"
    "不具备真实语义理解能力，不代表 Embedding 模型效果；配置 RECO_EMBEDDING_PROVIDER=openai_compatible 后可切换为真实向量模型。"
)
MEDICAL_REFERRAL_NOTICE = (
    "你填写了需要专业评估的信号（如突发斑片状脱发、剧烈瘙痒、疼痛流脓或头皮破损）。"
    "本推荐仅给出温和清洁类护理参考，不能替代医生诊断，请尽快前往皮肤科就诊。"
)
SPECIAL_POPULATION_NOTICE = (
    "你属于孕期/哺乳期或头皮有损伤等特殊人群，系统按保守规则排除了含水杨酸、酒精或标注需咨询医生的产品；"
    "使用任何产品前请先咨询医生或药师。"
)

# ---------------------------------------------------------------------------
# 受控词表（与第三阶段问卷字段保持同名同值）
# ---------------------------------------------------------------------------
HAIR_TYPE_LABELS = {
    "straight_fine": "细软直发",
    "straight_medium": "中等直发",
    "straight_coarse": "粗硬直发",
    "wavy": "自然卷曲（波浪）",
    "curly": "卷发",
    "coily": "紧密小卷",
}
SCALP_LABELS = {
    "very_oily": "出油很快（重度油性）",
    "oily": "偏油性",
    "normal": "中性",
    "dry": "偏干性",
    "unsure": "不确定",
}
SENSITIVITY_LABELS = {"none": "不敏感", "mild": "轻度敏感", "high": "高度敏感"}
DANDRUFF_LABELS = {"none": "无明显头屑", "mild": "轻度头屑", "moderate": "中度头屑", "severe": "重度头屑"}
ITCHING_LABELS = {"none": "无瘙痒", "occasional": "偶发瘙痒", "frequent": "频繁瘙痒"}
HAIR_LOSS_LABELS = {
    "none": "无明显掉发困扰",
    "under_50": "每日掉发少于 50 根",
    "50_to_100": "每日掉发约 50–100 根",
    "over_100": "每日掉发超过 100 根",
    "unsure": "不确定掉发量",
}
FRAGRANCE_PREF_LABELS = {
    "prefer_fragrance": "偏好有香氛",
    "fragrance_free": "偏好无香精",
    "no_preference": "香精无偏好",
}
FRAGRANCE_LEVEL_LABELS = {"none": "无香精", "low": "低香精", "medium": "中等香精", "high": "高香精"}
IRRITATION_LABELS = {"low": "低刺激风险", "medium": "中等刺激风险", "high": "较高刺激风险"}
AGING_LABELS = {"under_18": "18 岁以下", "18_24": "18–24 岁", "25_34": "25–34 岁", "35_44": "35–44 岁", "45_plus": "45 岁以上"}
AGE_MIN_LABELS = {12: "12 岁及以上", 16: "16 岁及以上", 18: "18 岁及以上"}

CARE_GOAL_LABELS = {
    "oil_control": "控油",
    "anti_dandruff": "去屑",
    "hair_loss_care": "掉发期头皮护理",
    "hairline": "发际线/发缝护理",
    "volume": "蓬松丰盈",
    "repair_damage": "染烫受损修护",
    "scalp_soothing": "舒缓头皮",
}
EXTRA_EFFICACY_LABELS = {
    "gentle_cleanse": "温和清洁",
    "hydrating": "保湿补水",
    "frizz_control": "改善毛躁",
    "color_protect": "护色",
    "strengthen": "强韧发丝",
}
EFFICACY_LABELS = {**CARE_GOAL_LABELS, **EXTRA_EFFICACY_LABELS}

CATEGORY_LABELS = {
    "shampoo": "洗发水",
    "conditioner": "护发素",
    "scalp_serum": "头皮精华",
    "hair_mask": "发膜",
    "leave_in": "免洗护理",
}
CATEGORY_ROLE_HINT = {
    "shampoo": "清洁头皮与发丝",
    "conditioner": "洗后闭合毛鳞片、柔顺发中到发尾",
    "scalp_serum": "洗后用于头皮局部护理",
    "hair_mask": "每周 1–2 次深层滋养发中到发尾",
    "leave_in": "吹干前或日常免洗护理",
}
FREE_FROM_LABELS = {
    "silicone": "硅油",
    "sulfate": "硫酸盐表活",
    "fragrance": "香精",
    "alcohol": "酒精",
    "paraben": "尼泊金酯类防腐剂",
    "dye": "人工色素",
    "essential_oil": "植物精油",
}
CAUTION_LABELS = {
    "open_wound_avoid": "头皮有破损、伤口或明显炎症时避免使用",
    "pregnancy_consult": "孕期或哺乳期使用前请咨询医生",
    "sensitive_caution": "敏感头皮建议先做局部试用",
    "essential_oil_caution": "含植物精油，敏感人群需留意",
}
CLAIM_TYPE_LABELS = {"ordinary": "普通化妆品功效宣称", "special": "特殊化妆品宣称"}
REGISTRATION_STATUS_LABELS = {
    "demo_placeholder": "演示占位（非真实备案/注册信息）",
    "verified": "已核验（真实数据接入后使用）",
}
ACTION_LABELS = {
    "like": "喜欢",
    "dislike": "不喜欢",
    "not_suitable": "不适合我",
    "irritation": "用后不适/刺激",
    "purchased": "已购买",
    "would_repurchase": "愿意回购",
    "neutral": "中立记录",
}
FEEDBACK_POSITIVE = {"like": 1.0, "purchased": 1.0, "would_repurchase": 1.5}
FEEDBACK_NEGATIVE = {"dislike": -1.0, "not_suitable": -1.0, "irritation": -1.5}

KB_LABELS = {
    "ingredient": "成分知识库",
    "scalp_hair": "头皮与发质护理知识库",
    "regulation": "法规与合规知识库",
    "care_routine": "洗护方法与功效证据知识库",
}
KB_CODES = tuple(KB_LABELS.keys())

WARNING_SIGN_LABELS = {
    "sudden_patchy_loss": "突发斑片状脱发",
    "severe_itching": "剧烈瘙痒",
    "pain_or_pus": "头皮疼痛或流脓",
    "open_wounds": "头皮破损/伤口",
}
SPECIAL_CONDITION_LABELS = {
    "pregnancy": "孕期",
    "breastfeeding": "哺乳期",
    "known_allergy": "已知成分过敏",
    "recent_scalp_injury": "近期头皮损伤",
}

# ---------------------------------------------------------------------------
# 评分维度（默认权重合计 = 1.00）
# ---------------------------------------------------------------------------
DIMENSIONS: dict[str, dict[str, object]] = {
    "efficacy_match": {"label": "功效匹配", "weight": 0.28, "description": "产品功效标签/核心成分与用户护理目标的吻合程度"},
    "scalp_fit": {"label": "头皮适配", "weight": 0.18, "description": "目标头皮类型、去屑/控油/舒缓方向与用户头皮状态的吻合程度"},
    "hair_type_fit": {"label": "发质适配", "weight": 0.10, "description": "目标发质与用户发质、染烫受损史的吻合程度"},
    "safety_fit": {"label": "安全与温和", "weight": 0.12, "description": "刺激风险、香精等级、特殊人群注意事项与用户敏感度/偏好的匹配度"},
    "ingredient_pref": {"label": "成分偏好", "weight": 0.08, "description": "偏好成分命中与无添加（free-from）声明覆盖度"},
    "price_fit": {"label": "预算匹配", "weight": 0.08, "description": "价格相对用户预算区间的贴合度"},
    "feedback_affinity": {"label": "历史反馈", "weight": 0.03, "description": "基于该用户历史反馈计算的品牌/品类/功效亲和度"},
    "semantic_relevance": {"label": "语义/检索相关", "weight": 0.08, "description": "混合召回（向量 + 词法 RRF）归一化得分"},
    "evidence_quality": {"label": "信息完整度", "weight": 0.05, "description": "成分表、用法、注意事项、功效说明等字段的完整与合规程度"},
}
DIMENSION_KEYS = tuple(DIMENSIONS.keys())
DEFAULT_WEIGHTS = {k: float(v["weight"]) for k, v in DIMENSIONS.items()}

# ---------------------------------------------------------------------------
# 成分别名目录：用户口语/俗称 -> 规范 INCI 集合（canonical_group）
# ---------------------------------------------------------------------------
INGREDIENT_GROUPS: dict[str, dict[str, object]] = {
    "silicone": {
        "label": "硅油",
        "synonyms": ["硅油", "有机硅", "二甲基硅油", "silicone", "dimethicone", "硅氧烷"],
        "members": ["聚二甲基硅氧烷", "聚二甲基硅氧烷醇", "氨端聚二甲基硅氧烷", "环五聚二甲基硅氧烷", "环己硅氧烷", "苯基聚三甲基硅氧烷"],
    },
    "sulfate": {
        "label": "硫酸盐表活",
        "synonyms": ["硫酸盐", "硫酸盐表活", "sulfate", "sles", "sls", "月桂醇硫酸酯钠"],
        "members": ["月桂醇硫酸酯钠", "月桂醇聚醚硫酸酯钠", "月桂醇硫酸酯铵", "十二烷基硫酸钠", "椰油醇硫酸酯钠"],
    },
    "fragrance": {
        "label": "香精",
        "synonyms": ["香精", "香料", "香氛成分", "parfum", "fragrance"],
        "members": ["香精", "香料", "香叶醇", "芳樟醇", "柠檬烯", "香茅醇"],
    },
    "alcohol": {
        "label": "酒精",
        "synonyms": ["酒精", "乙醇", "变性乙醇", "alcohol", "alcohol denat."],
        "members": ["乙醇", "变性乙醇", "异丙醇"],
    },
    "paraben": {
        "label": "尼泊金酯类防腐剂",
        "synonyms": ["尼泊金酯", "对羟基苯甲酸酯", "paraben", "parabens", "羟苯甲酯"],
        "members": ["羟苯甲酯", "羟苯丙酯", "羟苯乙酯", "羟苯丁酯"],
    },
    "controversial_preservative": {
        "label": "争议性防腐剂（MIT/CMIT/甲醛释放体）",
        "synonyms": ["防腐剂", "mit", "cmit", "甲基异噻唑啉酮", "dmdm 乙内酰脲"],
        "members": ["甲基异噻唑啉酮", "甲基氯异噻唑啉酮", "DMDM 乙内酰脲", "咪唑烷基脲"],
    },
    "salicylic_acid": {
        "label": "水杨酸",
        "synonyms": ["水杨酸", "bha", "水杨酸类", "辛酰水杨酸"],
        "members": ["水杨酸", "辛酰水杨酸"],
    },
    "oct": {
        "label": "吡罗克酮乙醇胺盐",
        "synonyms": ["oct", "吡罗克酮乙醇胺盐", "吡罗克酮"],
        "members": ["吡罗克酮乙醇胺盐"],
    },
    "zpt": {
        "label": "吡硫鎓锌",
        "synonyms": ["zpt", "吡硫鎓锌"],
        "members": ["吡硫鎓锌"],
    },
    "ketoconazole": {
        "label": "酮康唑",
        "synonyms": ["酮康唑", "ketoconazole"],
        "members": ["酮康唑"],
    },
    "caffeine": {
        "label": "咖啡因",
        "synonyms": ["咖啡因", "caffeine"],
        "members": ["咖啡因"],
    },
    "panthenol": {
        "label": "泛醇",
        "synonyms": ["泛醇", "维生素原b5", "d-泛醇", "panthenol"],
        "members": ["泛醇", "D-泛醇"],
    },
    "ceramide": {
        "label": "神经酰胺",
        "synonyms": ["神经酰胺", "ceramide"],
        "members": ["神经酰胺 NP", "神经酰胺 AP", "神经酰胺 EOP", "神经酰胺 AS", "神经酰胺 NS"],
    },
    "niacinamide": {
        "label": "烟酰胺",
        "synonyms": ["烟酰胺", "维生素b3", "niacinamide"],
        "members": ["烟酰胺"],
    },
    "zinc_pca": {
        "label": "锌PCA",
        "synonyms": ["锌pca", "pca锌", "吡咯烷酮羧酸锌", "zinc pca"],
        "members": ["吡咯烷酮羧酸锌"],
    },
    "amino_acid_surfactant": {
        "label": "氨基酸表活",
        "synonyms": ["氨基酸表活", "氨基酸表面活性剂", "氨基酸洗发"],
        "members": ["椰油酰谷氨酸钠", "月桂酰谷氨酸钠", "椰油酰甘氨酸钾", "月桂酰肌氨酸钠"],
    },
    "hydrolyzed_protein": {
        "label": "水解蛋白",
        "synonyms": ["水解蛋白", "水解角蛋白", "角蛋白", "水解小麦蛋白", "水解丝蛋白"],
        "members": ["水解角蛋白", "水解小麦蛋白", "水解大豆蛋白", "水解丝蛋白", "水解蚕丝"],
    },
    "hydrating": {
        "label": "保湿剂",
        "synonyms": ["透明质酸钠", "玻尿酸", "甘油", "保湿剂"],
        "members": ["透明质酸钠", "甘油", "丁二醇"],
    },
    "soothing": {
        "label": "舒缓成分",
        "synonyms": ["甘草酸二钾", "积雪草", "积雪草提取物", "红没药醇", "尿囊素", "舒缓成分"],
        "members": ["甘草酸二钾", "积雪草提取物", "积雪草苷", "燕麦仁提取物", "红没药醇", "尿囊素"],
    },
    "plant_oil": {
        "label": "植物油脂",
        "synonyms": ["植物油", "植物油脂", "乳木果油", "阿甘油", "山茶油", "荷荷巴油", "刺阿干树仁油"],
        "members": ["刺阿干树仁油", "牛油果树果脂", "山茶籽油", "霍霍巴籽油", "油橄榄果油"],
    },
    "tea_extract": {
        "label": "茶提取物",
        "synonyms": ["绿茶", "茶提取物", "茶叶提取物"],
        "members": ["茶提取物", "茶叶提取物", "绿茶提取物"],
    },
    "essential_oil": {
        "label": "植物精油",
        "synonyms": ["精油", "植物精油", "迷迭香精油", "薄荷精油", "柑橘精油"],
        "members": ["迷迭香叶油", "薄荷油", "柑橘果皮油", "薰衣草油", "茶树油"],
    },
    "menthol": {
        "label": "薄荷醇",
        "synonyms": ["薄荷醇", "薄荷"],
        "members": ["薄荷醇"],
    },
    "tocopherol": {
        "label": "维生素E",
        "synonyms": ["维生素e", "生育酚", "生育酚乙酸酯"],
        "members": ["生育酚乙酸酯", "生育酚"],
    },
}

# 由 INCI 名称反查 canonical_group（小写匹配）
INCI_TO_GROUP: dict[str, str] = {}
for _group_key, _group in INGREDIENT_GROUPS.items():
    for _member in _group["members"]:  # type: ignore[union-attr]
        INCI_TO_GROUP[_member.lower()] = _group_key


def canonical_group_of(inci_name: str) -> str | None:
    return INCI_TO_GROUP.get((inci_name or "").strip().lower())


def group_label(key: str) -> str:
    group = INGREDIENT_GROUPS.get(key)
    return str(group["label"]) if group else key


# ---------------------------------------------------------------------------
# 审核规则：广告法/化妆品宣称禁用语 + 特殊化妆品宣称关键词
# ---------------------------------------------------------------------------
PROHIBITED_CLAIM_TERMS: tuple[str, ...] = (
    "根治", "治愈", "特效", "神效", "药到病除", "立竿见影", "100%", "全国第一", "世界第一",
    "第一品牌", "国家级", "最高级", "最佳", "顶级", "极品", "绝对安全", "无副作用",
    "纯天然无刺激", "生发", "育发", "白发转黑", "永不复发", "包治", "医用", "医疗级",
    "药妆", "处方", "杀手", "神器", "绝无仅有", "史无前例", "唯一", "最有效", "最健康", "最安全",
)
SPECIAL_CLAIM_KEYWORDS: tuple[str, ...] = ("防脱", "防脱发", "育发", "祛斑", "美白", "防晒", "染发", "烫发")
# 允许出现在“注意事项/免责声明”里的合规提示词（不参与违禁词扫描）
COMPLIANCE_TEXT_FIELDS = ("description", "claim_text", "name")

REVIEW_DECISIONS = ("pending", "approved", "rejected", "needs_changes")
VERSION_STATUSES = ("draft", "in_review", "published", "archived")
