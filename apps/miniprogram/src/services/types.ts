import type {
  AnalysisReport,
  ChatMessage,
  CheckinStatus,
  Coupon,
  DiagnosisAnswers,
  DiagnosisQuestion,
  HomeOverview,
  ImageQuality,
  IngredientFaq,
  Product,
  ProductWithFit,
  Recommendation,
  ReportListItem,
  UserProfile,
} from "@/types";
import type { AdvisorReply } from "@/domain/advisor";

export interface ProductQuery {
  q?: string;
  category?: string;
  sort?: "match" | "price-asc" | "price-desc";
}

export interface ProductDetailResult {
  product: Product;
  fitScore: number;
  reasons: string[];
  matchedIngredients: Recommendation["matchedIngredients"];
  favorite: boolean;
  inTopThree: boolean;
  related: Product[];
}

/** 远端分析链路的照片入参（top=头顶/发缝、hairline=前额发际线，远端至少各 1 张） */
export interface AnalysisPhotoInput {
  viewType: "top" | "hairline" | "side" | "other";
  filePath?: string;
  dataUrl?: string;
  name?: string;
}

export interface AnalysisProgressEvent {
  stage: "create" | "photos" | "questionnaire" | "start" | "poll" | "report";
  detail?: string;
  photoIndex?: number;
  photoTotal?: number;
  snapshot?: any;
}

export interface SubmitAnalysisPayload {
  answers: DiagnosisAnswers;
  hasPhoto: boolean;
  photoQuality?: ImageQuality;
  /** remote 模式使用：按拍摄角度上传的照片；缺省时回退到 store.photo */
  photos?: AnalysisPhotoInput[];
  /** remote 模式进度回调：create → photos → questionnaire → start → poll → report */
  onProgress?: (event: AnalysisProgressEvent) => void;
}

export interface ProfileOverview {
  user: UserProfile;
  beans: number;
  couponCount: number;
  coupons: Coupon[];
  favoriteCount: number;
  reportCount: number;
  checkin: CheckinStatus;
  member: {
    level: string;
    nextLevel: string;
    current: number;
    target: number;
    remaining: number;
    hint: string;
  };
}

export interface CheckinOverview {
  status: CheckinStatus;
  tasks: Array<{ key: string; label: string; hint: string; done: boolean }>;
  beans: number;
  todayTip: string;
}

export interface IngredientQuery {
  q?: string;
  verdict?: "all" | "good" | "caution";
}

/**
 * 发小蜜用户端统一 API 契约（/api/v1）。
 * 真实实现见 httpAdapter.ts，本地演示实现见 mockAdapter.ts。
 * 所有方法均为 Promise，失败时抛出 ApiError（含 status / code / message）。
 */
export interface ApiClient {
  readonly mode: "mock" | "remote";
  getHomeOverview(): Promise<HomeOverview>;
  /** 八题问卷题目配置（前端不内置题目数据） */
  getQuestionnaire(): Promise<{ questions: DiagnosisQuestion[] }>;
  listProducts(query?: ProductQuery): Promise<{ items: ProductWithFit[]; total: number }>;
  getProduct(id: string): Promise<ProductDetailResult>;
  listIngredients(query?: IngredientQuery): Promise<{ items: IngredientFaq[]; total: number }>;
  listReports(): Promise<{ items: ReportListItem[]; stats: { count: number; average: number; latestConfidence: number; delta: number } }>;
  getReport(id?: string): Promise<{ report: AnalysisReport; isDemo: boolean }>;
  submitAnalysis(payload: SubmitAnalysisPayload): Promise<AnalysisReport>;
  getProfileOverview(): Promise<ProfileOverview>;
  getCheckinOverview(): Promise<CheckinOverview>;
  checkIn(): Promise<{ awarded: boolean; rewardPoints: number; day: number; status: CheckinStatus; beans: number }>;
  toggleCareTask(key: string): Promise<{ done: string[] }>;
  toggleFavorite(productId: string): Promise<{ favorites: string[]; favorite: boolean }>;
  updatePhone(phone: string): Promise<{ phoneMasked: string }>;
  listMessages(): Promise<{ messages: ChatMessage[]; suggestions: string[] }>;
  sendAdvisorMessage(text: string): Promise<{ reply: ChatMessage }>;
  claimCoupon(id: string): Promise<{ coupon: Coupon | null; beans: number }>;
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export type { AdvisorReply };
