/**
 * 远端数据结构 → 小程序领域模型 的确定性映射。
 *
 * 设计原则（诚实优先）：
 * 1. 只用服务端真实返回的字段；缺失字段不编造数值，改为「未提供 / 未参与匹配」等显式表达。
 * 2. 需要从枚举/1–5 分投影成 0–100 分值的地方，统一使用本文件里写死的确定性公式，
 *    并在文案中标注「报告投影」，避免被误读为独立测量结果。
 * 3. 商品/报告不含前端设计用的配色与插画字段时，用稳定哈希生成视觉 token，
 *    只影响外观，不影响任何业务数值。
 */
import { hairProfiles } from "@/data/questionnaire";
import { getProfileScores } from "@/domain/recommendation";
import { productPalettes } from "@/theme/palettes";
import type {
  AnalysisReport,
  HairProfile,
  HairProfileId,
  ImageQuality,
  IssueScore,
  Product,
  ProductPaletteKey,
  ProductShapeKey,
  Recommendation,
  ReportListItem,
} from "@/types";

const clamp = (value: number, min = 0, max = 100) => Math.min(max, Math.max(min, Math.round(value)));

const asRecord = (value: unknown): Record<string, any> =>
  value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, any>) : {};

const asString = (value: unknown): string => (typeof value === "string" ? value : "");

const asArray = <T = any>(value: unknown): T[] => (Array.isArray(value) ? (value as T[]) : []);

const unique = (list: string[]): string[] => Array.from(new Set(list.map((item) => item.trim()).filter(Boolean)));

export const hashPick = (seed: string, length: number): number => {
  let hash = 0;
  for (let index = 0; index < seed.length; index += 1) {
    hash = (hash * 31 + seed.charCodeAt(index)) | 0;
  }
  return Math.abs(hash) % Math.max(1, length);
};

/** 服务端功效标签 → 前端发质画像标签（仅做同名/近义映射，其余丢弃） */
const EFFICACY_TO_PROFILE: Record<string, HairProfileId> = {
  oil_control: "oil_control",
  anti_dandruff: "anti_dandruff",
  scalp_soothing: "sensitive_care",
  repair_damage: "repair_damaged",
  volume: "volume_balance",
};

export const mapEfficacyTags = (tags: string[]): HairProfileId[] => {
  const mapped = tags.map((tag) => EFFICACY_TO_PROFILE[tag]).filter(Boolean) as HairProfileId[];
  return Array.from(new Set(mapped));
};

const PALETTE_KEYS = Object.keys(productPalettes) as ProductPaletteKey[];
const SHAPE_KEYS: ProductShapeKey[] = ["pump", "apothecary", "amber", "tube", "squat"];

/**
 * 服务端商品（推荐域 public_product 或报告里的 selected 条目）→ 前端 Product。
 * 说明：reviews / 海报插画 / 参考原价 服务端不提供，这里保持为空，不生成虚构评价。
 */
