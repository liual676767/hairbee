/**
 * 真实服务端适配器（/api/v1）。
 * 与 mockAdapter 实现同一 ApiClient 接口，页面组件无需感知差异。
 *
 * 端点映射（全部为冻结契约中已存在的真实端点，详见 docs/round2/E_REPORT.md）：
 * - 登录/注册：POST /auth/login|register|refresh|logout（第一阶段 JWT 权威）
 * - 首页聚合：GET /home/overview（Agent A 新增，本分支可能未就绪 → 回退到 /user-center/overview 组合）
 * - 问卷：GET /questionnaire（Agent A 新增；未就绪时明确报错，不回退到本地题库冒充真实数据）
 * - 商品：GET /products、GET /products/{id}、POST /recommendations
 * - 成分：GET /knowledge/search?kb_code=ingredient
 * - 报告：GET /user-center/reports*、GET /user-center/analyses/{id}/report
 * - 分析：POST /user-center/analyses + photos(multipart) + questionnaire + start + 轮询
 * - 打卡：GET /user-center/checkins/today、POST /user-center/checkins、GET /user-center/checkins/calendar
 * - 收藏：GET/POST/DELETE /user-center/favorites
 * - 券：GET /user-center/coupons、POST /user-center/coupons/{template_id}/claim
 * - 手机号：POST /user-center/phone/send-code + /user-center/phone/bind
 * - 顾问：GET/POST /advisor/messages（Agent B 新增；未就绪时明确报错）
 *
 * 诚实性约定：后端没有的字段（商品 reviews / qualityScore / visual 等）一律留空或用
 * 确定性规则从真实字段派生，并在注释里标明来源；绝不把 mock 数据当成真实数据返回。
 */
import { ApiError, type ApiClient, type CheckinOverview, type ProductDetailResult, type ProfileOverview } from "./types";
import { request } from "./http";
import { clearRemoteReportId, getRefreshToken, getRemoteReportId, setRemoteReportId, getStoredUser } from "./session";
import { hairProfiles } from "@/data/questionnaire";
import { store, careTasks } from "@/store";
const taskPath = "/user-center/checkins/tasks";
const readCareTasks = async () => (await request<{done:string[]}>("GET",taskPath)).done;
let active = "";
let cancelled = false;
export async function cancelAnalysis(){
  cancelled=true;
  if(active) await request("POST",active+"/cancel");
}
function checkActive(){ if(cancelled) throw Error("已取消分析"); }
import type {
  AnalysisReport,
  ChatMessage,
  CheckinMilestone,
  CheckinStatus,
  Coupon,
  DiagnosisAnswers,
  DiagnosisQuestion,
  HairProfileId,
  HomeOverview,
  ImageQuality,
  IngredientFaq,
  IssueScore,
  Product,
  ProductPaletteKey,
  ProductShapeKey,
  ProductWithFit,
  Recommendation,
  ReportListItem,
  UserProfile,
} from "@/types";

/* ============================ 通用小工具 ============================ */

type Dict = Record<string, unknown>;

const dict = (value: unknown): Dict => (value && typeof value === "object" && !Array.isArray(value) ? (value as Dict) : {});
const list = <T = unknown>(value: unknown): T[] => (Array.isArray(value) ? (value as T[]) : []);
const text = (value: unknown, fallback = ""): string => (typeof value === "string" ? value : typeof value === "number" ? String(value) : fallback);
const num = (value: unknown, fallback = 0): number => {
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : fallback;
};
const clamp = (value: number, min = 0, max = 100): number => Math.min(max, Math.max(min, Math.round(value)));

/** 不带时区的时间戳按 UTC 解析（后端统一存 UTC 的 naive datetime）。 */
const toIso = (value: unknown): string => {
  const raw = text(value);
  if (!raw) return "";
  const normalized = /[zZ]$|[+-]\d{2}:?\d{2}$/.test(raw) ? raw : `${raw.replace(" ", "T")}Z`;
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? "" : date.toISOString();
};

