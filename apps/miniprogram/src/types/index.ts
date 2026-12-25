export type HairProfileId =
  | "oil_control"
  | "sensitive_care"
  | "anti_dandruff"
  | "repair_damaged"
  | "volume_balance";

export type QuestionId =
  | "scalpOil"
  | "comfort"
  | "dandruff"
  | "treatment"
  | "washFrequency"
  | "climate"
  | "stress"
  | "budget";

export type QuestionOptionValue = string;

export interface HairProfile {
  id: HairProfileId;
  name: string;
  shortName: string;
  latin: string;
  description: string;
  color: string;
  softColor: string;
  ingredientGoals: string[];
  avoidIngredients: string[];
}

export interface QuestionOption {
  value: string;
  label: string;
  hint?: string;
  effects: Partial<Record<HairProfileId, number>>;
}

export interface DiagnosisQuestion {
  id: QuestionId;
  eyebrow: string;
  title: string;
  description: string;
  options: QuestionOption[];
}

export type DiagnosisAnswers = Partial<Record<QuestionId, string>>;

export interface IngredientMatch {
  name: string;
  benefit: string;
  inci?: string;
}

export type ProductPaletteKey = "blush" | "sage" | "amber" | "oat" | "honey" | "ivory";
export type ProductShapeKey = "pump" | "apothecary" | "amber" | "tube" | "squat";

export interface ProductReview {
  id: string;
  author: string;
  persona: string;
  rating: number;
  content: string;
  date: string;
}

export interface Product {
  id: string;
  name: string;
  shortName: string;
  brand: string;
  brandEn: string;
  series: string;
  price: number;
  capacity: string;
  originalPrice?: number;
  descriptor: string;
  tags: HairProfileId[];
  ingredients: IngredientMatch[];
  caution: string;
  qualityScore: number;
  commercial?: boolean;
  visual: { palette: ProductPaletteKey; shape: ProductShapeKey };
  usage: string[];
  reviews: ProductReview[];
}

export interface Recommendation {
  product: Product;
  fitScore: number;
  reasons: string[];
  matchedIngredients: IngredientMatch[];
}

export interface ProductWithFit {
  product: Product;
  fitScore: number;
  reasons: string[];
  matchedIngredients: IngredientMatch[];
  favorite: boolean;
}

export interface IssueScore {
  key: "oil" | "sensitivity" | "flake" | "damage" | "density";
  label: string;
  score: number;
  level: string;
  summary: string;
}

export type ImageQuality = "good" | "fair" | "questionnaire_only";

export interface AiMetadata {
  isAiGenerated: boolean;
  disclosure: "ai_assisted" | "rule_engine_assisted";
  generationMethod: "vision_model" | "rule_engine";
  provider: string;
  model: string;
  promptVersion: string;
  generatedAt: string;
  confidence: number;
  schemaVersion: string;
}

export interface AnalysisReport {
  id: string;
  createdAt: string;
  score: number;
  confidence: number;
  profile: HairProfile;
  secondaryProfile: HairProfile;
  title: string;
  summary: string;
  issues: IssueScore[];
  ingredientGoals: string[];
  avoidIngredients: string[];
  recommendations: Recommendation[];
  personalizationEnabled: boolean;
  imageQuality: ImageQuality;
  disclaimer: string;
  input: DiagnosisAnswers;
  source: "mock" | "cloud";
  aiMetadata: AiMetadata;
}

export interface ReportListItem {
  id: string;
  createdAt: string;
  score: number;
  confidence: number;
  profileId: HairProfileId;
  profileName: string;
  secondaryName: string;
  primaryIssue: string;
  primaryIssueScore: number;
  primaryIssueLevel: string;
}

export type IngredientVerdict = "good" | "caution";

export interface IngredientFaq {
  id: string;
  name: string;
  inci: string;
  verdict: IngredientVerdict;
  group: string;
  short: string;
  what: string;
  note: string;
  suit: HairProfileId[];
  relatedProductIds: string[];
}

export interface Coupon {
  id: string;
  title: string;
  amount: string;
  condition: string;
  expireAt: string;
  source: string;
  used: boolean;
}

export interface CheckinRecord {
  date: string;
  day: number;
  reward: number;
}

export interface CheckinMilestone {
  day: number;
  title: string;
  desc: string;
  reward: number;
  unlocked: boolean;
  isNext: boolean;
}

export interface CheckinStatus {
  today: string;
  todayChecked: boolean;
  streak: number;
  /** 当前所处周期日（未打卡时展示“今天将进入的那一天”） */
  displayDay: number;
  cycleDay: number;
  cycleLength: number;
  progressPercent: number;
  nextReward: number;
  totalCheckins: number;
  completedCycles: number;
  milestones: CheckinMilestone[];
  week: Array<{ date: string; weekday: string; checked: boolean; isToday: boolean; isFuture: boolean }>;
}

export interface CareTask {
  key: string;
  label: string;
  hint: string;
}

export interface UserProfile {
  handle: string;
  uid: string;
  phone: string;
  member: string;
  joinedAt: string;
}

export interface ChatMessage {
  id: string;
  role: "assistant" | "user";
  text: string;
  createdAt: string;
  productIds?: string[];
  ingredientIds?: string[];
  chips?: string[];
  disclaimer?: boolean;
  link?: { label: string; to: string };
}

export interface HomeOverview {
  user: UserProfile;
  latestReport: AnalysisReport | null;
  checkin: CheckinStatus;
  beans: number;
  couponCount: number;
  favoriteCount: number;
  reportCount: number;
  recommendations: Recommendation[];
}

export interface PhotoMeta {
  name: string;
  dataUrl: string;
  isSample: boolean;
  quality: "good" | "fair";
  qualityLabel: string;
  sizeKB: number;
  /** 微信临时文件路径（remote 模式上传用；H5/示例图为空） */
  tempFilePath?: string;
  /** 拍摄角度：top=头顶/发缝，hairline=前额发际线 */
  viewType?: "top" | "hairline" | "side" | "other";
}