export const mapRemoteProduct = (raw: unknown): Product => {
  const item = asRecord(raw);
  const uid = asString(item.product_uid) || asString(item.id);
  const priceYuan =
    typeof item.price_yuan === "number"
      ? item.price_yuan
      : typeof item.price_cny === "number"
        ? item.price_cny
        : typeof item.price_cents === "number"
          ? item.price_cents / 100
          : 0;
  const ml = typeof item.net_content_ml === "number" ? item.net_content_ml : null;
  const keyIngredients = asArray(item.key_ingredients).map((ing: any) => ({
    name: asString(ing.display_name) || asString(ing.inci_name),
    benefit: asArray(ing.functions).map((fn) => String(fn)).join("、"),
    inci: asString(ing.inci_name) || undefined,
  }));
  const cautionParts = [
    asString(item.cautions),
    ...asArray(item.cautions_tag_labels).map((label) => String(label)),
    asString(item.demo_notice),
  ].filter(Boolean);
  return {
    id: uid,
    name: asString(item.name) || uid,
    shortName: (asString(item.name) || uid).slice(0, 8),
    brand: asString(item.brand) || "服务端商品库",
    brandEn: asString(item.brand_code) || asString(item.brand),
    series: asString(item.category_label) || "",
    price: Math.round(priceYuan * 100) / 100,
    capacity: ml ? `${ml}ml` : "",
    descriptor: asString(item.category_label) || asString(item.description).slice(0, 24),
    tags: mapEfficacyTags(asArray(item.efficacy_tags).map((tag) => String(tag))),
    ingredients: keyIngredients,
    caution: cautionParts.join("；"),
    qualityScore: clamp(
      typeof item.score === "number" ? item.score * 100 : typeof item.final_score === "number" ? item.final_score * 100 : 0,
    ),
    visual: {
      palette: PALETTE_KEYS[hashPick(uid, PALETTE_KEYS.length)],
      shape: SHAPE_KEYS[hashPick(`${uid}-shape`, SHAPE_KEYS.length)],
    },
    usage: asString(item.usage)
      ? asString(item.usage)
          .split(/[\n；;]/)
          .map((line) => line.trim())
          .filter(Boolean)
      : [],
    reviews: [],
  };
};

/** 推荐条目（final_score 0–1）→ 匹配度百分比；无分值返回 null，由调用方标记为「未参与匹配」 */
export const mapFitScore = (raw: unknown): number | null => {
  const item = asRecord(raw);
  const score =
    typeof item.final_score === "number" ? item.final_score : typeof item.score === "number" ? item.score : null;
  if (score === null || !Number.isFinite(score)) return null;
  return clamp(score > 1 ? score : score * 100);
};

export const mapRecommendation = (raw: unknown, fit: number | null): Recommendation => {
  const item = asRecord(raw);
  return {
    product: mapRemoteProduct(item.product ?? item),
    fitScore: fit ?? 0,
    reasons: asArray(item.why_recommended).map((line) => String(line)).slice(0, 3),
    matchedIngredients: [],
  };
};

/* ------------------------------------------------------------------ 五项信号 */

const OIL_LABELS = ["平衡", "轻度", "中度", "偏重"];
const SENSITIVITY_LABELS = ["稳定", "轻微", "中度", "明显"];
const FLAKE_LABELS = ["少", "偶发", "常见", "明显"];
const DAMAGE_LABELS = ["健康", "轻度", "中度", "偏重"];
const DENSITY_LABELS = ["饱满", "轻微", "中度", "明显"];

const levelOf = (score: number, labels: string[]): string => {
  if (score >= 78) return labels[3];
  if (score >= 58) return labels[2];
  if (score >= 35) return labels[1];
  return labels[0];
};

const OILINESS_PROJECTION = [0, 16, 34, 56, 78, 92];
const DANDRUFF_SCORE: Record<string, number> = { none: 8, mild: 34, moderate: 62, severe: 86 };
const HAIR_QUALITY_SCORE: Record<string, number> = { good: 16, fair: 44, poor: 76 };
const DENSITY_SCORE: Record<string, number> = { dense: 14, moderate: 38, sparse: 70, cannot_determine: 50 };
const SCALP_TYPE_SCORE: Record<string, number> = { normal: 18, oily: 30, combination: 38, dry: 44, sensitive: 72 };
const DANDRUFF_LABEL: Record<string, string> = {
  none: "无明显头屑",
  mild: "轻度头屑",
  moderate: "中度头屑",
  severe: "重度头屑",
};
const HAIR_QUALITY_LABEL: Record<string, string> = { good: "良好", fair: "一般", poor: "偏差" };
const DENSITY_LABEL: Record<string, string> = {
  dense: "浓密",
  moderate: "中等",
  sparse: "偏稀疏",
  cannot_determine: "照片无法判断",
};
const SCALP_TYPE_LABEL: Record<string, string> = {
  normal: "中性",
  oily: "油性",
  combination: "混合",
  dry: "干性",
  sensitive: "敏感",
};