const dateKey = (iso: string): string => {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

const weekdayCN = ["日", "一", "二", "三", "四", "五", "六"];

/* ============================ 商品映射 ============================ */

const PALETTES: ProductPaletteKey[] = ["blush", "sage", "amber", "oat", "honey", "ivory"];
const SHAPES: ProductShapeKey[] = ["pump", "apothecary", "amber", "tube", "squat"];

/** 后端无视觉字段：按商品 id 稳定散列挑色板/瓶型，保证同一商品每次渲染一致。 */
const hashOf = (value: string): number => {
  let hash = 0;
  for (let i = 0; i < value.length; i += 1) hash = (hash * 31 + value.charCodeAt(i)) % 100000;
  return hash;
};

const visualOf = (id: string): Product["visual"] => ({
  palette: PALETTES[hashOf(id) % PALETTES.length],
  shape: SHAPES[Math.floor(hashOf(id) / 7) % SHAPES.length],
});

/** 后端 efficacy_tags → 前端画像标签（用于分类筛选与排序，纯映射，不新增事实） */
const TAG_MAP: Record<string, HairProfileId[]> = {
  oil_control: ["oil_control"],
  scalp_soothing: ["sensitive_care"],
  anti_dandruff: ["anti_dandruff"],
  repair_damage: ["repair_damaged"],
  volume: ["volume_balance"],
  hairline: ["volume_balance"],
  hair_loss_care: ["volume_balance"],
};

const tagsOf = (product: Dict): HairProfileId[] => {
  const tags = new Set<HairProfileId>();
  list<string>(product.efficacy_tags).forEach((tag) => {
    (TAG_MAP[tag] ?? []).forEach((mapped) => tags.add(mapped));
  });
  return [...tags];
};

const ingredientsOf = (product: Dict): Product["ingredients"] => {
  const raw = list<Dict>(product.ingredients);
  const source = raw.length ? raw : list<Dict>(product.key_ingredients);
  return source.slice(0, 6).map((item) => ({
    name: text(item.display_name) || text(item.inci_name) || "未标注",
    benefit: list<string>(item.functions).join("、") || text(item.note) || "配方成分",
    inci: text(item.inci_name) || undefined,
  }));
};

const capacityOf = (product: Dict): string => {
  const ml = num(product.net_content_ml, 0);
  return ml > 0 ? `${ml}ml` : text(product.category_label) || "规格未标注";
};

const brandEnOf = (product: Dict): string => {
  const code = text(product.brand_code).trim();
  return code ? code.toUpperCase() : text(product.brand);
};

const descriptorOf = (product: Dict): string => {
  const labels = list<string>(product.efficacy_labels);
  if (labels.length) return labels.slice(0, 3).join(" · ");
  return text(product.description).slice(0, 40) || text(product.category_label) || "商品描述未提供";
};

const seriesOf = (product: Dict): string => text(product.category_label) || "洗护系列";

/**
 * public_product → 前端 Product。
 * reviews 后端没有 → 空数组（页面会自然不渲染该区块）；
 * qualityScore 后端没有 → 0，并在报告里说明。
 */
const mapProduct = (raw: unknown): Product => {
  const product = dict(raw);
  const id = text(product.id) || text(product.product_uid);
  return {
    id,
    name: text(product.name) || "未命名商品",
    shortName: text(product.name).slice(0, 6) || "未命名",
    brand: text(product.brand) || "品牌未标注",
    brandEn: brandEnOf(product),
    series: seriesOf(product),
    price: Math.round(num(product.price_yuan, num(product.price_cents, 0) / 100)),
    capacity: capacityOf(product),
    originalPrice: undefined,
    descriptor: descriptorOf(product),
    tags: tagsOf(product),
    ingredients: ingredientsOf(product),
    caution: text(product.cautions) || list<string>(product.cautions_tag_labels).join("；") || "使用前请先做局部测试，头皮有破损时暂停使用。",
    qualityScore: 0,
    commercial: false,
    visual: visualOf(id),
    usage: text(product.usage)
      ? text(product.usage)
          .split(/[；;。\n]/)
          .map((step) => step.trim())
          .filter(Boolean)
      : [],
    reviews: [],
  };
};

/* ============================ 报告映射 ============================ */

/** hair_type_assessment / scalp_type 等后端枚举 → 前端五类画像（确定性映射，不编造结论） */
const profileIdOf = (raw: unknown): HairProfileId => {
  const profile = dict(raw);
  const scalp = text(profile.scalp_type);
  const dandruff = text(profile.dandruff_level);
  const oiliness = num(profile.oiliness_score, 3);
  const loss = text(profile.hair_loss_risk);
  const quality = text(profile.hair_quality);
  if (dandruff === "moderate" || dandruff === "severe") return "anti_dandruff";
  if (scalp === "sensitive") return "sensitive_care";
  if (quality === "poor" || scalp === "dry") return "repair_damaged";
  if (oiliness >= 4) return "oil_control";
  if (loss === "moderate" || loss === "high") return "volume_balance";
  return "oil_control";
};

const secondaryProfileIdOf = (primary: HairProfileId, issues: IssueScore[]): HairProfileId => {
  const ranked = [...issues].sort((a, b) => b.score - a.score);
  const issueMap: Record<IssueScore["key"], HairProfileId> = {
    oil: "oil_control",
    sensitivity: "sensitive_care",
    flake: "anti_dandruff",
    damage: "repair_damaged",
    density: "volume_balance",
  };
  const candidate = ranked.map((issue) => issueMap[issue.key]).find((id) => id !== primary);
  return candidate ?? (primary === "oil_control" ? "sensitive_care" : "oil_control");
};

const issueLevel = (score: number, labels: [string, string, string, string]): string => {
  if (score >= 78) return labels[3];
  if (score >= 58) return labels[2];
  if (score >= 35) return labels[1];
  return labels[0];
};

/** 从报告投影出的六项指标（uc_reports.metrics）反推五项信号，不改写分数含义。 */
const buildIssues = (metrics: Dict, profile: Dict): IssueScore[] => {
  const scalpHealth = num(metrics.scalp_health, 0);
  const density = num(metrics.density, 0);
  const moisture = num(metrics.moisture, 0);
  const elasticity = num(metrics.elasticity, 0);
  const shine = num(metrics.shine, 0);
  const valid = (n:unknown) => (typeof n==="number" || (typeof n==="string" && n.trim()!=="")) && Number.isFinite(Number(n)) && Number(n)>=0 && Number(n)<=100;
  const hasOil = valid(profile.oiliness_score) && Number(profile.oiliness_score)<=5;
  const available = {
    oil: valid(metrics.scalp_health) && hasOil,
    sensitivity: valid(metrics.scalp_health) && valid(metrics.frizz_control),
    flake: ["none","mild","moderate","severe"].includes(text(profile.dandruff_level)),
    damage: [metrics.moisture,metrics.elasticity,metrics.shine].every(valid),
    density: valid(metrics.density) && hasOil,
  };
  const dandruff = text(profile.dandruff_level);
  const oiliness = num(profile.oiliness_score, 3);

  const oilScore = clamp(100 - scalpHealth * 0.6 + (oiliness - 3) * 8);
  const sensitivityScore = clamp(100 - scalpHealth * 0.55 - num(metrics.frizz_control, 60) * 0.15);
  const flakeScore = clamp({ none: 18, mild: 46, moderate: 68, severe: 84 }[dandruff] ?? 30);
  const damageScore = clamp(100 - (moisture + elasticity + shine) / 3 + 12);
  const densityScore = clamp(100 - density + 10 - num(profile.oiliness_score, 3) * 2);
  const labels: Array<[string, string, string, string]> = [
    ["平衡", "轻度", "中度", "偏重"],
    ["稳定", "轻微", "中度", "明显"],
    ["少", "偶发", "常见", "明显"],
    ["健康", "轻度", "中度", "偏重"],
    ["饱满", "轻微", "中度", "明显"],
  ];
  const rows: Array<{ key: IssueScore["key"]; label: string; score: number; summary: string }> = [
    { key: "oil", label: "头皮出油", score: oilScore, summary: "来自报告的头皮健康分与出油评分投影。" },
    { key: "sensitivity", label: "头皮敏感", score: sensitivityScore, summary: "来自头皮健康分与毛躁控制的投影。" },
    { key: "flake", label: "头屑反复", score: flakeScore, summary: "来自报告头屑等级。" },
    { key: "damage", label: "发丝受损", score: damageScore, summary: "来自保湿、弹性与光泽三项指标。" },
    { key: "density", label: "细软扁塌", score: densityScore, summary: `来自密度指标（${density}）与出油评分。` },
  ];
  return rows.map((row, index) => ({
    key: row.key,
    label: row.label,
    score: row.score,
    level: issueLevel(row.score, labels[index]),
    summary: row.summary,
  })).filter(row=>available[row.key]);
};

const imageQualityOf = (report: Dict): ImageQuality => {
  const vision = dict(report.vision);
  if (!vision || Object.keys(vision).length === 0) return "questionnaire_only";
  const usable = vision.overall_usable;
  if (usable === true) return "good";
  if (usable === false) return "fair";
  return "fair";
};

const aiMetadataOf = (report: Dict, confidence: number, createdAt: string) => {
  const trace = list<Dict>(dict(report.ai_trace).agents);
  const last = trace[trace.length - 1] ?? {};
  const method = text(dict(report.ai_metadata).generation_method || report.generation_method);
  const vision = method === "vision_model";
  const rule = method === "rule_engine";
  return {
    isAiGenerated: vision ? true : rule ? false : null,
    disclosure: vision ? "ai_assisted" as const : rule ? "rule_engine_assisted" as const : "unknown" as const,
    generationMethod: vision ? "vision_model" as const : rule ? "rule_engine" as const : "unknown" as const,
    provider: text(last.provider) || "未配置",
    model: text(last.model) || "未提供",
    promptVersion: text(report.schema_version) || "1.0",
    generatedAt: createdAt,
    confidence,
    schemaVersion: text(report.schema_version) || "1.0",
  };
};

/* ============================ 打卡映射 ============================ */

const CYCLE_LENGTH = 21;

const checkinReward = (day: number): number => {
  if (day >= 21) return 80;
  if (day >= 14) return 40;
  if (day >= 7) return 20;
  if (day >= 3) return 10;
  return 5;
};

/** 由后端 today/calendar 数据构造前端 CheckinStatus（周期 21 天与后端奖励档位一致）。 */
const buildCheckinStatus = (params: {
  today: string;
  todayChecked: boolean;
  streak: number;
  totalCheckins: number;
  checkedDates: Set<string>;
}): CheckinStatus => {
  const { today, todayChecked, streak, totalCheckins, checkedDates } = params;
  const cycleDay = streak === 0 ? 0 : ((streak - 1) % CYCLE_LENGTH) + 1;
  const displayDay = todayChecked ? Math.max(cycleDay, 1) : (streak % CYCLE_LENGTH)+1;
  const nextReward = todayChecked ? checkinReward((cycleDay % CYCLE_LENGTH)+1) : checkinReward(displayDay);
  const milestones: CheckinMilestone[] = [
    { day: 7, title: "屏障观察建议", desc: "解锁头皮屏障 7 天观察清单", reward: 20 },
    { day: 14, title: "成分复盘", desc: "解锁一次成分耐受复盘模板", reward: 40 },
    { day: 21, title: "趋势复盘", desc: "完成复测后，可对比历史报告", reward: 80 },
  ].map((item) => ({
    ...item,
    unlocked: displayDay - Number(!todayChecked) >= item.day,
    isNext: !todayChecked && displayDay === item.day,
  }));

  const base = new Date(`${today}T00:00:00`);
  const week = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(base.getTime() - (6 - index) * 86400000);
    const key = dateKey(date.toISOString());
    return {
      date: key,
      weekday: weekdayCN[date.getDay()],
      checked: checkedDates.has(key),
      isToday: key === today,
      isFuture: false,
    };
  });

  return {
    today,
    todayChecked,
    streak,
    displayDay,
    cycleDay,
    cycleLength: CYCLE_LENGTH,
    progressPercent: Math.round(((displayDay - Number(!todayChecked)) / CYCLE_LENGTH) * 100),
    nextReward,
    totalCheckins,
    completedCycles: Math.floor(streak / CYCLE_LENGTH),
    milestones,
    week,
  };
};

