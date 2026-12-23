"""生成第四阶段「独立演示商品数据集」（全部为虚构样本，不含真实品牌/价格/功效/购买链接）。

输出：
  data/demo/recommendation/products.v1.jsonl            31 条演示商品（30 条合规可审核通过 + 1 条违禁词违规示例）
  data/demo/recommendation/products_dirty_edgecases.jsonl  10 条脏数据（清洗/校验单元测试用）
  data/demo/recommendation/DATASET_MANIFEST.json         数据集清单与免责声明

运行：cd services/api && ../../.venv/Scripts/python.exe scripts/reco_build_demo_dataset.py
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = PROJECT_ROOT / "data" / "demo" / "recommendation"

DEMO_NOTICE = (
    "演示数据：本商品为虚构演示样本，品牌、价格、功效描述、备案/注册信息均为演示占位，"
    "不代表任何真实商品，不构成购买或医疗建议。"
)

USAGE = {
    "shampoo": "湿润头发后，取适量于掌心加水揉搓起泡，用指腹按摩头皮约 1 分钟后彻底冲净；如有需要可重复一次。",
    "conditioner": "洗发后取适量涂抹于耳下发中至发尾，避开头皮，停留 1–2 分钟后冲净。",
    "scalp_serum": "洗发吹干后取适量涂于头皮需要护理的区域，用指腹轻轻按摩至吸收，按需每日或隔日使用。",
    "hair_mask": "洗发后取足量涂抹于发中至发尾，避开头皮，停留 5–10 分钟后冲净，每周使用 1–2 次。",
}
DEFAULT_CAUTION = "避免接触眼睛，如不慎入眼请用大量清水冲洗；仅限外用，请置于儿童不易触及处。"

BRANDS = {
    "lanxu": "岚序（虚构演示品牌）",
    "qingyu": "青屿（虚构演示品牌）",
    "muye": "沐野（虚构演示品牌）",
    "qimu": "栖木（虚构演示品牌）",
    "chengxi": "澄溪（虚构演示品牌）",
    "yunqi": "云栖（虚构演示品牌）",
    "suer": "素洱（虚构演示品牌）",
    "luming": "鹿鸣（虚构演示品牌）",
    "chuhe": "初禾（虚构演示品牌）",
    "weiyang": "未央（虚构演示品牌）",
    "tinglan": "汀兰（虚构演示品牌）",
    "nanzhi": "南栀（虚构演示品牌）",
}


def I(inci: str, funcs: list[str], key: bool = False, *, display: str | None = None, flags: list[str] | None = None) -> dict[str, Any]:
    return {
        "inci": inci,
        "display": display or inci,
        "functions": funcs,
        "safety_flags": flags or [],
        "is_key_active": key,
    }


def P(
    uid: str,
    name: str,
    brand_code: str,
    category: str,
    price: float,
    ml: int,
    hair: list[str],
    scalp: list[str],
    efficacy: list[str],
    free_from: list[str],
    fragrance: str,
    irritation: str,
    ingredients: list[dict[str, Any]],
    claim: str,
    description: str,
    *,
    cautions_tags: list[str] | None = None,
    claim_type: str = "ordinary",
    registration_no: str | None = None,
    age_min: int = 12,
    cautions_extra: str = "",
) -> dict[str, Any]:
    cautions = DEFAULT_CAUTION + ((" " + cautions_extra) if cautions_extra else "")
    return {
        "product_uid": uid,
        "name": name,
        "brand": BRANDS[brand_code],
        "brand_code": brand_code,
        "category": category,
        "price": price,
        "net_content_ml": ml,
        "target_hair_types": hair,
        "target_scalp_types": scalp,
        "efficacy_tags": efficacy,
        "free_from": free_from,
        "fragrance_level": fragrance,
        "irritation_risk": irritation,
        "cautions_tags": cautions_tags or [],
        "claim_type": claim_type,
        "claim_text": claim,
        "registration_no": registration_no,
        "registration_status": "demo_placeholder",
        "age_min": age_min,
        "ingredients": ingredients,
        "usage": USAGE[category],
        "cautions": cautions,
        "description": description,
        "is_demo": True,
        "data_source": "synthetic_demo_dataset_v1",
        "demo_notice": DEMO_NOTICE,
        "purchase_url": None,
    }


ALL_HAIR = ["straight_fine", "straight_medium", "straight_coarse", "wavy", "curly", "coily"]
SENSITIVE_SCALP = ["very_oily", "oily", "normal", "dry"]


def build_products() -> list[dict[str, Any]]:
    p: list[dict[str, Any]] = []

    # ---------------- 岚序 LANXU：油头 / 细软扁塌 ----------------
    p.append(P(
        "DEMO-P-001", "岚序 净澈控油蓬松洗发水", "lanxu", "shampoo", 59, 300,
        ["straight_fine", "straight_medium", "wavy"], ["oily", "very_oily"],
        ["oil_control", "volume", "gentle_cleanse"], ["silicone", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]),
            I("月桂醇聚醚磺基琥珀酸酯二钠", ["阴离子表面活性剂", "温和清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("月桂酰肌氨酸钠", ["氨基酸型表面活性剂", "清洁"]),
            I("氯化钠", ["增稠剂"]),
            I("水杨酸", ["去屑角质调理", "控油"], True),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("水解小麦蛋白", ["发丝修护", "强韧"], True),
            I("茶提取物", ["抗氧化", "头皮调理"]),
            I("聚季铵盐-10", ["阳离子调理剂", "抗静电"]),
            I("柠檬酸", ["pH调节"]),
            I("苯甲酸钠", ["防腐剂"]),
            I("苯氧乙醇", ["防腐剂"]),
            I("香精", ["香精"]),
        ],
        "温和清洁头皮多余油脂，帮助发根立起、洗后蓬松。",
        "面向油性头皮与细软扁塌发质的日常洗发水，复配温和表活与锌PCA、水杨酸，清洁同时兼顾头皮清爽与发根蓬松感。",
        cautions_tags=["open_wound_avoid", "pregnancy_consult"],
    ))
    p.append(P(
        "DEMO-P-002", "岚序 轻盈蓬松护发素", "lanxu", "conditioner", 49, 250,
        ["straight_fine", "straight_medium", "wavy"], SENSITIVE_SCALP,
        ["frizz_control", "hydrating"], ["silicone", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("山嵛基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("刺阿干树仁油", ["发丝滋养", "柔顺"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "轻盈柔顺发尾，减少毛躁打结。",
        "无硅油轻盈护发素，质地清爽不压发根，适合细软发质用于发中至发尾。",
    ))
    p.append(P(
        "DEMO-P-003", "岚序 控油清爽头皮精华液", "lanxu", "scalp_serum", 99, 100,
        ALL_HAIR, ["oily", "very_oily"],
        ["oil_control", "scalp_soothing"], ["sulfate", "silicone"], "none", "medium",
        [
            I("水", ["溶剂"]), I("丁二醇", ["保湿", "溶剂"]),
            I("烟酰胺", ["调理头皮", "控油辅助"], True),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("咖啡因", ["头皮调理", "焕活"], True),
            I("水杨酸", ["去屑角质调理", "控油"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("甘草酸二钾", ["舒缓", "抗刺激"], True),
            I("羟乙基纤维素", ["增稠"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]),
        ],
        "清爽头皮精华，帮助调理油脂分泌，舒缓头皮紧绷感。",
        "免洗型头皮精华，适合出油较快的头皮在洗发后局部使用，帮助维持头皮清爽状态。",
        cautions_tags=["open_wound_avoid", "pregnancy_consult"], age_min=16,
    ))

    # ---------------- 青屿 QINGYU：敏感头皮 / 温和舒缓 ----------------
    p.append(P(
        "DEMO-P-004", "青屿 舒缓修护洗发水", "qingyu", "shampoo", 89, 400,
        ALL_HAIR, ["normal", "dry", "oily", "very_oily"],
        ["scalp_soothing", "gentle_cleanse", "hydrating"], ["sulfate", "silicone", "fragrance", "alcohol", "paraben"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("烟酰胺", ["调理头皮", "修护"], True),
            I("透明质酸钠", ["保湿"], True),
            I("甘草酸二钾", ["舒缓", "抗刺激"], True),
            I("燕麦仁提取物", ["舒缓", "保湿"]),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "氨基酸温和清洁，舒缓敏感头皮，洗后不紧绷。",
        "无香精、无硫酸盐、无硅油的敏感头皮专用洗发水，氨基酸表活复配神经酰胺与甘草酸二钾，温和清洁同时帮助修护头皮屏障。",
    ))
    p.append(P(
        "DEMO-P-005", "青屿 舒缓头皮保湿精华液", "qingyu", "scalp_serum", 119, 60,
        ALL_HAIR, ["normal", "dry", "oily"],
        ["scalp_soothing", "hydrating"], ["sulfate", "silicone", "fragrance", "alcohol", "paraben"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("甘油", ["保湿"]), I("丁二醇", ["保湿", "溶剂"]),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("透明质酸钠", ["保湿"], True),
            I("积雪草提取物", ["舒缓", "修护"], True),
            I("烟酰胺", ["调理头皮", "修护"], True),
            I("甘草酸二钾", ["舒缓", "抗刺激"]),
            I("卡波姆", ["增稠"]), I("精氨酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "补水舒缓头皮，缓解干燥紧绷，帮助维持头皮屏障。",
        "无香精无酒精的免洗头皮精华，适合敏感、干绷或换季不适的头皮做日常舒缓保湿。",
    ))
    p.append(P(
        "DEMO-P-006", "青屿 柔润修护护发素", "qingyu", "conditioner", 69, 300,
        ["straight_medium", "straight_coarse", "wavy", "curly", "coily"], ["normal", "dry", "oily", "very_oily"],
        ["hydrating", "frizz_control", "repair_damage"], ["sulfate", "silicone", "fragrance", "alcohol", "paraben"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("山嵛基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("牛油果树果脂", ["滋养", "柔顺"], True, display="乳木果油"),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("透明质酸钠", ["保湿"], True),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "柔润发丝，改善干枯毛躁，令发尾更易梳理。",
        "无香精无硅油的柔润型护发素，适合敏感头皮人群用于发中至发尾的日常保湿柔顺。",
    ))

    # ---------------- 沐野 MUYE：去屑 / 控油 ----------------
    p.append(P(
        "DEMO-P-007", "沐野 净屑控油洗发水", "muye", "shampoo", 69, 350,
        ["straight_fine", "straight_medium", "straight_coarse", "wavy"], ["oily", "very_oily"],
        ["anti_dandruff", "oil_control", "gentle_cleanse"], ["silicone", "paraben"], "low", "medium",
        [
            I("水", ["溶剂"]), I("月桂醇聚醚硫酸酯钠", ["阴离子表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("吡罗克酮乙醇胺盐", ["去屑", "抑菌"], True, display="吡罗克酮乙醇胺盐（OCT）"),
            I("水杨酸", ["去屑角质调理", "控油"], True),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("瓜儿胶羟丙基三甲基氯化铵", ["阳离子调理剂", "柔顺"]),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "含去屑成分吡罗克酮乙醇胺盐，帮助减少头屑，同时清洁多余油脂。",
        "针对油性头皮伴轻中度头屑的洗发水，OCT 与水杨酸协同调理头皮角质，洗后清爽。",
        cautions_tags=["open_wound_avoid", "pregnancy_consult", "sensitive_caution"], age_min=16,
        cautions_extra="含吡罗克酮乙醇胺盐与水杨酸，敏感头皮建议先局部试用。",
    ))
    p.append(P(
        "DEMO-P-008", "沐野 净屑舒缓头皮精华液", "muye", "scalp_serum", 109, 80,
        ALL_HAIR, ["oily", "normal", "dry", "very_oily"],
        ["anti_dandruff", "scalp_soothing"], ["sulfate", "silicone", "fragrance", "alcohol", "paraben"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("丁二醇", ["保湿", "溶剂"]),
            I("吡罗克酮乙醇胺盐", ["去屑", "抑菌"], True, display="吡罗克酮乙醇胺盐（OCT）"),
            I("甘草酸二钾", ["舒缓", "抗刺激"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("积雪草提取物", ["舒缓", "修护"], True),
            I("透明质酸钠", ["保湿"]),
            I("卡波姆", ["增稠"]), I("精氨酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "免洗头皮精华，帮助减少头屑，舒缓头皮瘙痒不适。",
        "无香精无酒精的免洗去屑精华，适合头皮有轻中度头屑且伴随敏感的人群局部护理。",
        cautions_tags=["sensitive_caution"], age_min=16, cautions_extra="如头皮有明显红斑、渗液或疼痛，请停止使用并就医。",
    ))
    p.append(P(
        "DEMO-P-009", "沐野 清爽控油洗发水", "muye", "shampoo", 55, 400,
        ["straight_fine", "straight_medium", "wavy"], ["oily", "very_oily"],
        ["oil_control", "gentle_cleanse"], ["silicone", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]), I("椰油酰甘氨酸钾", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰肌氨酸钠", ["氨基酸型表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("茶提取物", ["抗氧化", "头皮调理"], True, display="绿茶提取物"),
            I("薄荷醇", ["清凉感", "舒缓"]),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "清爽控油配方，洗后头皮洁净不油腻。",
        "氨基酸复配表活的控油洗发水，加入锌PCA与绿茶提取物，并带轻微薄荷清凉感，适合出油较快、无头屑困扰的头皮。",
        cautions_tags=["sensitive_caution"],
    ))

    # ---------------- 栖木 QIMU：染烫修护 ----------------
    p.append(P(
        "DEMO-P-010", "栖木 烫染修护洗发水", "qimu", "shampoo", 79, 400,
        ["straight_medium", "straight_coarse", "wavy", "curly", "coily"], ["normal", "dry", "oily"],
        ["repair_damage", "gentle_cleanse"], ["sulfate", "silicone", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("刺阿干树仁油", ["发丝滋养", "柔顺"], True),
            I("聚季铵盐-10", ["阳离子调理剂", "抗静电"]),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "针对染烫后发丝，温和清洁并帮助修护受损发质。",
        "无硫酸盐洗发水，氨基酸表活搭配水解角蛋白、神经酰胺与刺阿干树仁油，适合染烫后干枯毛躁发质。",
    ))
    p.append(P(
        "DEMO-P-011", "栖木 密集修护发膜", "qimu", "hair_mask", 129, 250,
        ["straight_coarse", "wavy", "curly", "coily", "straight_medium"], ["normal", "dry", "oily", "very_oily"],
        ["repair_damage", "hydrating", "frizz_control"], ["sulfate", "silicone", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("山嵛基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("水解小麦蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("牛油果树果脂", ["滋养", "柔顺"], True, display="乳木果油"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("刺阿干树仁油", ["发丝滋养", "柔顺"]),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "密集滋养受损发丝，改善毛躁、分叉与干枯。",
        "无硅油发膜，以水解角蛋白、乳木果油与神经酰胺密集滋养染烫受损发丝，每周 1–2 次用于发中至发尾。",
    ))
    p.append(P(
        "DEMO-P-012", "栖木 焕亮护色护发素", "qimu", "conditioner", 89, 300,
        ["straight_medium", "straight_coarse", "wavy", "curly"], ["normal", "dry", "oily"],
        ["repair_damage", "hydrating", "color_protect"], ["sulfate", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("硬脂基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("山茶籽油", ["发丝滋养", "护发"], True),
            I("水解丝蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("聚二甲基硅氧烷", ["硅油", "柔顺"]),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "帮助锁色、柔顺染后发丝，减少梳理损伤。",
        "面向染后发质的护色护发素，山茶籽油与水解丝蛋白滋养发丝，少量硅油帮助减少梳理摩擦。",
        cautions_tags=["sensitive_caution"],
    ))

    # ---------------- 澄溪 CHENGXI：平价 / 氨基酸温和 ----------------
    p.append(P(
        "DEMO-P-013", "澄溪 氨基酸净透洗发水", "chengxi", "shampoo", 39, 500,
        ALL_HAIR, SENSITIVE_SCALP,
        ["gentle_cleanse", "hydrating"], ["sulfate", "silicone", "paraben", "alcohol", "fragrance"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰肌氨酸钠", ["氨基酸型表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("甘油", ["保湿"]),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("水解大豆蛋白", ["发丝修护", "强韧"], True),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("苯氧乙醇", ["防腐剂"]),
        ],
        "氨基酸温和洁净，适合日常使用，洗后清爽不假滑。",
        "无香精无硫酸盐的基础型氨基酸洗发水，500ml 大容量适合学生党日常清洁，温和不刺激。",
    ))
    p.append(P(
        "DEMO-P-014", "澄溪 轻盈蓬松洗发水", "chengxi", "shampoo", 45, 400,
        ["straight_fine", "straight_medium", "wavy"], ["oily", "very_oily", "normal"],
        ["oil_control", "volume", "gentle_cleanse"], ["sulfate", "silicone", "paraben", "alcohol", "fragrance"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("咖啡因", ["头皮调理", "焕活"], True),
            I("水解小麦蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("苯氧乙醇", ["防腐剂"]),
        ],
        "温和控油同时提升发根蓬松感，适合细软扁塌发质。",
        "无香精无硫酸盐的平价蓬松洗发水，氨基酸表活搭配锌PCA、咖啡因与水解小麦蛋白，帮助油性细软发质维持发根支撑感。",
    ))
    p.append(P(
        "DEMO-P-015", "澄溪 柔顺润发乳", "chengxi", "conditioner", 35, 400,
        ["straight_medium", "straight_coarse", "wavy", "curly"], ["normal", "dry", "oily", "very_oily"],
        ["hydrating", "frizz_control"], ["fragrance", "paraben", "alcohol"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("山嵛基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("聚二甲基硅氧烷醇", ["硅油", "柔顺"]),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("甘油", ["保湿"]), I("水解大豆蛋白", ["发丝修护", "强韧"]),
            I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("苯甲酸钠", ["防腐剂"]),
        ],
        "柔顺发丝、减少毛躁，令发尾更易梳理。",
        "无香精的平价润发乳，含少量硅油帮助顺滑发尾，适合中粗硬或容易毛躁的发质。",
    ))

    # ---------------- 云栖 YUNQI：头皮精华 / 掉发期护理 ----------------
    p.append(P(
        "DEMO-P-016", "云栖 咖啡因焕活头皮精华液", "yunqi", "scalp_serum", 159, 50,
        ALL_HAIR, ["oily", "normal", "very_oily"],
        ["hair_loss_care", "hairline", "scalp_soothing"], ["sulfate", "silicone", "paraben"],
        "none", "medium",
        [
            I("水", ["溶剂"]), I("变性乙醇", ["溶剂", "清凉感"]),
            I("咖啡因", ["头皮调理", "焕活"], True),
            I("烟酰胺", ["调理头皮", "控油辅助"], True),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("甘草酸二钾", ["舒缓", "抗刺激"]),
            I("透明质酸钠", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]),
        ],
        "防脱固发头皮精华（演示特殊化妆品宣称，注册信息为演示占位，不可作为真实功效依据）。",
        "含咖啡因、烟酰胺与锌PCA的免洗头皮精华。演示数据中标注为「防脱」特殊化妆品宣称样本，注册编号为占位符，用于演示审核规则对未核验特证的拦截。",
        cautions_tags=["open_wound_avoid", "pregnancy_consult", "sensitive_caution"],
        claim_type="special", registration_no="DEMO-ONLY-SPECIAL-0001", age_min=18,
        cautions_extra="含变性乙醇；孕期、哺乳期及敏感头皮使用前请咨询医生。",
    ))
    p.append(P(
        "DEMO-P-017", "云栖 丰盈蓬松头皮精华液", "yunqi", "scalp_serum", 139, 60,
        ["straight_fine", "straight_medium", "wavy"], ["oily", "very_oily", "normal"],
        ["volume", "oil_control", "hairline"], ["sulfate", "silicone", "fragrance", "alcohol", "paraben"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("丁二醇", ["保湿", "溶剂"]),
            I("咖啡因", ["头皮调理", "焕活"], True),
            I("烟酰胺", ["调理头皮", "控油辅助"], True),
            I("水解小麦蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("透明质酸钠", ["保湿"]), I("卡波姆", ["增稠"]), I("精氨酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]),
        ],
        "咖啡因头皮精华，帮助提升发根蓬松感，改善细软扁塌。",
        "无香精无酒精的丰盈型头皮精华，适合细软扁塌、发根缺乏支撑感的头皮日常护理。",
    ))

    # ---------------- 素洱 SUER：无香精 / 敏感头皮 ----------------
    p.append(P(
        "DEMO-P-018", "素洱 无香精舒缓洗发水", "suer", "shampoo", 99, 350,
        ALL_HAIR, ["dry", "normal", "oily", "very_oily"],
        ["scalp_soothing", "gentle_cleanse", "hydrating"], ["fragrance", "sulfate", "silicone", "alcohol", "paraben", "essential_oil"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("积雪草提取物", ["舒缓", "修护"], True),
            I("透明质酸钠", ["保湿"], True),
            I("甘草酸二钾", ["舒缓", "抗刺激"]),
            I("甘油", ["保湿"]), I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "无香精精简配方，温和清洁并舒缓敏感头皮。",
        "面向高度敏感头皮的无香精洗发水，成分精简，不含硫酸盐、硅油、酒精与植物精油，氨基酸表活搭配神经酰胺与积雪草。",
    ))
    p.append(P(
        "DEMO-P-019", "素洱 无香精修护护发素", "suer", "conditioner", 89, 300,
        ["straight_medium", "straight_coarse", "wavy", "curly", "coily"], ["dry", "normal", "oily", "very_oily"],
        ["hydrating", "repair_damage", "frizz_control"], ["fragrance", "sulfate", "silicone", "alcohol", "paraben", "essential_oil"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("山嵛基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("牛油果树果脂", ["滋养", "柔顺"], True, display="乳木果油"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "无香精修护护发素，柔顺受损发丝，减少毛躁。",
        "无香精、无硅油、无硫酸盐的修护护发素，适合敏感头皮同时发丝干枯受损的人群。",
    ))
    p.append(P(
        "DEMO-P-020", "素洱 舒缓头皮保湿精华液", "suer", "scalp_serum", 129, 50,
        ALL_HAIR, ["dry", "normal", "oily"],
        ["scalp_soothing", "hydrating"], ["fragrance", "alcohol", "sulfate", "silicone", "paraben", "essential_oil"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("甘油", ["保湿"]), I("丁二醇", ["保湿", "溶剂"]),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("透明质酸钠", ["保湿"], True),
            I("积雪草提取物", ["舒缓", "修护"], True),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("甘草酸二钾", ["舒缓", "抗刺激"], True),
            I("尿囊素", ["舒缓"]),
            I("卡波姆", ["增稠"]), I("精氨酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "无香精头皮保湿精华，舒缓干燥紧绷与偶发瘙痒。",
        "不含香精、酒精、精油与尼泊金酯的免洗头皮精华，适合干性、敏感或换季紧绷的头皮做保湿舒缓。",
    ))

    # ---------------- 鹿鸣 LUMING：植萃 / 蓬松 ----------------
    p.append(P(
        "DEMO-P-021", "鹿鸣 植萃蓬松洗发水", "luming", "shampoo", 89, 300,
        ["straight_fine", "straight_medium", "wavy"], ["oily", "normal"],
        ["volume", "oil_control", "gentle_cleanse"], ["sulfate", "paraben"], "medium", "medium",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("迷迭香叶油", ["植物精油", "头皮调理"]),
            I("薄荷醇", ["清凉感", "舒缓"]),
            I("水解小麦蛋白", ["发丝修护", "强韧"], True),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "植萃蓬松配方，帮助控油并增加发根支撑感。",
        "添加迷迭香叶油与薄荷醇的蓬松洗发水，洗感清凉，适合偏好植物香氛与蓬松感的油性细软发质。",
        cautions_tags=["pregnancy_consult", "sensitive_caution", "essential_oil_caution"],
        cautions_extra="含迷迭香叶油与薄荷醇，可能对敏感头皮产生刺激。",
    ))
    p.append(P(
        "DEMO-P-022", "鹿鸣 控油清爽洗发水", "luming", "shampoo", 65, 380,
        ["straight_fine", "straight_medium", "straight_coarse", "wavy"], ["oily", "very_oily"],
        ["oil_control", "gentle_cleanse"], ["silicone", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]), I("椰油酰甘氨酸钾", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰肌氨酸钠", ["氨基酸型表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("茶提取物", ["抗氧化", "头皮调理"], True, display="绿茶提取物"),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("聚季铵盐-10", ["阳离子调理剂", "抗静电"]),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "清爽控油洗发水，洗后头皮洁净舒爽。",
        "以氨基酸复配表活为基础的控油洗发水，不含硅油与水杨酸，温和适合日常控油使用。",
    ))

    # ---------------- 初禾 CHUHE：平价基础 ----------------
    p.append(P(
        "DEMO-P-023", "初禾 谷物温和洗发水", "chuhe", "shampoo", 32, 500,
        ALL_HAIR, ["normal", "dry", "oily"],
        ["gentle_cleanse", "hydrating"], ["sulfate", "silicone", "paraben", "alcohol", "fragrance", "dye"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰肌氨酸钠", ["氨基酸型表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("甘油", ["保湿"]), I("水解小麦蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("燕麦仁提取物", ["舒缓", "保湿"], True),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("苯氧乙醇", ["防腐剂"]),
        ],
        "谷物温和配方，日常清洁同时保湿，洗后不干涩。",
        "无香精无硫酸盐的平价温和洗发水，适合全家日常清洁，也适合预算有限的学生党。",
    ))
    p.append(P(
        "DEMO-P-024", "初禾 控油净爽洗发水", "chuhe", "shampoo", 36, 450,
        ["straight_fine", "straight_medium", "wavy"], ["oily", "very_oily"],
        ["oil_control", "gentle_cleanse"], ["silicone", "paraben", "alcohol", "fragrance"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰肌氨酸钠", ["氨基酸型表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("吡咯烷酮羧酸锌", ["控油", "调理"], True, display="锌PCA"),
            I("水杨酸", ["去屑角质调理", "控油"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("茶提取物", ["抗氧化", "头皮调理"]),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("苯氧乙醇", ["防腐剂"]),
        ],
        "控油净爽配方，帮助减少头皮出油，洗后清爽。",
        "无香精无硫酸盐的平价控油洗发水，含锌PCA与少量水杨酸，适合预算有限的油性头皮日常使用。",
        cautions_tags=["open_wound_avoid", "pregnancy_consult"],
    ))

    # ---------------- 未央 WEIYANG：高端修护 ----------------
    p.append(P(
        "DEMO-P-025", "未央 奢润修护发膜", "weiyang", "hair_mask", 229, 300,
        ["straight_coarse", "wavy", "curly", "coily"], ["normal", "dry"],
        ["repair_damage", "hydrating", "frizz_control"], ["sulfate", "paraben"], "medium", "low",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("山嵛基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("聚二甲基硅氧烷", ["硅油", "柔顺"]),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("牛油果树果脂", ["滋养", "柔顺"], True, display="乳木果油"),
            I("刺阿干树仁油", ["发丝滋养", "柔顺"], True),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("香精", ["香精"]), I("香叶醇", ["香精成分"]),
        ],
        "奢润发膜，密集滋养干枯受损发丝，改善毛躁分叉。",
        "面向重度干枯、粗硬或卷曲发质的滋养发膜，含硅油与植物油脂，适合发尾密集修护。",
        cautions_tags=["sensitive_caution"],
    ))
    p.append(P(
        "DEMO-P-026", "未央 修护洗发水", "weiyang", "shampoo", 149, 400,
        ["straight_medium", "straight_coarse", "wavy", "curly"], ["normal", "dry", "oily"],
        ["repair_damage", "gentle_cleanse"], ["sulfate", "silicone", "paraben"], "low", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("烟酰胺", ["调理头皮", "修护"], True),
            I("聚季铵盐-10", ["阳离子调理剂", "抗静电"]),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "修护染烫受损发质，温和清洁，洗后柔顺有光泽。",
        "无硫酸盐无硅油的修护洗发水，水解角蛋白与神经酰胺搭配烟酰胺，适合染烫后需要温和清洁与修护的发质。",
    ))

    # ---------------- 汀兰 TINGLAN：去屑舒缓 ----------------
    p.append(P(
        "DEMO-P-027", "汀兰 去屑舒缓洗发水", "tinglan", "shampoo", 59, 350,
        ["straight_fine", "straight_medium", "wavy", "straight_coarse"], ["oily", "very_oily", "normal"],
        ["anti_dandruff", "scalp_soothing", "oil_control"], ["silicone", "paraben"], "low", "medium",
        [
            I("水", ["溶剂"]), I("月桂醇聚醚硫酸酯钠", ["阴离子表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("吡罗克酮乙醇胺盐", ["去屑", "抑菌"], True, display="吡罗克酮乙醇胺盐（OCT）"),
            I("水杨酸", ["去屑角质调理", "控油"], True),
            I("甘草酸二钾", ["舒缓", "抗刺激"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("瓜儿胶羟丙基三甲基氯化铵", ["阳离子调理剂", "柔顺"]),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]), I("香精", ["香精"]),
        ],
        "含去屑成分，帮助减少头屑并舒缓头皮瘙痒。",
        "面向油性头皮伴头屑、瘙痒的洗发水，OCT 与水杨酸帮助减少头屑，甘草酸二钾舒缓头皮。",
        cautions_tags=["open_wound_avoid", "pregnancy_consult", "sensitive_caution"], age_min=16,
    ))
    p.append(P(
        "DEMO-P-028", "汀兰 净屑洗发水（无香精）", "tinglan", "shampoo", 79, 300,
        ["straight_fine", "straight_medium", "straight_coarse", "wavy", "curly"], ["normal", "dry", "oily"],
        ["anti_dandruff", "scalp_soothing", "gentle_cleanse"], ["fragrance", "sulfate", "silicone", "alcohol", "paraben", "dye"],
        "none", "low",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("月桂酰肌氨酸钠", ["氨基酸型表面活性剂", "清洁"]),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("吡罗克酮乙醇胺盐", ["去屑", "抑菌"], True, display="吡罗克酮乙醇胺盐（OCT）"),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("神经酰胺 NP", ["修护屏障", "保湿"], True),
            I("积雪草提取物", ["舒缓", "修护"], True),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]), I("辛甘醇", ["保湿", "防腐增效"]),
        ],
        "无香精去屑配方，温和减少头屑，敏感头皮也适用。",
        "无香精无硫酸盐的温和去屑洗发水，氨基酸表活搭配 OCT 与积雪草，适合头皮敏感同时有轻度头屑的人群。",
        cautions_tags=["sensitive_caution"], age_min=16,
    ))

    # ---------------- 南栀 NANZHI：香氛洗护 ----------------
    p.append(P(
        "DEMO-P-029", "南栀 香氛柔顺洗发水", "nanzhi", "shampoo", 69, 400,
        ["straight_medium", "straight_coarse", "wavy", "curly"], ["normal", "dry", "oily"],
        ["gentle_cleanse", "hydrating", "frizz_control"], ["paraben"], "medium", "medium",
        [
            I("水", ["溶剂"]), I("椰油酰谷氨酸钠", ["氨基酸表面活性剂", "温和清洁"], True),
            I("椰油酰胺丙基甜菜碱", ["两性表面活性剂", "增泡"]),
            I("聚二甲基硅氧烷", ["硅油", "柔顺"]),
            I("山茶籽油", ["发丝滋养", "护发"], True),
            I("水解丝蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("氯化钠", ["增稠剂"]), I("柠檬酸", ["pH调节"]), I("苯甲酸钠", ["防腐剂"]),
            I("香精", ["香精"]), I("香叶醇", ["香精成分"]),
        ],
        "香氛柔顺洗发水，清洁同时滋养发丝，留香自然。",
        "带花香调的柔顺型洗发水，含硅油与山茶籽油，适合发质偏干、追求洗后顺滑与留香体验的人群。",
        cautions_tags=["sensitive_caution"], cautions_extra="含香精与香叶醇，香精过敏人群不建议使用。",
    ))
    p.append(P(
        "DEMO-P-030", "南栀 香氛修护护发素", "nanzhi", "conditioner", 59, 300,
        ["straight_coarse", "wavy", "curly", "coily", "straight_medium"], ["normal", "dry"],
        ["hydrating", "repair_damage", "frizz_control"], ["paraben"], "high", "medium",
        [
            I("水", ["溶剂"]), I("鲸蜡硬脂醇", ["增稠", "乳化稳定"]),
            I("山嵛基三甲基氯化铵", ["阳离子表面活性剂", "柔顺"]),
            I("聚二甲基硅氧烷", ["硅油", "柔顺"]),
            I("水解角蛋白", ["发丝修护", "强韧"], True),
            I("泛醇", ["保湿", "修护"], True, display="泛醇（维生素原B5）"),
            I("刺阿干树仁油", ["发丝滋养", "柔顺"], True),
            I("甘油", ["保湿"]), I("柠檬酸", ["pH调节"]), I("苯氧乙醇", ["防腐剂"]),
            I("香精", ["香精"]), I("芳樟醇", ["香精成分"]), I("香叶醇", ["香精成分"]),
        ],
        "香氛修护护发素，柔顺干枯发丝，留香持久。",
        "高香精等级的修护护发素，含硅油、水解角蛋白与刺阿干树仁油，适合发尾干枯毛躁、偏爱浓郁留香的人群。",
        cautions_tags=["sensitive_caution"], cautions_extra="香精含量较高，敏感头皮或香精过敏人群不建议使用。",
    ))

    # ---------------- 违规示例：触发自动审核拦截（不会进入推荐） ----------------
    p.append(P(
        "DEMO-P-031", "沐野 三天根治头屑洗发水（违规示例）", "muye", "shampoo", 199, 300,
        ["straight_medium"], ["oily"], ["anti_dandruff", "oil_control"], ["silicone"], "low", "medium",
        [
            I("水", ["溶剂"]), I("月桂醇聚醚硫酸酯钠", ["阴离子表面活性剂", "清洁"]),
            I("吡罗克酮乙醇胺盐", ["去屑", "抑菌"], True),
            I("香精", ["香精"]),
        ],
        "3天根治头屑，国家级配方，100%有效，彻底告别头屑。",
        "违规文案示例：用于演示审核规则对绝对化用语、医疗功效暗示的拦截，不应通过审核，也不会出现在任何推荐结果中。",
        cautions_tags=[], age_min=12,
    ))
    return p


def build_dirty_edgecases() -> list[dict[str, Any]]:
    """脏数据样例：覆盖可归一化修复、可清洗但需告警、以及必须拒绝的情况。"""
    base = {
        "brand": "澄溪（虚构演示品牌）", "brand_code": "chengxi", "category": "shampoo", "price": "39.00",
        "net_content_ml": 500, "target_hair_types": ["straight_fine"], "target_scalp_types": ["oily"],
        "efficacy_tags": ["gentle_cleanse"], "free_from": ["sulfate"], "fragrance_level": "none",
        "irritation_risk": "low", "cautions_tags": [], "claim_type": "ordinary", "claim_text": "温和清洁。",
        "registration_status": "demo_placeholder", "age_min": 12,
        "ingredients": [
            {"inci": "水", "functions": ["溶剂"]},
            {"inci": "椰油酰谷氨酸钠", "functions": ["温和清洁"], "is_key_active": True},
            "泛醇|泛醇（维生素原B5）|保湿/修护|key",
        ],
        "usage": "湿润头发后起泡按摩冲净。", "cautions": "避免入眼。",
        "description": "基础温和洗发水。", "is_demo": True, "data_source": "synthetic_demo_dataset_v1",
    }
    rows: list[dict[str, Any]] = []

    # 1 可修复：全角数字/HTML 标签/多余空白/字符串成分
    rows.append({**base, "product_uid": "EDGE-001", "name": "  澄溪 <b>氨基酸</b>　洗发水  ", "price": "￥３９．９０元",
                 "description": "<p>温和清洁，<b>无香精</b>配方。</p>", "target_hair_types": "straight_fine,straight_medium"})
    # 2 可修复：JSON 字符串数组 + 大写 free_from
    rows.append({**base, "product_uid": "EDGE-002", "name": "澄溪 清爽洗发水", "price": 45,
                 "free_from": "Sulfate、Silicone", "fragrance_level": "NONE",
                 "ingredients": "水、椰油酰谷氨酸钠、泛醇"})
    # 3 必拒：缺少名称
    rows.append({**base, "product_uid": "EDGE-003", "name": "   ", "price": 39})
    # 4 必拒：价格非法
    rows.append({**base, "product_uid": "EDGE-004", "name": "澄溪 价格错误样例", "price": "39元9角"})
    # 5 必拒：分类非法
    rows.append({**base, "product_uid": "EDGE-005", "name": "澄溪 分类错误样例", "category": "shampoo_bar"})
    # 6 必拒：成分表为空
    rows.append({**base, "product_uid": "EDGE-006", "name": "澄溪 无成分样例", "ingredients": []})
    # 7 必拒：演示商品携带购买链接
    rows.append({**base, "product_uid": "EDGE-007", "name": "澄溪 含链接样例", "purchase_url": "https://example.invalid/p/123"})
    # 8 必拒：product_uid 非法
    rows.append({**base, "product_uid": "E", "name": "澄溪 非法编号样例"})
    # 9 可修复（告警）：未知功效标签 + 文本超长
    rows.append({**base, "product_uid": "EDGE-009", "name": "澄溪 告警样例", "efficacy_tags": ["gentle_cleanse", "magic_power"],
                 "description": "长文本" * 600})
    # 10 与 EDGE-002 重复 uid（批次内去重）
    rows.append({**base, "product_uid": "EDGE-002", "name": "澄溪 重复编号样例"})
    return rows


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    products = build_products()
    uids = [p["product_uid"] for p in products]
    assert len(uids) == len(set(uids)), "product_uid 必须唯一"
    products_path = OUT_DIR / "products.v1.jsonl"
    products_path.write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in products) + "\n", encoding="utf-8"
    )
    dirty_path = OUT_DIR / "products_dirty_edgecases.jsonl"
    dirty = build_dirty_edgecases()
    dirty_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in dirty) + "\n", encoding="utf-8")

    brands = sorted({p["brand_code"] for p in products})
    manifest = {
        "dataset_id": "hairbee-reco-demo-products",
        "version_tag": "demo-products-2026.12-v1",
        "data_source": "synthetic_demo_dataset_v1",
        "is_demo": True,
        "usage_scope": "仅用于第四阶段推荐引擎演示、单元测试与答辩展示；不得作为真实商品信息使用。",
        "disclaimers": [
            "所有品牌、商品名称、价格、净含量、功效描述均为虚构演示数据，不代表任何真实在售商品；如与真实品牌名称巧合，纯属无意。",
            "所有商品均不含购买链接（purchase_url = null），数据库约束强制演示商品 purchase_url 必须为 NULL。",
            "成分表中的 INCI 名称为公开化妆品原料通用名称，仅用于演示成分解析、排除与解释逻辑；配方顺序与添加量均为虚构，不代表任何真实产品配方。",
            "功效宣称仅使用普通化妆品可宣称方向（控油、去屑、蓬松、修护、舒缓、保湿等）；DEMO-P-016 为“防脱”特殊化妆品宣称的违规/待核验样本，注册编号为 DEMO 占位符，将被审核规则拦截，不进入推荐。",
            "DEMO-P-031 为绝对化/医疗化违禁文案的违规样本，用于演示审核拦截，不会进入推荐。",
        ],
        "files": {
            "products.v1.jsonl": {
                "records": len(products),
                "expected_approved": len(products) - 2,
                "expected_rejected": 2,
                "rejected_examples": [
                    "DEMO-P-016（特殊化妆品宣称缺少可核验注册信息：SPECIAL_CLAIM_UNVERIFIED）",
                    "DEMO-P-031（绝对化/医疗化违禁文案：PROHIBITED_ADVERTISING_TERM）",
                ],
                "brands": brands,
                "categories": sorted({p["category"] for p in products}),
            },
            "products_dirty_edgecases.jsonl": {
                "records": len(dirty),
                "note": "清洗/校验单元测试样例：包含可归一化修复、可清洗告警与必须拒绝三类记录。",
            },
        },
    }
    (OUT_DIR / "DATASET_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"written {products_path} ({len(products)} records), {dirty_path} ({len(dirty)} records)")


if __name__ == "__main__":
    main()