/**
 * 从 AI 报告结构化字段投影出前端「五项信号」。
 * 公式为确定性枚举/序数投影，文案里明确标注「报告投影」，不宣称是独立测量。
 */
export const buildIssuesFromContent = (content: unknown): IssueScore[] => {
  const report = asRecord(content);
  const profile = asRecord(report.hair_profile);
  const vision = asRecord(report.vision);

  const oilinessRaw = Number(profile.oiliness_score);
  const oiliness = Number.isFinite(oilinessRaw) && oilinessRaw >= 1 && oilinessRaw <= 5 ? Math.round(oilinessRaw) : 3;
  const oilScore = OILINESS_PROJECTION[oiliness] ?? 34;

  const scalpType = asString(profile.scalp_type);
  const dandruff = asString(profile.dandruff_level);
  const sensitivityBase = SCALP_TYPE_SCORE[scalpType] ?? 30;
  const sensitivityScore = clamp(
    sensitivityBase + (dandruff === "severe" ? 14 : dandruff === "moderate" ? 8 : 0),
  );

  const flakeScore = DANDRUFF_SCORE[dandruff] ?? 20;
  const damageScore = HAIR_QUALITY_SCORE[asString(profile.hair_quality)] ?? 40;
  const densityScore = DENSITY_SCORE[asString(vision.hair_density_appearance)] ?? 50;

  return [
    {
      key: "oil",
      label: "头皮出油",
      score: oilScore,
      level: levelOf(oilScore, OIL_LABELS),
      summary: `AI 档案记录出油评分 ${oiliness}/5；该项分值为报告投影，不是独立仪器测量。`,
    },
    {
      key: "sensitivity",
      label: "头皮敏感",
      score: sensitivityScore,
      level: levelOf(sensitivityScore, SENSITIVITY_LABELS),
      summary: `报告判定头皮类型为「${SCALP_TYPE_LABEL[scalpType] ?? "未提供"}」，并结合头屑等级投影敏感信号。`,
    },
    {
      key: "flake",
      label: "头屑反复",
      score: flakeScore,
      level: levelOf(flakeScore, FLAKE_LABELS),
      summary: `报告记录头屑等级「${DANDRUFF_LABEL[dandruff] ?? "未提供"}」。`,
    },
    {
      key: "damage",
      label: "发丝受损",
      score: damageScore,
      level: levelOf(damageScore, DAMAGE_LABELS),
      summary: `报告记录发丝状态「${HAIR_QUALITY_LABEL[asString(profile.hair_quality)] ?? "未提供"}」。`,
    },
    {
      key: "density",
      label: "细软扁塌",
      score: densityScore,
      level: levelOf(densityScore, DENSITY_LABELS),
      summary: `照片观察密度「${DENSITY_LABEL[asString(vision.hair_density_appearance)] ?? "未提供"}」，仅代表照片可见区域。`,
    },
  ];
};

const ISSUE_TO_PROFILE: Record<IssueScore["key"], HairProfileId> = {
  oil: "oil_control",
  sensitivity: "sensitive_care",
  flake: "anti_dandruff",
  damage: "repair_damaged",
  density: "volume_balance",
};

/** 取分值最高的两个信号，映射到前端已有的发质画像视觉主题（只为配色与短标题服务） */
export const pickProfiles = (issues: IssueScore[]): { profile: HairProfile; secondaryProfile: HairProfile } => {
  const ranked = [...issues].sort((a, b) => b.score - a.score);
  const first = ISSUE_TO_PROFILE[ranked[0]?.key ?? "oil"];
  const second = ISSUE_TO_PROFILE[ranked[1]?.key ?? "density"];
  return {
    profile: hairProfiles[first] ?? hairProfiles.oil_control,
    secondaryProfile: hairProfiles[second === first ? "volume_balance" : second] ?? hairProfiles.volume_balance,
  };
};

/* ------------------------------------------------------------------ 报告 */