/* ============================ 分析链路 ============================ */

/** 前端八题答案 → 第三阶段 Questionnaire（冻结契约） */
const toQuestionnaire = (answers: DiagnosisAnswers): Dict => {
  const oilMap: Record<string, string> = {
    under_12h: "very_oily",
    one_day: "oily",
    two_days: "normal",
    three_days: "dry",
  };
  const comfortMap: Record<string, { sensitivity: string; itching: string; oil: string }> = {
    comfortable: { sensitivity: "none", itching: "none", oil: "normal" },
    reactive: { sensitivity: "high", itching: "occasional", oil: "normal" },
    itchy: { sensitivity: "mild", itching: "frequent", oil: "oily" },
    greasy: { sensitivity: "none", itching: "none", oil: "very_oily" },
  };
  const dandruffMap: Record<string, string> = {
    none: "none",
    occasional: "mild",
    frequent: "moderate",
    large_flakes: "severe",
  };
  const treatmentMap: Record<string, string> = {
    none: "none",
    once: "dye",
    multiple: "perm",
    frequent: "bleach",
  };
  const washMap: Record<string, string> = {
    daily: "daily",
    alternate: "every_other_day",
    twice_week: "twice_weekly",
    weekly_or_less: "weekly_or_less",
  };
  const stressMap: Record<string, string> = { low: "low", occasional: "moderate", frequent: "high", severe: "high" };
  const budgetMap: Record<string, [number | null, number | null]> = {
    value: [null, 80],
    mid: [80, 120],
    premium: [120, 200],
    flexible: [null, null],
  };

  const comfort = comfortMap[text(answers.comfort)] ?? comfortMap.comfortable;
  const oiliness = oilMap[text(answers.scalpOil)] ?? "normal";
  const dandruff = dandruffMap[text(answers.dandruff)] ?? "none";
  const treatment = treatmentMap[text(answers.treatment)] ?? "none";
  const wash = washMap[text(answers.washFrequency)] ?? "every_other_day";
  const stress = stressMap[text(answers.stress)] ?? "moderate";
  const climate = text(answers.climate);
  const budget = budgetMap[text(answers.budget)] ?? [null, null];

  const careGoals: string[] = [];
  if (oiliness === "very_oily" || oiliness === "oily") careGoals.push("oil_control");
  if (dandruff === "moderate" || dandruff === "severe") careGoals.push("anti_dandruff");
  if (comfort.sensitivity !== "none" || climate === "seasonal") careGoals.push("scalp_soothing");
  if (treatment !== "none") careGoals.push("repair_damage");
  if (climate === "humid_hot") careGoals.push("volume");
  if (careGoals.length === 0) careGoals.push("oil_control");



  return {
    age_range: "unknown",
    gender: "prefer_not_to_say",
    hair_type: "unknown",
    scalp_oiliness: oiliness,
    wash_frequency: wash,
    dandruff,
    scalp_itching: comfort.itching,
    scalp_sensitivity: comfort.sensitivity,
    hair_loss: "unsure",
    hair_loss_duration: "unknown",
    thinning_areas: ["unknown"],
    chemical_treatment: [treatment==="none"?"none":"unknown"],
    warning_signs: ["unknown"],
    sleep_hours: "unknown",
    stress_level: stress,
    diet_pattern: "unknown",
    care_goals: [...new Set(careGoals)].slice(0, 4),
    routine_preference: "unknown",
    fragrance_preference: "unknown",
    special_conditions: ["unknown"],
    notes: "八题自述，护理方向按问卷推导，染烫频率："+answers.treatment+"，气候："+climate,
    budget_min_cny: budget[0],
    budget_max_cny: budget[1],
    intolerance_ingredients: [],
  };
};

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

