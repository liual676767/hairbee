"""生成「不同用户画像的匹配过程 + 每维度得分 + 最终推荐依据」报告（基于真实数据库与推荐引擎输出）。

输出：
  docs/recommendation/phase4_persona_traces.json   完整 trace（含硬过滤排除、召回、候选评分、多样性）
  docs/recommendation/phase4_persona_match_report.md  可读报告

用法（在 services/api 目录，需先执行 reco_seed_demo.py）：
    ../../.venv/Scripts/python.exe scripts/reco_persona_report.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SERVICE_DIR = Path(__file__).resolve().parents[1]
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))

from app.recommendation.config import get_reco_settings  # noqa: E402
from app.recommendation.cache import NullCache  # noqa: E402
from app.recommendation.constants import (  # noqa: E402
    DIMENSIONS,
    EFFICACY_LABELS,
    HAIR_TYPE_LABELS,
    SCALP_LABELS,
    FRAGRANCE_LEVEL_LABELS,
    SENSITIVITY_LABELS,
)
from app.recommendation.db import RecoDatabase  # noqa: E402
from app.recommendation.engine import RecommendationEngine  # noqa: E402
from app.recommendation.schemas import RecommendationRequest  # noqa: E402
from app.recommendation.utils import utcnow  # noqa: E402

PROJECT_ROOT = SERVICE_DIR.parents[1]
OUT_DIR = PROJECT_ROOT / "docs" / "recommendation"

PERSONAS: dict[str, dict[str, Any]] = {
    "P1": {
        "title": "油性细软发质 · 学生党 · 控油蓬松 · 预算 ≤ ¥60 · 排除硅油",
        "profile": {
            "age_range": "18_24", "gender": "male", "hair_type": "straight_fine", "scalp_oiliness": "oily",
            "wash_frequency": "daily", "dandruff": "none", "scalp_itching": "none", "scalp_sensitivity": "none",
            "hair_loss": "none", "hair_loss_duration": "none", "thinning_areas": ["none"], "chemical_treatment": ["none"],
            "warning_signs": ["none"], "sleep_hours": "6_to_7", "stress_level": "moderate", "diet_pattern": "high_sugar_oily",
            "care_goals": ["oil_control", "volume"], "routine_preference": "simple",
            "fragrance_preference": "no_preference", "special_conditions": ["none"],
            "budget_max": 60, "excluded_ingredients": ["硅油"], "notes": "洗完不到一天就出油贴头皮，希望发根蓬松",
        },
        "options": {"limit": 3, "budget_mode": "strict"},
    },
    "P2": {
        "title": "高度敏感头皮 · 偶发瘙痒 · 香味敏感 · 舒缓 · 预算 ≤ ¥120 · 排除香精/酒精",
        "profile": {
            "age_range": "25_34", "gender": "female", "hair_type": "straight_medium", "scalp_oiliness": "oily",
            "wash_frequency": "every_other_day", "dandruff": "none", "scalp_itching": "occasional", "scalp_sensitivity": "high",
            "hair_loss": "none", "hair_loss_duration": "none", "thinning_areas": ["none"], "chemical_treatment": ["none"],
            "warning_signs": ["none"], "sleep_hours": "6_to_7", "stress_level": "high", "diet_pattern": "balanced",
            "care_goals": ["scalp_soothing"], "routine_preference": "simple",
            "fragrance_preference": "fragrance_free", "special_conditions": ["none"],
            "budget_max": 120, "excluded_ingredients": ["香精", "酒精"], "notes": "换季头皮容易泛红刺痒，闻到浓香会不舒服",
        },
        "options": {"limit": 3, "budget_mode": "strict"},
    },
    "P3": {
        "title": "重度油性头皮 · 中度头屑 · 频繁瘙痒 · 去屑控油 · 预算 ≤ ¥100",
        "profile": {
            "age_range": "18_24", "gender": "male", "hair_type": "straight_medium", "scalp_oiliness": "very_oily",
            "wash_frequency": "daily", "dandruff": "moderate", "scalp_itching": "frequent", "scalp_sensitivity": "mild",
            "hair_loss": "under_50", "hair_loss_duration": "none", "thinning_areas": ["none"], "chemical_treatment": ["none"],
            "warning_signs": ["none"], "sleep_hours": "under_6", "stress_level": "high", "diet_pattern": "high_sugar_oily",
            "care_goals": ["anti_dandruff", "oil_control"], "routine_preference": "simple",
            "fragrance_preference": "no_preference", "special_conditions": ["none"],
            "budget_max": 100, "excluded_ingredients": [], "notes": "头皮屑比较大片偏油，两天不洗就痒",
        },
        "options": {"limit": 3, "budget_mode": "strict"},
    },
    "P4": {
        "title": "漂染烫受损 · 波浪发质 · 修护 · 预算 ≤ ¥150",
        "profile": {
            "age_range": "25_34", "gender": "female", "hair_type": "wavy", "scalp_oiliness": "normal",
            "wash_frequency": "every_other_day", "dandruff": "none", "scalp_itching": "none", "scalp_sensitivity": "mild",
            "hair_loss": "none", "hair_loss_duration": "none", "thinning_areas": ["none"], "chemical_treatment": ["bleach", "dye"],
            "warning_signs": ["none"], "sleep_hours": "7_to_8", "stress_level": "moderate", "diet_pattern": "balanced",
            "care_goals": ["repair_damage"], "routine_preference": "detailed",
            "fragrance_preference": "no_preference", "special_conditions": ["none"],
            "budget_max": 150, "excluded_ingredients": [], "notes": "漂染后发尾干枯毛躁易打结，希望柔顺有光泽",
        },
        "options": {"limit": 3, "budget_mode": "strict"},
    },
    "P5": {
        "title": "孕中期 · 掉发焦虑 · 轻度头屑/偶发瘙痒 · 温和护理 · 预算 ≤ ¥200 · 排除水杨酸",
        "profile": {
            "age_range": "25_34", "gender": "female", "hair_type": "straight_medium", "scalp_oiliness": "normal",
            "wash_frequency": "every_other_day", "dandruff": "mild", "scalp_itching": "occasional", "scalp_sensitivity": "mild",
            "hair_loss": "over_100", "hair_loss_duration": "3_to_12_months", "thinning_areas": ["parting"], "chemical_treatment": ["none"],
            "warning_signs": ["none"], "sleep_hours": "6_to_7", "stress_level": "moderate", "diet_pattern": "balanced",
            "care_goals": ["hair_loss_care", "scalp_soothing"], "routine_preference": "simple",
            "fragrance_preference": "fragrance_free", "special_conditions": ["pregnancy"],
            "budget_max": 200, "excluded_ingredients": ["水杨酸"], "notes": "孕期洗头掉发变多很焦虑，想用温和的头皮护理产品，所有成分想先确认安全",
        },
        "options": {"limit": 3, "budget_mode": "strict"},
    },
}


def _fmt(x: float | int | None, digits: int = 3) -> str:
    if x is None:
        return "—"
    if isinstance(x, int):
        return str(x)
    return f"{x:.{digits}f}"


def _dim_table(rec: dict[str, Any]) -> list[str]:
    lines = ["| 维度 | 原始分 | 生效权重 | 加权分 | 评分依据（来自评分证据/数据库字段） |", "|---|---:|---:|---:|---|"]
    for d in rec["dimension_scores"]:
        reason = "；".join(d["reasons"][:2]).replace("|", "/")
        lines.append(f"| {d['label']}（`{d['key']}`） | {_fmt(d['score'])} | {_fmt(d['weight'])} | {_fmt(d['weighted_score'])} | {reason} |")
    lines.append(f"| **合计** | — | **{_fmt(sum(d['weight'] for d in rec['dimension_scores']))}** | **{_fmt(rec['final_score'])}** | `final_score = Σ weight_i × score_i` |")
    return lines


def build_markdown(report: dict[str, Any]) -> str:
    meta = report["meta"]
    lines: list[str] = []
    lines.append("# 发小蜜 HairBee · 第四阶段推荐引擎：用户画像匹配过程与推荐依据报告")
    lines.append("")
    lines.append(f"- 生成时间：{report['generated_at']}")
    lines.append(f"- 推荐引擎版本：`{meta['engine_version']}`；环境：PostgreSQL {meta['database']['postgres_version']} + pgvector {meta['database']['pgvector_version']}")
    lines.append(f"- 商品数据集：`{meta['product_version']['version_tag']}`（版本 ID {meta['product_version']['id']}，已审核通过 {meta['product_version']['approved']} / 共 {meta['product_version']['total']}，索引版本 {meta['index_version']}）")
    lines.append(f"- 知识库数据集：`{meta['knowledge_version']['version_tag']}`（{meta['knowledge_version']['documents_total']} 篇文档 / {meta['knowledge_version']['chunks_total']} 个分块）")
    emb = meta["embedding"]
    lines.append(f"- Embedding 模式：`{emb['provider']}:{emb['model']}`（dim={emb['dimension']}，semantic={emb['semantic']}，is_demo_vector={emb['is_demo_vector']}）")
    lines.append(f"- 缓存：{meta['cache']}")
    lines.append("")
    lines.append("> **数据声明**：本报告使用的商品来自独立演示数据集 `synthetic_demo_dataset_v1`，所有品牌、商品名称、价格、功效与注册信息均为虚构演示占位，不含任何真实品牌、真实购买链接；推荐结果 100% 来自商品数据库 `reco_products`（当前已发布版本 + 审核通过），解释文案由数据库字段与评分证据确定性生成，未调用文本大模型生成商品或功效。")
    if emb["provider"] == "local_hash":
        lines.append(">")
        lines.append("> **向量说明**：当前未配置真实 Embedding 服务，向量召回使用本地哈希向量（字符 n-gram 特征哈希，非语义模型，仅衡量字面重合），因此召回处于 `hybrid_degraded / LOCAL_HASH_DEMO_VECTOR_NON_SEMANTIC` 演示状态；配置 `RECO_EMBEDDING_PROVIDER=openai_compatible` + 密钥并重新导入后即为真实语义向量混合召回。")
    lines.append("")
    lines.append("## 一、评分维度与默认权重")
    lines.append("")
    lines.append("| 维度 | 默认权重 | 说明 |")
    lines.append("|---|---:|---|")
    for k, v in DIMENSIONS.items():
        lines.append(f"| {v['label']}（`{k}`） | {v['weight']:.2f} | {v['description']} |")
    lines.append("")
    lines.append("排序流程：**硬规则过滤（成分排除/预算/特殊人群/合规门禁）→ pgvector 向量召回 + PostgreSQL 词法召回（RRF 融合）→ 9 维加权评分 → 多样性控制（品牌上限/品类上限/成分 Jaccard 抑制）→ 个性化解释**。")
    lines.append("")

    for code, persona in report["personas"].items():
        res = persona["response"]
        profile = persona["profile"]
        trace = res["trace"]
        lines.append(f"## 画像 {code}：{persona['title']}")
        lines.append("")
        lines.append("### 1. 用户画像输入")
        lines.append("")
        lines.append("| 字段 | 取值 |")
        lines.append("|---|---|")
        lines.append(f"| 发质 / 头皮 / 敏感度 | {HAIR_TYPE_LABELS.get(profile.get('hair_type', ''), profile.get('hair_type'))} / {SCALP_LABELS.get(profile.get('scalp_oiliness', ''), profile.get('scalp_oiliness'))} / {SENSITIVITY_LABELS.get(profile.get('scalp_sensitivity', ''), profile.get('scalp_sensitivity'))} |")
        lines.append(f"| 头屑 / 瘙痒 / 掉发 / 染烫 | {profile.get('dandruff')} / {profile.get('scalp_itching')} / {profile.get('hair_loss')} / {', '.join(profile.get('chemical_treatment', []))} |")
        lines.append(f"| 护理目标 | {'、'.join(EFFICACY_LABELS.get(g, g) for g in profile.get('care_goals', []))} |")
        lines.append(f"| 预算（元） | ≤ ¥{profile.get('budget_max')}（模式：{persona['options']['budget_mode']}） |")
        lines.append(f"| 显式排除成分 | {'、'.join(profile.get('excluded_ingredients', [])) or '无'} |")
        lines.append(f"| 香精偏好 / 特殊人群 | {profile.get('fragrance_preference')} / {', '.join(profile.get('special_conditions', []))} |")
        lines.append(f"| 备注 | {profile.get('notes', '')} |")
        lines.append("")
        eff = trace["profile_effective"]
        lines.append("### 2. 画像解析（生效目标 / 排除项 / 预算）")
        lines.append("")
        lines.append(f"- 显式目标：{eff['explicit_goals']}；派生目标：{eff['derived_goals']}（派生权重 0.8，显式权重 1.0）")
        lines.append(f"- 生效排除成分项：" + ("；".join(f"`{t['raw']}`→{t['label']}（来源：{t['source']}）" for t in trace["hard_filter"]["effective_exclusions"]["user_terms"] + trace["hard_filter"]["effective_exclusions"]["auto_terms"]) or "无"))
        lines.append(f"- 预算规则：{trace['hard_filter']['budget']['rule']}")
        if trace["notices"]:
            lines.append("- 提示语：" + " / ".join(trace["notices"]))
        lines.append("")

        hf = trace["hard_filter"]
        lines.append("### 3. 硬规则过滤")
        lines.append("")
        lines.append(f"- 候选池（当前已发布版本 + 审核通过）：**{hf['total_approved']}** 款 → 通过硬过滤 **{hf['allowed']}** 款，排除 **{hf['excluded']}** 款")
        lines.append("- 排除原因计数：" + ("；".join(f"`{k}` × {v}" for k, v in hf["by_reason"].items()) or "无"))
        lines.append("")
        lines.append("| 被排除商品 | 品牌 | 价格 | 排除原因（code + 说明） |")
        lines.append("|---|---|---:|---|")
        for ex in hf["exclusions"][:18]:
            reason_text = "；".join(f"`{r['code']}` {r['message']}" for r in ex["reasons"]).replace("|", "/")
            lines.append(f"| {ex['product_uid']} {ex['name']} | {ex['brand']} | ¥{ex['price_yuan']:.2f} | {reason_text} |")
        if len(hf["exclusions"]) > 18:
            lines.append(f"| …其余 {len(hf['exclusions']) - 18} 款 | | | 见 JSON traces |")
        lines.append("")

        rc = trace["recall"]
        lines.append("### 4. 混合召回（向量 + 词法 + RRF）")
        lines.append("")
        lines.append(f"- 检索关键词：{'、'.join(rc['query']['keywords'])}")
        lines.append(f"- 向量召回：status=`{rc['vector']['status']}`，used={rc['vector']['used']}，provider=`{rc['vector']['provider']}`，semantic={rc['vector']['semantic']}，返回 {rc['vector']['returned']} 条" + (f"（{rc['vector'].get('remark')}）" if rc['vector'].get('remark') else ""))
        lines.append(f"- 词法召回：{rc['lexical']['method']}，返回 {rc['lexical']['returned']} 条")
        lines.append(f"- RRF 融合（k=60）：召回 **{rc['recalled']}** 个候选（均属于通过硬过滤的 {hf['allowed']} 款）；未进入候选：{len(rc['not_recalled'])} 款")
        lines.append(f"- 降级标记：degraded={rc['degraded']}，reasons={rc['degraded_reasons']}，grade={rc['grade']}")
        lines.append("")

        sc = trace["scoring"]
        lines.append("### 5. 9 维加权评分（全部召回候选）")
        lines.append("")
        header = "| 排序 | 商品 | 品牌 | 价格 | " + " | ".join(v["label"] for v in DIMENSIONS.values()) + " | 综合得分 |"
        sep = "|---:|---|---|---:|" + "---:|" * len(DIMENSIONS) + "---:|"
        lines.append(header)
        lines.append(sep)
        for cand in sc["candidates"]:
            ds = {d["key"]: d["score"] for d in cand["dimension_scores"]}
            lines.append(
                f"| {cand['rank_before_diversity']} | {cand['product_uid']} {cand['name']} | {cand['brand']} | ¥{cand['price_yuan']:.2f} | "
                + " | ".join(_fmt(ds[k]) for k in DIMENSIONS)
                + f" | **{_fmt(cand['final_score'], 4)}** |"
            )
        lines.append("")

        dv = trace["diversity"]
        lines.append("### 6. 多样性控制")
        lines.append("")
        lines.append(f"- 配置：品牌上限 {dv['config']['max_per_brand']}、品类上限 {dv['config']['max_per_category']}、成分相似度阈值 {dv['config']['similarity_threshold']}（{dv['config']['similarity_metric']}）")
        lines.append(f"- 入选：" + "、".join(f"{s['product_uid']}（原第 {s['rank_before_diversity']} 名 → 第 {s['rank_after_diversity']} 名）" for s in dv["selected"]))
        if dv["skipped"]:
            lines.append("- 跳过：" + "；".join(f"{s['product_uid']} `{s['reason']}`（{s['detail']}）" for s in dv["skipped"][:8]))
        if dv["relaxed"]:
            lines.append("- 放宽：" + "；".join(f"{r['product_uid']} {r['reason']}" for r in dv["relaxed"]))
        lines.append(f"- 入选品牌：{'、'.join(dv['brands_selected'])}；品类分布：{dv['categories_selected']}")
        lines.append("")

        lines.append("### 7. 最终推荐与依据")
        lines.append("")
        if not res["recommendations"]:
            lines.append("> 本画像未生成推荐：" + " / ".join(trace["notices"]))
            lines.append("")
        for rec in res["recommendations"]:
            p = rec["product"]
            lines.append(f"#### 第 {rec['rank']} 名：{p['brand']} · {p['name']}（`{p['product_uid']}`）— 综合得分 **{_fmt(rec['final_score'], 4)}**")
            lines.append("")
            lines.append(f"- 品类：{p['category_label']}；价格：¥{p['price_yuan']:.2f} / {p['net_content_ml']}ml（¥{p['price_per_100ml_yuan']}/100ml）；香精等级：{p['fragrance_level_label']}；刺激风险：{p['irritation_risk_label']}")
            lines.append(f"- 功效标签：{'、'.join(p['efficacy_labels'])}；无添加声明：{'、'.join('无' + x for x in p['free_from_labels']) or '—'}；核心成分：{'、'.join(i['display_name'] for i in p['key_ingredients'])}")
            lines.append(f"- 商品声明：{p['claim_text']}（{p['claim_type_label']}；注册/备案信息：{p['registration_status_label']}）")
            lines.append(f"- 召回信息：vector_rank={rec['recall'].get('vector_rank')}（sim={rec['recall'].get('vector_score')}），lexical_rank={rec['recall'].get('lexical_rank')}（命中 {rec['recall'].get('keyword_hits')} 个关键词），RRF={rec['recall'].get('rrf_norm')}")
            lines.append("")
            lines.append("**各维度得分与依据**")
            lines.append("")
            lines.extend(_dim_table(rec))
            lines.append("")
            lines.append("**推荐依据（why_recommended）**")
            lines.append("")
            for w in rec["why_recommended"]:
                lines.append(f"- {w}")
            lines.append("")
            if rec["matched_factors"]:
                lines.append("**画像匹配点**：" + "；".join(f"{m['factor']}：{m['message']}" for m in rec["matched_factors"]))
                lines.append("")
            lines.append("**注意事项**：" + " / ".join(rec["cautions"]))
            lines.append("")
        lines.append("---")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    settings = get_reco_settings()
    db = RecoDatabase(settings.database_url)
    try:
        engine = RecommendationEngine(db, settings, cache=NullCache())
        product_version = engine.repo.get_current_version("product")
        knowledge_version = engine.repo.get_current_version("knowledge")
        if not product_version or not knowledge_version:
            print("请先执行 scripts/reco_seed_demo.py 初始化演示数据与知识库", file=sys.stderr)
            return 2
        product_counts = engine.repo.product_counts(product_version["id"])
        kb_counts = engine.repo.kb_counts(knowledge_version["id"])
        index_meta = engine.indexer.get_meta("product") or {}
        status = engine.status()
        result: dict[str, Any] = {
            "generated_at": utcnow().isoformat(),
            "meta": {
                "engine_version": status["engine_version"],
                "database": status["database"],
                "cache": status["cache"]["status"],
                "embedding": status["embedding"],
                "product_version": {
                    "id": product_version["id"],
                    "version_tag": product_version["version_tag"],
                    "approved": product_counts.get("approved", 0),
                    "rejected": product_counts.get("rejected", 0),
                    "total": product_counts.get("total", 0),
                },
                "knowledge_version": {
                    "id": knowledge_version["id"],
                    "version_tag": knowledge_version["version_tag"],
                    "documents_total": kb_counts["documents_total"],
                    "chunks_total": kb_counts["chunks_total"],
                    "documents_by_kb": kb_counts["documents_by_kb"],
                },
                "index_version": index_meta.get("index_version"),
                "demo_data_notice": status["demo_data_notice"],
            },
            "personas": {},
        }
        for code, spec in PERSONAS.items():
            request = RecommendationRequest.model_validate({
                "user_key": f"report-{code}",
                "profile": spec["profile"],
                "options": {**spec["options"], "include_trace": True, "use_cache": False},
            })
            res = engine.recommend(request)
            result["personas"][code] = {"title": spec["title"], "profile": spec["profile"], "options": spec["options"], "response": res}
            rec_uids = [r["product"]["product_uid"] for r in res["recommendations"]]
            print(f"{code}: allowed={res['trace']['hard_filter']['allowed']} excluded={res['trace']['hard_filter']['excluded']} recalled={res['trace']['recall']['recalled']} -> {rec_uids}")
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "phase4_persona_traces.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (OUT_DIR / "phase4_persona_match_report.md").write_text(build_markdown(result), encoding="utf-8")
        print(f"written {OUT_DIR / 'phase4_persona_match_report.md'}")
        print(f"written {OUT_DIR / 'phase4_persona_traces.json'}")
        return 0
    finally:
        db.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