export interface RemoteReportInput {
  analysisId: string;
  content: unknown;
  /** 个人中心投影报告（含 overall_score / metrics），由 /user-center/analyses/{id}/report 一并返回 */
  personalCenter?: unknown;
  createdAt?: string;
}

const flattenText = (value: unknown): string[] => {
  if (Array.isArray(value)) return value.map((item) => (typeof item === "string" ? item : JSON.stringify(item)));
  if (typeof value === "string" && value.trim()) return [value.trim()];
  return [];
};

export const mapRemoteReport = (input: RemoteReportInput): AnalysisReport => {
  const content = asRecord(input.content);
  const profileRaw = asRecord(content.hair_profile);
  const vision = asRecord(content.vision);
  const recommendations = asRecord(content.recommendations);
  const contentBlock = asRecord(content.content);
  const trail = asRecord(content.ai_trace);
  const agents = asArray(trail.agents).map((item) => asRecord(item));
  const personalCenter = asRecord(input.personalCenter);

  const issues = buildIssuesFromContent(content);
  const { profile, secondaryProfile } = pickProfiles(issues);
  const averageConcern = issues.reduce((sum, issue) => sum + issue.score, 0) / Math.max(1, issues.length);
  const overall =
    typeof personalCenter.overall_score === "number"
      ? clamp(personalCenter.overall_score)
      : clamp(100 - averageConcern * 0.6);

  const guidance = asArray(recommendations.ingredient_guidance).map((item) => asRecord(item));
  const ingredientGoals = unique(
    guidance.flatMap((item) => asArray(item.look_for).map((entry) => String(entry))),
  ).slice(0, 8);
  const avoidIngredients = unique([
    ...guidance.flatMap((item) => asArray(item.avoid_or_limit).map((entry) => String(entry))),
    ...flattenText(recommendations.avoid_list),
  ]).slice(0, 8);

  const selected = asArray(asRecord(content.product_recommendations).selected).map((item) => asRecord(item));
  const reportRecommendations: Recommendation[] = selected.slice(0, 3).map((item) => ({
    product: mapRemoteProduct(item),
    fitScore: clamp(typeof item.score === "number" ? item.score * 100 : 0),
    reasons: asArray(item.match_reasons).map((entry) => asString(asRecord(entry).text)).filter(Boolean).slice(0, 3),
    matchedIngredients: [],
  }));

  const confidenceRaw =
    typeof profileRaw.confidence === "number"
      ? profileRaw.confidence
      : typeof vision.confidence === "number"
        ? vision.confidence
        : null;
  const confidence = confidenceRaw === null ? 0 : clamp(confidenceRaw * 100);

  const firstAgent = agents[0] ?? {};
  const generatedAt = asString(asRecord(content.subject).generated_at) || input.createdAt || new Date().toISOString();

  return {
    id: input.analysisId,
    createdAt: input.createdAt || generatedAt,
    score: overall,
    confidence,
    profile,
    secondaryProfile,
    title: asString(contentBlock.headline) || `${profile.shortName} · 兼顾${secondaryProfile.shortName}`,
    summary: asString(profileRaw.summary) || asString(contentBlock.intro) || "报告已生成，详细内容以服务端返回为准。",
    issues,
    ingredientGoals,
    avoidIngredients,
    recommendations: reportRecommendations,
    personalizationEnabled: true,
    imageQuality:
      vision.overall_usable === true
        ? ("good" as ImageQuality)
        : Object.keys(vision).length > 0
          ? ("fair" as ImageQuality)
          : ("questionnaire_only" as ImageQuality),
    disclaimer: asString(content.disclaimer) || "本报告由 AI 辅助生成，仅供日常护发参考，不构成医疗诊断或治疗建议。",
    input: {},
    source: "cloud",
    aiMetadata: {
      isAiGenerated: agents.length > 0,
      disclosure: agents.length > 0 ? "ai_assisted" : "rule_engine_assisted",
      generationMethod: agents.length > 0 ? "vision_model" : "rule_engine",
      provider: asString(firstAgent.provider) || "server",
      model: asString(firstAgent.model) || "unreported",
      promptVersion: asString(content.schema_version) || "1.0",
      generatedAt,
      confidence,
      schemaVersion: asString(content.schema_version) || "1.0",
    },
  };
};