const TERMINAL_STATES = new Set(["completed", "completed_degraded", "failed", "blocked_config"]);

/* ============================ 适配器 ============================ */

export const httpAdapter: ApiClient = {
  mode: "remote",

  /* ---------------- 首页聚合 ---------------- */

  async getHomeOverview(): Promise<HomeOverview> {
    try {
      const raw = await request<Dict>("GET", "/home/overview");
      return raw as unknown as HomeOverview;
    } catch (err) {
      // Agent A 的聚合端点未就绪时，用冻结契约里的既有端点组合出同样的结构（不伪造任何数据）。
      if (!(err instanceof ApiError) || err.status !== 404) throw err;
    }
    const [overview, reports, products] = await Promise.all([
      request<Dict>("GET", "/user-center/overview"),
      httpAdapter.listReports().catch(() => ({ items: [] as ReportListItem[], stats: { count: 0, average: 0, latestConfidence: 0, delta: 0 } })),
      httpAdapter.listProducts({}).catch(() => ({ items: [] as ProductWithFit[], total: 0 })),
    ]);
    const info = dict(overview);
    const stats = dict(info.stats);
    const checkinRaw = dict(info.checkin);
    const today = text(info.server_date) || dateKey(new Date().toISOString());
    const status = buildCheckinStatus({
      today,
      todayChecked: Boolean(checkinRaw.checked_in_today),
      streak: num(checkinRaw.current_streak, 0),
      totalCheckins: num(stats.checkin_days, 0),
      checkedDates: new Set([...(checkinRaw.checked_in_today ? [today] : [])]),
    });
    let latestReport: AnalysisReport | null = null;
    if (reports.items.length > 0) {
      latestReport = await httpAdapter.getReport(reports.items[0].id).then((res) => res.report).catch(() => null);
    }
    return {
      user: toUserProfile(dict(info.user)),
      latestReport,
      checkin: status,
      beans: num(stats.points_balance, 0),
      couponCount: num(stats.coupons_usable, 0),
      favoriteCount: num(stats.favorites, 0),
      reportCount: num(stats.reports, 0),
      recommendations: products.items.slice(0, 3).map((item) => ({
        product: item.product,
        fitScore: item.fitScore,
        reasons: item.reasons,
        matchedIngredients: item.matchedIngredients,
      })),
    };
  },

  /* ---------------- 问卷 ---------------- */

  async getQuestionnaire(): Promise<{ questions: DiagnosisQuestion[] }> {
    const raw = await request<Dict | DiagnosisQuestion[]>("GET", "/questionnaire");
    const questions = Array.isArray(raw) ? raw : list<DiagnosisQuestion>(dict(raw).questions);
    return { questions };
  },

  /* ---------------- 商品 ---------------- */

  async listProducts(query = {}): Promise<{ items: ProductWithFit[]; total: number }> {
    const raw = await request<Dict>("GET", "/products", {
      query: {
        keyword: query.q?.trim() || undefined,
        efficacy: query.category && query.category !== "all" ? query.category : undefined,
        page_size: 50,
      },
    });
    const items = list<Dict>(raw.items);
    const favorites = await fetchFavoriteIds();
    let mapped: ProductWithFit[] = items.map((item) => ({
      product: mapProduct(item),
      fitScore: 0,
      reasons: [],
      matchedIngredients: [],
      favorite: favorites.has(text(item.product_uid)) || favorites.has(text(item.id)),
    }));

    // 匹配度来自推荐引擎（真实评分）；未登录或引擎未就绪时保持 0 并在页面留空，不编造分数。
    const fitMap = await fetchFitScores().catch(() => new Map<string, { score: number; reasons: string[] }>());
    mapped = mapped.map((item) => {
      const fit = fitMap.get(item.product.id) ?? fitMap.get(text(item.product.shortName));
      return fit ? { ...item, fitScore: fit.score, reasons: fit.reasons } : item;
    });

    if (query.sort === "price-asc") mapped = [...mapped].sort((a, b) => a.product.price - b.product.price);
    else if (query.sort === "price-desc") mapped = [...mapped].sort((a, b) => b.product.price - a.product.price);
    else if (fitMap.size > 0) mapped = [...mapped].sort((a, b) => b.fitScore - a.fitScore);

    return { items: mapped, total: num(raw.total, mapped.length) };
  },

  async getProduct(id: string): Promise<ProductDetailResult> {
    const raw = await request<Dict>("GET", `/products/${encodeURIComponent(id)}`);
    const product = mapProduct(dict(raw.product));
    const favorites = await fetchFavoriteIds();
    const fitMap = await fetchFitScores().catch(() => new Map<string, { score: number; reasons: string[] }>());
    const fit = fitMap.get(product.id);
    const relatedRaw = await request<Dict>("GET", "/products", { query: { page_size: 4 } }).catch(() => ({ items: [] }));
    const related = list<Dict>(dict(relatedRaw).items)
      .map((item) => mapProduct(item))
      .filter((item) => item.id !== product.id)
      .slice(0, 3);
    return {
      product,
      fitScore: fit?.score ?? 0,
      reasons: fit?.reasons ?? [],
      matchedIngredients: product.ingredients.slice(0, 2).filter((item) => Boolean(item.inci)),
      favorite: favorites.has(product.id) || favorites.has(id),
      inTopThree: (fit?.score ?? 0) >= 80,
      related,
    };
  },

  /* ---------------- 成分 ---------------- */

  async listIngredients(query = {}): Promise<{ items: IngredientFaq[]; total: number }> {
    const q = (query.q ?? "").trim();
    // 后端检索要求 ≥2 字符；空搜索时展示后端知识库里的成分主题（按关键词列表逐个检索会过重，
    // 这里直接给出明确的空态说明，避免把本地题库当成真实数据）。
    if (q.length < 2) return { items: [], total: 0 };
    const raw = await request<Dict>("GET", "/knowledge/search", { query: { kb_code: "ingredient", q, top_k: 20 } });
    const results = list<Dict>(dict(raw).results);
    const items: IngredientFaq[] = results.map((item, index) => {
      const title = text(item.title) || text(item.section_path) || "成分";
      const tags = list<string>(item.tags);
      return {
        id: `kb-${text(item.chunk_id) || index}`,
        name: title.replace(/（.*?）/g, "").trim() || title,
        inci: tags.find((tag) => /^[A-Za-z][A-Za-z0-9\s-]+$/.test(tag)) ?? "",
        verdict: "good",
        group: text(item.kb_label) || "成分知识库",
        short: text(item.section_path) || text(item.kb_label) || "知识库条目",
        what: text(item.content),
        note: text(item.verification_note) || text(item.source_citation) || "内容来自已审核知识库文档。",
        suit: [],
        relatedProductIds: [],
      };
    });
    // verdict 后端无该字段：用「good」占位会让筛选失真，因此这里显式标注为全部条目来自知识库，
    // 并在报告里说明 verdict/suit 缺口；页面筛选「留意」将为 0 条（诚实留空）。
    const verdict = query.verdict && query.verdict !== "all" ? query.verdict : "";
    const filtered = verdict === "caution" ? [] : items;
    return { items: filtered, total: filtered.length };
  },

  /* ---------------- 报告 ---------------- */

  async listReports(): Promise<{ items: ReportListItem[]; stats: { count: number; average: number; latestConfidence: number; delta: number } }> {
    const raw = await request<Dict>("GET", "/user-center/reports");
    const rows = list<Dict>(raw.items);
    const items: ReportListItem[] = rows.map((row) => {
      const metrics = dict(row.metrics);
      const score = num(row.overall_score, 0);
      const issueList = buildIssues(metrics, {});
      const primary = [...issueList].sort((a, b) => b.score - a.score)[0];
      const profileId = profileIdOf({ oiliness_score: Math.max(1, Math.round(score / 20)), scalp_type: "" });
      return {
        id: text(row.id),
        createdAt: toIso(row.created_at || row.report_date),
        score,
        confidence: 0,
        profileId,
        profileName: hairProfiles[profileId].shortName,
        secondaryName: "",
        primaryIssue: primary?.label ?? "综合状态",
        primaryIssueScore: primary?.score ?? 0,
        primaryIssueLevel: primary?.level ?? "—",
      };
    });
    const count = items.length;
    const average = count ? Math.round(items.reduce((sum, item) => sum + item.score, 0) / count) : 0;
    const latestConfidence = items[0]?.confidence ?? 0;
    const delta = count > 1 ? items[0].score - items[count - 1].score : 0;
    return { items, stats: { count, average, latestConfidence, delta } };
  },

  async getReport(id?: string): Promise<{ report: AnalysisReport; isDemo: boolean }> {
    const target = id || getRemoteReportId();
    if(target?.startsWith("analysis:")){
      const raw=await request<Dict>("GET","/user-center/analyses/"+encodeURIComponent(target.slice(9))+"/report");
      return {report:{...mapAnalysisReport(dict(dict(raw.report).content),dict(raw.personal_center),dict(raw.projection)),id:target},isDemo:false};
    }
    if (target) {
      const raw = await request<Dict>("GET", `/user-center/reports/${encodeURIComponent(target)}`).catch((err: unknown) => {
        // 本地记录的查看位置可能已被服务端清理，回退到最新一份而不是直接报错
        if (!id && err instanceof ApiError && err.status === 404) return null;
        throw err;
      });
      const report = dict(raw?.report);
      if (Object.keys(report).length > 0) {
        if (text(report.id) === target) setRemoteReportId(target);
        return { report: mapAnalysisReport(report, report, {}), isDemo: false };
      }
    }
    if (id) throw new ApiError(404,"REPORT_NOT_FOUND","指定报告不存在");
    // 没有具体报告 id 时取最新一份（后端按 report_date desc 返回）
    const listRes = await request<Dict>("GET", "/user-center/reports");
    const first = list<Dict>(dict(listRes).items)[0];
    if (!first) throw new ApiError(404, "REPORT_NOT_FOUND", "还没有生成过报告，先完成一次发质检测吧");
    const raw = await request<Dict>("GET", `/user-center/reports/${encodeURIComponent(text(first.id))}`);
    const report = dict(raw.report);
    setRemoteReportId(text(report.id));
    return { report: mapAnalysisReport(report, report, {}), isDemo: false };
  },

  /* ---------------- 分析：创建 → 上传照片 → 问卷 → 启动 → 轮询 → 报告 ---------------- */

  async submitAnalysis(payload): Promise<AnalysisReport> {
    // Capture only the explicitly confirmed photo, before the first await.
    const photo = payload.hasPhoto ? store.photo : null;
    if (payload.hasPhoto && !photo?.dataUrl) throw new Error("照片已失效，请重新选择");
    cancelled=false;
    active="";
    await request("PUT","/user-center/privacy/consents/sensitive_personal_info",{body:{granted:true}});
    checkActive();
    const snapshot = await request<Dict>("POST", "/user-center/analyses", { body: {} });
    const analysisId = text(snapshot.id);
    if (!analysisId) throw new ApiError(500, "ANALYSIS_CREATE_FAILED", "服务端未返回分析任务 id");

    active="/user-center/analyses/"+encodeURIComponent(analysisId);
    if(cancelled){ await cancelAnalysis(); checkActive(); }
    const headers:Record<string,string> = photo ? {"X-Photo-Consent":"external-v1"} : {};
    for(const [i,current] of (photo?[photo,...(photo.extra??[])]:[]).entries()){
      checkActive();
      const blob = await (await fetch(current.dataUrl)).blob();
      const form = new FormData();
      form.append("file", blob, "photo.jpg");
      const uploaded=await request<Dict>("POST", `/user-center/analyses/${encodeURIComponent(analysisId)}/photos`, {
        query: { view_type: i===0?"top":"other" }, headers,
        formData: form,
      });
      if(list<Dict>(uploaded.photos).some(p=>p.quality_passed===false)) throw Error("照片未通过质检，请重新选择。已上传照片可在个人中心删除。");
    }

    await request<Dict>("PUT", `/user-center/analyses/${encodeURIComponent(analysisId)}/questionnaire`, {
      body: toQuestionnaire(payload.answers),
    });

    checkActive();
    const started = await request<Dict>("POST", `/user-center/analyses/${encodeURIComponent(analysisId)}/start`,{headers});
    let state = text(started.state);

    // 轮询任务状态（后端异步执行，最长约 90 秒）
    for (let i = 0; i < 60 && !TERMINAL_STATES.has(state); i += 1) {
      await sleep(1500);
      checkActive();
      const polled = await request<Dict>("GET", `/user-center/analyses/${encodeURIComponent(analysisId)}`);
      state = text(polled.state);
      if (TERMINAL_STATES.has(state)) break;
    }

    checkActive();
    if(!TERMINAL_STATES.has(state)) throw Error("等待超时，请查看历史任务");
    if (state === "blocked_config") {
      throw new ApiError(503, "MODEL_NOT_CONFIGURED", "AI 模型服务尚未配置，本次分析未生成报告（不会伪造结果）");
    }
    if (state === "failed") {
      throw new ApiError(500, "ANALYSIS_FAILED", "分析任务执行失败，可稍后重试");
    }

    const raw = await request<Dict>("GET", `/user-center/analyses/${encodeURIComponent(analysisId)}/report`);
    const content = dict(dict(raw.report).content);
    const personal = dict(raw.personal_center);
    if (Object.keys(content).length === 0) {
      throw new ApiError(500, "REPORT_PAYLOAD_INVALID", "报告内容为空，请稍后重试");
    }
    setRemoteReportId("analysis:"+analysisId);
    return mapAnalysisReport(content, personal, dict(raw.projection));
  },

  /* ---------------- 个人中心 ---------------- */

  async getProfileOverview(): Promise<ProfileOverview> {
    const [overview, couponsRaw, reports] = await Promise.all([
      request<Dict>("GET", "/user-center/overview"),
      request<Dict>("GET", "/user-center/coupons").catch(() => ({ my_coupons: [] })),
      request<Dict>("GET", "/user-center/reports").catch(() => ({ items: [] })),
    ]);
    const stats = dict(overview.stats);
    const checkinRaw = dict(overview.checkin);
    const today = text(overview.server_date) || dateKey(new Date().toISOString());
    const status = buildCheckinStatus({
      today,
      todayChecked: Boolean(checkinRaw.checked_in_today),
      streak: num(checkinRaw.current_streak, 0),
      totalCheckins: num(stats.checkin_days, 0),
      checkedDates: new Set([...(checkinRaw.checked_in_today ? [today] : [])]),
    });
    const reportCount = num(stats.reports, list(dict(reports).items).length);
    const target = Math.max(6, reportCount);
    const remaining = Math.max(0, target - reportCount);
    const coupons = list<Dict>(dict(couponsRaw).my_coupons).map(mapCoupon);
    return {
      user: toUserProfile(dict(overview.user)),
      beans: num(stats.points_balance, 0),
      couponCount: num(stats.coupons_usable, 0),
      coupons,
      favoriteCount: num(stats.favorites, 0),
      reportCount,
      checkin: status,
      member: {
        level: text(dict(dict(overview.membership).plan_name)) || "免费用户",
        nextLevel: "蜜享会员",
        current: Math.min(reportCount, target),
        target,
        remaining,
        hint:
          remaining > 0
            ? `再完成 ${remaining} 次检测，升级蜜享会员`
            : "已满足升级条件，会员权益以服务端记录为准",
      },
    };
  },

  async getCheckinOverview(): Promise<CheckinOverview> {
    const raw = await request<Dict>("GET", "/user-center/checkins/today");
    const today = text(raw.today) || dateKey(new Date().toISOString());
    const checkedIn = Boolean(raw.checked_in);
    const streak = num(raw.current_streak, 0);

    // 周视图：用日历端点取当月真实打卡日期
    const [year, month] = today.split("-").map(Number);
    const calendar = await request<Dict>("GET", "/user-center/checkins/calendar", {
      query: { year, month },
    }).catch(() => ({ days: [] }));
    const checkedDates = new Set(
      list<Dict>(dict(calendar).days)
        .filter((day) => Boolean(day.checked))
        .map((day) => text(day.date)),
    );
    if (checkedIn) checkedDates.add(today);
    const overview = await request<Dict>("GET","/user-center/overview").catch(()=>({} as Dict));
    const totalCheckins = num(dict(overview.stats).checkin_days, Math.max(checkedDates.size, streak));
    const done = await readCareTasks();
    const prior = new Date(today+"T12:00:00");
    prior.setDate(prior.getDate()-6);
    if(prior.getMonth()+1!==month) {
      const prev=await request<Dict>("GET","/user-center/checkins/calendar",{query:{year:prior.getFullYear(),month:prior.getMonth()+1}}).catch(()=>({} as Dict));
      for(const day of list<Dict>(prev.days)) if(day.checked) checkedDates.add(text(day.date));
    }

    const status = buildCheckinStatus({ today, todayChecked: checkedIn, streak, totalCheckins, checkedDates });
    return {
      status,
      tasks: careTasks.map(task=>({...task,done:done.includes(task.key)})),
      beans: num(raw.points_balance, 0) || 0,
      todayTip: checkedIn
        ? "今天已经打卡，明天继续保持。连续 7 / 14 / 21 天可领取额外蜜豆奖励。"
        : "每天打卡 +5 蜜豆；连续打卡 3 / 7 / 14 / 21 天可分别领取 10 / 20 / 40 / 80 蜜豆。",
    };
  },

  async checkIn() {
    const before = await request<Dict>("GET", "/user-center/checkins/today").catch(() => ({}));
    const raw = await request<Dict>("POST", "/user-center/checkins", { body: { note: "" } });
    const today = text(raw.today) || dateKey(new Date().toISOString());
    const streak = num(raw.current_streak, num(dict(before).current_streak, 0) + 1);
    const overview = await request<Dict>("GET", "/user-center/overview").catch(() => ({}));
    const serverToday = text(dict(overview).server_date) || today;
    const status = buildCheckinStatus({
      today: serverToday,
      todayChecked: true,
      streak,
      totalCheckins: num(dict(dict(overview).stats).checkin_days, streak),
      checkedDates: new Set([serverToday]),
    });
    const day = status.displayDay;
    return {
      awarded: true,
      rewardPoints: num(raw.points_awarded, 5),
      day,
      status,
      beans: num(raw.points_balance, num(dict(dict(overview).stats).points_balance, 0)),
    };
  },

  async toggleCareTask(key: string) {
    const previous = await readCareTasks();
    const done = previous.includes(key) ? previous.filter(item=>item!==key) : [...previous,key];
    return request<{done:string[]}>("PUT",taskPath,{body:{done}});
  },

  async toggleFavorite(productId: string) {
    const favoritesRaw = await request<Dict>("GET", "/user-center/favorites", { query: { item_type: "product" } });
    const rows = list<Dict>(favoritesRaw.items);
    if (!productId) throw new ApiError(422, "INVALID_PRODUCT", "商品编号不可用");
    const existing = rows.find(row => text(row.item_id) === productId || text(dict(row.meta).product_id) === productId);
    if (existing) {
      if (!text(existing.id)) throw new ApiError(422, "INVALID_FAVORITE", "收藏编号不可用");
      await request<Dict>("DELETE", `/user-center/favorites/${encodeURIComponent(text(existing.id))}`);
    } else {
      const detail = await request<Dict>("GET", `/products/${encodeURIComponent(productId)}`).catch(() => ({ product: {} }));
      const product = dict(detail.product);
      await request<Dict>("POST", "/user-center/favorites", {
        body: {
          item_type: "product",
          item_id: text(product.product_uid) || productId,
          title: text(product.name, "收藏的商品"),
          subtitle: text(product.brand),
          meta: { product_id: text(product.id) || productId },
        },
      });
    }
    const favorites = await fetchFavoriteIds();
    return { favorites: [...favorites], favorite: favorites.has(productId) };
  },

  async updatePhone(phone: string) {
    if (!/^1[3-9]\d{9}$/.test(phone)) throw new ApiError(422, "INVALID_PHONE", "请输入正确的 11 位手机号");
    const code = (typeof window !== "undefined" ? window.sessionStorage.getItem("fxm:remote:phoneCode") : null) ?? "";
    if (!/^\d{6}$/.test(code)) {
      throw new ApiError(400, "CODE_REQUIRED", "请先获取并填写 6 位短信验证码");
    }
    const raw = await request<Dict>("POST", "/user-center/phone/bind", { body: { phone, code } });
    window.sessionStorage.removeItem("fxm:remote:phoneCode");
    const user = dict(raw.user);
    return { phoneMasked: text(user.phone_masked) || `${phone.slice(0, 3)}****${phone.slice(-4)}` };
  },

  /* ---------------- 顾问 ---------------- */

  async listMessages(): Promise<{ messages: ChatMessage[]; suggestions: string[] }> {
    const raw = await request<Dict>("GET", "/advisor/messages", { headers: advisorHeaders() });
    return {
      messages: list<Dict>(raw.messages).map(mapChatMessage),
      suggestions: list<string>(raw.suggestions),
    };
  },

  async sendAdvisorMessage(text2: string): Promise<{ reply: ChatMessage }> {
    const content = text2.trim();
    if (!content) throw new ApiError(422, "EMPTY_MESSAGE", "和小蜜说点什么吧");
    const access=await request<{items?:{type:string,granted:boolean}[]}>("GET","/user-center/privacy/consents");
    if(!access.items?.some(c=>c.type==="sensitive_personal_info"&&c.granted)){
      if(!window.confirm("是否授权处理敏感信息，将本次咨询内容交外部模型分析？可在个人中心撤回。")) throw Error("未授权，消息没有发送");
      await request("PUT","/user-center/privacy/consents/sensitive_personal_info",{body:{granted:true}});
    }
    const raw = await request<Dict>("POST", "/advisor/messages", { body: { text: content }, headers: advisorHeaders() });
    return { reply: mapChatMessage(dict(raw.reply)) };
  },

  /* ---------------- 券 ---------------- */

  async claimCoupon(id: string): Promise<{ coupon: Coupon | null; beans: number }> {
    const raw = await request<Dict>("POST", `/user-center/coupons/${encodeURIComponent(id)}/claim`);
    const overview = await request<Dict>("GET", "/user-center/overview").catch(() => ({}));
    return {
      coupon: mapCoupon(dict(raw.coupon)),
      beans: num(dict(dict(overview).stats).points_balance, 0),
    };
  },
};

/* ============================ 映射函数与内部请求 ============================ */

function toUserProfile(raw: Dict): UserProfile {
  const created = text(raw.created_at);
  return {
    handle: text(raw.nickname) || text(raw.username) || "蜜友",
    uid: text(raw.user_no) || text(raw.id).slice(0, 13) || "—",
    phone: text(raw.phone) || text(raw.phone_masked),
    member: text(raw.membership_level) || "免费用户",
    joinedAt: created ? dateKey(toIso(created)) : dateKey(new Date().toISOString()),
  };
}

function mapCoupon(raw: Dict): Coupon {
  const amountCents = num(raw.amount_cents, 0);
  const minSpend = num(raw.min_spend_cents, 0);
  return {
    id: text(raw.id),
    title: text(raw.title) || "优惠券",
    amount: text(raw.coupon_type) === "discount" ? `${Math.round(amountCents / 100)} 折` : `¥${Math.round(amountCents / 100)}`,
    condition: minSpend > 0 ? `单笔满 ${Math.round(minSpend / 100)} 元可用` : text(raw.description) || "无门槛可用",
    expireAt: text(raw.expires_at).slice(0, 10),
    source: text(raw.source) || "卡包",
    used: text(raw.status) !== "unused",
  };
}

function mapChatMessage(raw: Dict): ChatMessage {
  return {
    id: text(raw.id) || `m-${Date.now()}-${Math.floor(Math.random() * 900 + 100)}`,
    role: text(raw.role) === "user" ? "user" : "assistant",
    text: text(raw.text),
    createdAt: toIso(raw.created_at ?? raw.createdAt),
    productIds: list<string>(raw.productIds),
    ingredientIds: list<string>(raw.ingredientIds),
    chips: list<string>(raw.suggestions),
    disclaimer: Boolean(raw.disclaimer),
    link: raw.link ? { label: text(dict(raw.link).label), to: text(dict(raw.link).to) } : undefined,
  };
}