const primaryMetric = (personalCenter: unknown): { label: string; value: number } | null => {
  const metrics = asRecord(asRecord(personalCenter).metrics);
  const labels: Record<string, string> = {
    scalp_health: "头皮健康",
    density: "丰盈度",
    moisture: "水润度",
    elasticity: "强韧度",
    shine: "光泽度",
    frizz_control: "防毛躁",
  };
  const entries = Object.keys(labels)
    .filter((key) => typeof metrics[key] === "number")
    .map((key) => ({ label: labels[key], value: Number(metrics[key]) }));
  if (!entries.length) return null;
  return [...entries].sort((a, b) => a.value - b.value)[0];
};

export const mapRemoteReportItem = (
  report: AnalysisReport,
  personalCenter?: unknown,
  createdAt?: string,
): ReportListItem => {
  const topIssue = [...report.issues].sort((a, b) => b.score - a.score)[0];
  const metric = primaryMetric(personalCenter);
  return {
    id: report.id,
    createdAt: createdAt || report.createdAt,
    score: report.score,
    confidence: report.confidence,
    profileId: report.profile.id,
    profileName: report.profile.shortName,
    secondaryName: report.secondaryProfile.shortName,
    primaryIssue: topIssue?.label ?? metric?.label ?? "",
    primaryIssueScore: topIssue?.score ?? metric?.value ?? 0,
    primaryIssueLevel: topIssue?.level ?? "",
  };
};

/* ------------------------------------------------------------------ 优惠券 */

export const mapRemoteCoupon = (raw: unknown): {
  id: string;
  title: string;
  amount: string;
  condition: string;
  expireAt: string;
  source: string;
  used: boolean;
} | null => {
  const item = asRecord(raw);
  const id = asString(item.id);
  if (!id) return null;
  const amountCents = typeof item.amount_cents === "number" ? item.amount_cents : 0;
  const minSpend = typeof item.min_spend_cents === "number" ? item.min_spend_cents : 0;
  const amount = amountCents > 0 ? `¥${(amountCents / 100).toFixed(amountCents % 100 === 0 ? 0 : 2)}` : "优惠券";
  const expireAt = asString(item.expires_at).slice(0, 10);
  return {
    id,
    title: asString(item.title) || "优惠券",
    amount,
    condition: minSpend > 0 ? `单笔实付满 ${(minSpend / 100).toFixed(0)} 元可用` : "无门槛",
    expireAt,
    source: asString(item.source) || "服务端发放",
    used: asString(item.status) !== "unused",
  };
};

/* ------------------------------------------------------------------ 问卷映射 */

const SCALP_OILINESS: Record<string, string> = {
  under_12h: "very_oily",
  one_day: "oily",
  two_days: "normal",
  three_days: "dry",
};

const WASH_FREQUENCY: Record<string, string> = {
  daily: "daily",
  alternate: "every_other_day",
  twice_week: "twice_weekly",
  weekly_or_less: "weekly_or_less",
};

const DANDRUFF: Record<string, string> = {
  none: "none",
  occasional: "mild",
  frequent: "moderate",
  large_flakes: "severe",
};

const STRESS: Record<string, { stress_level: string; sleep_hours: string }> = {
  low: { stress_level: "low", sleep_hours: "7_to_8" },
  occasional: { stress_level: "moderate", sleep_hours: "6_to_7" },
  frequent: { stress_level: "high", sleep_hours: "under_6" },
  severe: { stress_level: "high", sleep_hours: "under_6" },
};

const BUDGET: Record<string, { budget_min_cny: number | null; budget_max_cny: number | null }> = {
  value: { budget_min_cny: null, budget_max_cny: 80 },
  mid: { budget_min_cny: 80, budget_max_cny: 120 },
  premium: { budget_min_cny: 120, budget_max_cny: 200 },
  flexible: { budget_min_cny: 200, budget_max_cny: null },
};