/** 分析报告（第三阶段 content 或个人中心 report）→ 前端 AnalysisReport */
function mapAnalysisReport(report: Dict, personal: Dict, projection: Dict): AnalysisReport {
  const profile = dict(report.hair_profile);
  const createdAt = toIso(dict(report.subject).generated_at || personal.created_at);
  const metrics = dict(personal.metrics);
  const issues = buildIssues(metrics, profile);
  const primary = profileIdOf(profile);
  const secondary = secondaryProfileIdOf(primary, issues);
  const confidence = clamp(num(profile.confidence, 0) * 100);
  const recommendations = mapRecommendations(report, personal);
  const caution = list<string>(dict(report.product_recommendations).notices).slice(0, 1);

  return {
    id: text(personal.id) || text(report.analysis_id) || `analysis-${Date.now()}`,
    createdAt,
    score: num(personal.overall_score, 0),
    confidence,
    profile: hairProfiles[primary],
    secondaryProfile: hairProfiles[secondary],
    title: text(report.title) || text(personal.title) || "发小蜜 · 专属头皮发质分析报告",
    summary: text(profile.summary) || text(personal.summary) || text(report.disclaimer),
    issues,
    ingredientGoals: list<string>(ingredientGoalsOf(report)),
    avoidIngredients: list<string>(avoidOf(report)),
    recommendations,
    personalizationEnabled: ["moderate","severe"].includes(text(profile.dandruff_level)) ||
      ["sensitive","dry","oily"].includes(text(profile.scalp_type)) || text(profile.hair_quality)==="poor" ||
      num(profile.oiliness_score)>=4 || ["moderate","high"].includes(text(profile.hair_loss_risk)),
    imageQuality: imageQualityOf(report),
    disclaimer: text(report.disclaimer) || "本报告仅供日常护理参考，不构成医疗诊断。",
    input: {},
    source: "cloud",
    aiMetadata: aiMetadataOf(report, confidence, createdAt),
  };
}