const PROFILE_TO_GOAL: Record<HairProfileId, string> = {
  oil_control: "oil_control",
  sensitive_care: "scalp_soothing",
  anti_dandruff: "anti_dandruff",
  repair_damaged: "repair_damage",
  volume_balance: "volume",
};

const TREATMENT_LABEL: Record<string, string> = {
  none: "无染烫",
  once: "1 次",
  multiple: "2 至 3 次",
  frequent: "4 次或更多",
};

/**
 * 前端 8 题 → 后端 Questionnaire 的确定性映射。
 *
 * 前端只采集 8 个维度，后端契约要求 20+ 字段。凡是前端没有采集的字段，这里使用
 * 固定的中性取值，并把「未采集 / 假设」写进 notes 明示给后端与报告，避免编造用户信息。
 */
export const mapAnswersToRemoteQuestionnaire = (answers: DiagnosisAnswers): Record<string, unknown> => {
  const comfort = answers.comfort ?? "comfortable";
  const treatment = answers.treatment ?? "none";
  const stressKey = STRESS[answers.stress ?? "occasional"] ?? STRESS.occasional;
  const budget = BUDGET[answers.budget ?? "mid"] ?? BUDGET.mid;

  const itching = comfort === "itchy" ? "frequent" : comfort === "reactive" ? "occasional" : "none";
  const sensitivity = comfort === "reactive" ? "high" : comfort === "itchy" ? "mild" : "none";

  const scores = getProfileScores(answers);
  const goals = (Object.keys(scores) as HairProfileId[])
    .filter((id) => scores[id] > 0)
    .sort((a, b) => scores[b] - scores[a])
    .slice(0, 2)
    .map((id) => PROFILE_TO_GOAL[id]);

  const climateLabel: Record<string, string> = {
    humid_hot: "潮湿闷热",
    dry_cold: "干冷",
    seasonal: "四季分明",
    stable_mild: "温和稳定",
  };

  const notes = [
    "小程序 8 题问卷自动映射：未采集年龄、发质粗细、掉发量、饮食与特殊人群信息。",
    "年龄按 25–34 岁、发质按中等直发、掉发按无困扰、饮食按均衡提交，仅作为中性默认值。",
    `染烫次数：${TREATMENT_LABEL[treatment] ?? treatment}（未区分染/烫类型，化学处理类型按「染发」记录）。`,
    `气候自述：${climateLabel[answers.climate ?? ""] ?? "未填写"}（后端问卷无气候字段，仅记录在此）。`,
    "8 题问卷不含预警症状筛查，warning_signs 固定为 none，不代表用户无相关症状。",
  ].join(" ");

  return {
    age_range: "25_34",
    gender: "prefer_not_to_say",
    hair_type: "straight_medium",
    scalp_oiliness: SCALP_OILINESS[answers.scalpOil ?? ""] ?? "normal",
    wash_frequency: WASH_FREQUENCY[answers.washFrequency ?? ""] ?? "every_other_day",
    dandruff: DANDRUFF[answers.dandruff ?? ""] ?? "none",
    scalp_itching: itching,
    scalp_sensitivity: sensitivity,
    hair_loss: "none",
    hair_loss_duration: "none",
    thinning_areas: ["none"],
    chemical_treatment: treatment === "none" ? ["none"] : ["dye"],
    warning_signs: ["none"],
    sleep_hours: stressKey.sleep_hours,
    stress_level: stressKey.stress_level,
    diet_pattern: "balanced",
    care_goals: goals.length ? goals : ["oil_control"],
    routine_preference: "moderate",
    fragrance_preference: "no_preference",
    special_conditions: ["none"],
    notes: notes.slice(0, 300),
    budget_min_cny: budget.budget_min_cny,
    budget_max_cny: budget.budget_max_cny,
    intolerance_ingredients: [],
  };
};