function ingredientGoalsOf(report: Dict): string[] {
  const guidance = list<Dict>(dict(report.recommendations).ingredient_guidance);
  const goals = guidance.flatMap((item) => list<string>(item.look_for)).slice(0, 5);
  if (goals.length) return goals;
  const selected = list<Dict>(dict(report.product_recommendations).selected);
  return selected
    .flatMap((item) => list<string>(item.efficacy_tags))
    .filter((tag, index, arr) => arr.indexOf(tag) === index)
    .slice(0, 5);
}

function avoidOf(report: Dict): string[] {
  const guidance = list<Dict>(dict(report.recommendations).ingredient_guidance);
  const avoid = guidance.flatMap((item) => list<string>(item.avoid_or_limit)).slice(0, 5);
  if (avoid.length) return avoid;
  return list<string>(dict(report.recommendations).avoid_list).slice(0, 5);
}

function mapRecommendations(report: Dict, personal: Dict): Recommendation[] {
  const selected = list<Dict>(dict(report.product_recommendations).selected);
  if (selected.length > 0) {
    return selected.map((item) => {
      const product = mapProduct({
        id: text(item.product_uid),
        product_uid: text(item.product_uid),
        name: text(item.name),
        brand: text(item.brand),
        brand_code: text(item.brand_code),
        price_yuan: num(item.price_cny, num(item.price_cents, 0) / 100),
        net_content_ml: num(item.net_content_ml, 0),
        efficacy_tags: list<string>(item.efficacy_tags),
        description: list<string>(item.match_reasons)[0] ?? "",
        cautions: list<string>(item.cautions).join("；"),
      });
      return {
        product,
        fitScore: clamp(num(item.score, 0) * 100),
        reasons: list<string>(item.match_reasons).slice(0, 3),
        matchedIngredients: product.ingredients.slice(0, 2),
      };
    });
  }
  // 个人中心的历史报告只有 {title, content} 形式的建议文本，没有商品结构：
  // 返回空数组，页面会自然隐藏「小蜜优选」，而不是塞入假商品。
  void personal;
  return [];
}

export async function listFavoriteProducts():Promise<string[]> {
  const raw=await request<Dict>("GET","/user-center/favorites",{query:{item_type:"product"}});
  return [...new Set(list<Dict>(raw.items).map(row=>text(dict(row.meta).product_id)||text(row.item_id)).filter(Boolean))];
}

async function fetchFavoriteIds(): Promise<Set<string>> {
  if (!getStoredUser() && !window.localStorage.getItem("fxm:token")) return new Set();
  try {
    const raw = await request<Dict>("GET", "/user-center/favorites", { query: { item_type: "product" } });
    const rows = list<Dict>(raw.items);
    const ids = new Set<string>();
    rows.forEach((row) => {
      if(text(row.item_id)) ids.add(text(row.item_id));
      const meta = dict(row.meta);
      if (meta.product_id) ids.add(text(meta.product_id));
    });
    return ids;
  } catch {
    return new Set();
  }
}

/** 用真实推荐引擎为当前用户算一次匹配度（返回 product_uid/id → 匹配分与理由） */
async function fetchFitScores(): Promise<Map<string, { score: number; reasons: string[] }>> {
  const raw = await request<Dict>("POST", "/recommendations", {
    body: {
      user_key: "anonymous",
      profile: {},
      options: { limit: 10, include_trace: false, use_cache: true },
    },
  });
  const recs = list<Dict>(dict(raw).recommendations);
  const map = new Map<string, { score: number; reasons: string[] }>();
  recs.forEach((item) => {
    const product = dict(item.product);
    const entry = {
      score: clamp(num(item.final_score, 0) * 100),
      reasons: list<string>(item.why_recommended).slice(0, 3),
    };
    if (product.id) map.set(text(product.id), entry);
    if (product.product_uid) map.set(text(product.product_uid), entry);
  });
  return map;
}

/** 顾问会话 id：同一标签页复用，避免每次请求都新建上下文 */
export async function deleteRemoteChat(){
  await request("DELETE","/advisor/messages",{headers:advisorHeaders()});
}
function advisorHeaders(): Record<string, string> {
  if (typeof window === "undefined") return {};
  const key = "fxm:advisor:session:" + (getStoredUser()?.id || "guest");
  let sid = window.sessionStorage.getItem(key);
  if (!sid) {
    sid = typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `s-${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
    window.sessionStorage.setItem(key, sid);
  }
  return { "X-Advisor-Session": sid };
}

/** 退出登录时一并清理 remote 侧本地状态 */
export const logoutRemote = async (): Promise<void> => {
  const refreshToken = getRefreshToken();
  try {
    await request<Dict>("POST", "/auth/logout", { body: { refresh_token: refreshToken, all_devices: false } });
  } catch {
    // 令牌已失效时忽略远端错误，本地照常清理
  }
  clearRemoteReportId();
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem("fxm:advisor:session:" + (getStoredUser()?.id || "guest"));
    window.sessionStorage.removeItem("fxm:remote:phoneCode");
    window.localStorage.removeItem("fxm:remote:careTasks");
  }
};
