/**
 * 真实服务端适配器（统一入口 /api/v1）。
 *
 * 与 mockAdapter 实现同一 ApiClient 接口；页面组件不感知差异。
 * 约定：
 * - BASE_URL 读取 `import.meta.env.VITE_API_BASE_URL`，默认 http://127.0.0.1:8020/api/v1
 * - Bearer Token 存放在 storage `fxm:token`（401 时清空并提示重新登录）
 * - 成功响应可能是 `{code:0,message,data,request_id}` 信封，也可能是原始对象（AI 分析路由/个人中心路由），
 *   这里统一做「有 code=0 且含 data 才拆信封」，其余原样返回。
 * - 错误响应按双形态信封解析：`{code:数字,message,error:{code,message}}` 或 `{error:{code,message}}`。
 */
import { diagnosisQuestions } from "@/data/questionnaire";
import {
  careTasks,
  maskPhone,
  store,
  toggleCareTask as toggleCareTaskLocal,
} from "@/store";
import type {
  AnalysisReport,
  ChatMessage,
  CheckinStatus,
  Coupon,
  DiagnosisAnswers,
  HomeOverview,
  IngredientFaq,
  ProductWithFit,
  ReportListItem,
  UserProfile,
} from "@/types";
import {
  mapAnswersToRemoteQuestionnaire,
  mapRemoteCoupon,
  mapRemoteProduct,
  mapRemoteReport,
  pickProfiles,
} from "./remoteMappers";
import {
  ApiError,
  type AnalysisProgressEvent,
  type ApiClient,
  type ProductDetailResult,
  type ProductQuery,
  type ProfileOverview,
  type CheckinOverview,
  type SubmitAnalysisPayload,
} from "./types";

/* ------------------------------------------------------------------ 常量与存储 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8020/api/v1").replace(/\/$/, "");
const TOKEN_KEY = "fxm:token";
const REFRESH_KEY = "fxm:token:refresh";
const USER_KEY = "fxm:user";
const ADVISOR_KEY = "fxm:advisor:session";
const LAST_ANALYSIS_KEY = "fxm:lastAnalysisId";
const POLL_INTERVAL = 2000;
const POLL_LIMIT_MS = 10 * 60 * 1000;

const read = (key: string): string => {
  try {
    const value = uni.getStorageSync(key);
    return typeof value === "string" ? value : "";
  } catch {
    return "";
  }
};

const write = (key: string, value: string): void => {
  try {
    uni.setStorageSync(key, value);
  } catch {
    // 存储不可用时保持内存态，不阻断请求
  }
};

const remove = (key: string): void => {
  try {
    uni.removeStorageSync(key);
  } catch {
    // ignore
  }
};

const notify = (message: string): void => {
  try {
    uni.showToast({ title: message, icon: "none", duration: 2400 });
  } catch {
    // 非页面上下文忽略
  }
};

export const getToken = (): string => read(TOKEN_KEY);
export const isRemoteLoggedIn = (): boolean => Boolean(getToken());

const clearSession = (): void => {
  remove(TOKEN_KEY);
  remove(REFRESH_KEY);
  remove(USER_KEY);
};

const uuid = (): string => {
  const hex = () => Math.floor((1 + Math.random()) * 0x10000).toString(16).slice(1);
  return `${hex()}${hex()}-${hex()}-4${hex().slice(1)}-${hex()}-${hex()}${hex()}${hex()}`;
};

/* ------------------------------------------------------------------ 请求基座 */

type Query = Record<string, string | number | boolean | undefined | null>;

interface RequestOptions {
  query?: Query;
  body?: unknown;
  headers?: Record<string, string>;
  /** 允许匿名请求（首页概览等 Bearer 可选端点） */
  anonymous?: boolean;
}

const buildQuery = (query?: Query): string => {
  if (!query) return "";
  const parts: string[] = [];
  Object.entries(query).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
  });
  return parts.length ? `?${parts.join("&")}` : "";
};

const unwrap = (payload: any): any => {
  if (payload && typeof payload === "object" && payload.code === 0 && Object.prototype.hasOwnProperty.call(payload, "data")) {
    return payload.data;
  }
  return payload;
};

const CODE_MESSAGES: Record<string, string> = {
  AUTH_REQUIRED: "请先登录后再操作",
  TOKEN_EXPIRED: "登录已过期，请重新登录",
  TOKEN_INVALID: "登录凭证无效，请重新登录",
  ACCOUNT_DISABLED: "账号已被停用或注销",
  FORBIDDEN: "没有权限访问该内容",
  DEMO_ONLY: "该功能仅在演示模式开放",
  NOT_FOUND: "请求的内容不存在",
  CONFLICT: "操作冲突，请刷新后重试",
  VALIDATION_ERROR: "提交内容不合法，请检查后重试",
  RATE_LIMITED: "操作太频繁，请稍后再试",
  INTERNAL_ERROR: "服务端开小差了，请稍后再试",
  SERVICE_UNAVAILABLE: "服务暂不可用，请稍后再试",
  PROVIDER_NOT_CONFIGURED: "相关服务尚未配置",
  NETWORK_ERROR: "网络连接失败，请检查网络或确认服务端已启动",
  TIMEOUT: "请求超时，请稍后重试",
};

const messageOf = (status: number, payload: any): { code: string; message: string } => {
  const rawCode = payload?.code ?? payload?.error?.code;
  const code = rawCode === undefined || rawCode === null ? `HTTP_${status}` : String(rawCode);
  const serverMessage = payload?.message || payload?.error?.message;
  const fallback =
    CODE_MESSAGES[code] ||
    (status === 0
      ? CODE_MESSAGES.NETWORK_ERROR
      : status === 404
        ? "接口不存在（404），请确认服务端版本"
        : status >= 500
          ? "服务端暂时不可用，请稍后再试"
          : "请求失败，请稍后重试");
  return { code, message: String(serverMessage || fallback) };
};

const onUnauthorized = (): void => {
  clearSession();
  notify("登录已过期，请重新登录");
};

const request = <T>(method: "GET" | "POST" | "PUT" | "DELETE", path: string, options: RequestOptions = {}): Promise<T> =>
  new Promise<T>((resolve, reject) => {
    const header: Record<string, string> = { Accept: "application/json", ...(options.headers ?? {}) };
    if (options.body !== undefined) header["Content-Type"] = "application/json";
    const token = getToken();
    if (token && !options.anonymous) header.Authorization = `Bearer ${token}`;

    uni.request({
      url: `${BASE_URL}${path}${buildQuery(options.query)}`,
      method,
      header,
      data: options.body === undefined ? undefined : options.body,
      timeout: 15000,
      success: (res) => {
        const status = res.statusCode ?? 0;
        let payload: any = res.data;
        if (typeof payload === "string") {
          try {
            payload = JSON.parse(payload);
          } catch {
            payload = null;
          }
        }
        if (status >= 200 && status < 300) {
          resolve(unwrap(payload) as T);
          return;
        }
        const { code, message } = messageOf(status, payload);
        if (status === 401) onUnauthorized();
        reject(new ApiError(status, code, message));
      },
      fail: (err) => {
        const reason = String((err as any)?.errMsg ?? "");
        if (/timeout/i.test(reason)) {
          reject(new ApiError(0, "TIMEOUT", CODE_MESSAGES.TIMEOUT));
          return;
        }
        reject(new ApiError(0, "NETWORK_ERROR", CODE_MESSAGES.NETWORK_ERROR));
      },
    });
  });

/* ------------------------------------------------------------------ 文件上传 */

interface UploadPhotoInput {
  viewType: "top" | "hairline" | "side" | "other";
  filePath?: string;
  dataUrl?: string;
  name?: string;
}

const mimeOf = (name?: string): string => {
  const ext = (name ?? "").split(".").pop()?.toLowerCase();
  if (ext === "png") return "image/png";
  if (ext === "webp") return "image/webp";
  return "image/jpeg";
};

const base64ToArrayBuffer = (base64: string): ArrayBuffer => {
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const clean = base64.replace(/[^A-Za-z0-9+/]/g, "");
  const bytes: number[] = [];
  let buffer = 0;
  let bits = 0;
  for (let index = 0; index < clean.length; index += 1) {
    const value = chars.indexOf(clean[index]);
    if (value < 0) continue;
    buffer = (buffer << 6) | value;
    bits += 6;
    if (bits >= 8) {
      bits -= 8;
      bytes.push((buffer >> bits) & 0xff);
    }
  }
  return new Uint8Array(bytes).buffer;
};

/** 把 dataUrl / 临时文件统一成 uni.uploadFile 可用的文件路径 */
const resolveUploadPath = (photo: UploadPhotoInput): string => {
  if (photo.filePath) return photo.filePath;
  const dataUrl = photo.dataUrl ?? "";
  if (!dataUrl.startsWith("data:")) return dataUrl;
  const base64 = dataUrl.slice(dataUrl.indexOf(",") + 1);
  const fs = (uni as any).getFileSystemManager?.();
  if (fs && (uni as any).env?.USER_DATA_PATH) {
    const path = `${(uni as any).env.USER_DATA_PATH}/fxm-upload-${Date.now()}-${Math.floor(Math.random() * 1000)}.jpg`;
    fs.writeFileSync(path, base64, "base64");
    return path;
  }
  // H5：把 base64 转成 Blob URL 交给 uploadFile（未真机验证，fail-closed 报错）
  if (typeof Blob !== "undefined" && typeof URL !== "undefined" && (URL as any).createObjectURL) {
    const buffer = base64ToArrayBuffer(base64);
    return URL.createObjectURL(new Blob([buffer], { type: mimeOf(photo.name) }));
  }
  throw new ApiError(422, "PHOTO_UNREADABLE", "无法读取照片文件，请重新拍摄后重试");
};

const uploadPhoto = (analysisId: string, photo: UploadPhotoInput): Promise<any> =>
  new Promise((resolve, reject) => {
    let filePath: string;
    try {
      filePath = resolveUploadPath(photo);
    } catch (err) {
      reject(err);
      return;
    }
    const header: Record<string, string> = {};
    const token = getToken();
    if (token) header.Authorization = `Bearer ${token}`;
    uni.uploadFile({
      url: `${BASE_URL}/user-center/analyses/${encodeURIComponent(analysisId)}/photos?view_type=${encodeURIComponent(photo.viewType)}`,
      filePath,
      name: "file",
      header,
      timeout: 30000,
      success: (res) => {
        let payload: any = res.data;
        if (typeof payload === "string") {
          try {
            payload = JSON.parse(payload);
          } catch {
            payload = null;
          }
        }
        const status = res.statusCode ?? 0;
        if (status >= 200 && status < 300) {
          resolve(unwrap(payload));
          return;
        }
        const { code, message } = messageOf(status, payload);
        if (status === 401) onUnauthorized();
        reject(new ApiError(status, code, message));
      },
      fail: () => reject(new ApiError(0, "NETWORK_ERROR", "照片上传失败，请检查网络后重试")),
    });
  });

/* ------------------------------------------------------------------ 分析链路 */

export interface RemoteAnalysisSnapshot {
  id: string;
  state: string;
  state_label: string;
  progress?: { percent?: number; mode?: string; steps?: Array<{ key: string; title: string; status: string; detail?: string; agent?: string | null }> };
  photos_ready?: boolean;
  missing_views?: string[];
  questionnaire_submitted?: boolean;
  missing_service_labels?: string[];
  error_code?: string | null;
  error_message?: string | null;
  can_start?: boolean;
  can_retry?: boolean;
  report_id?: string | null;
}

export class RemoteAnalysisError extends ApiError {
  state: string;
  stateLabel: string;
  rawMessage: string;
  missingServices: string[];
  snapshot: RemoteAnalysisSnapshot | null;

  constructor(status: number, code: string, message: string, snapshot: RemoteAnalysisSnapshot | null) {
    super(status, code, message);
    this.name = "RemoteAnalysisError";
    this.state = snapshot?.state ?? "";
    this.stateLabel = snapshot?.state_label ?? this.state;
    this.rawMessage = snapshot?.error_message ?? "";
    this.missingServices = snapshot?.missing_service_labels ?? [];
    this.snapshot = snapshot;
  }
}

export type AnalysisStageKey = AnalysisStageKeyType;

type AnalysisStageKeyType = AnalysisProgressEvent["stage"];

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

const isTerminal = (state: string): boolean =>
  ["completed", "completed_degraded", "blocked_config", "failed"].includes(state);

const pickPhotos = (payload: SubmitAnalysisPayload): UploadPhotoInput[] => {
  const provided = payload.photos ?? [];
  if (provided.length > 0) return provided;
  const legacy: UploadPhotoInput[] = [];
  const photo = store.photo;
  if (photo && !photo.isSample && (photo.dataUrl || photo.tempFilePath)) {
    legacy.push({ viewType: "top", filePath: photo.tempFilePath, dataUrl: photo.dataUrl, name: photo.name });
  }
  return legacy;
};

const pollUntilTerminal = async (
  analysisId: string,
  onProgress?: (event: AnalysisProgressEvent) => void,
): Promise<RemoteAnalysisSnapshot> => {
  const startedAt = Date.now();
  let last: RemoteAnalysisSnapshot | null = null;
  while (Date.now() - startedAt <= POLL_LIMIT_MS) {
    const snapshot = await request<RemoteAnalysisSnapshot>("GET", `/user-center/analyses/${encodeURIComponent(analysisId)}`);
    last = snapshot;
    onProgress?.({ stage: "poll", snapshot });
    if (isTerminal(snapshot.state)) return snapshot;
    await wait(POLL_INTERVAL);
  }
  throw new RemoteAnalysisError(
    504,
    "ANALYSIS_TIMEOUT",
    `分析超过 10 分钟仍未完成（最后状态：${last?.state_label ?? last?.state ?? "unknown"}），请稍后在历史报告查看结果`,
    last,
  );
};

const reportFromAnalysis = async (analysisId: string): Promise<AnalysisReport> => {
  const payload = await request<any>("GET", `/user-center/analyses/${encodeURIComponent(analysisId)}/report`);
  const report = payload?.report ?? payload;
  const content = report?.content ?? {};
  const result = mapRemoteReport({
    analysisId,
    content,
    personalCenter: payload?.personal_center,
    createdAt: report?.created_at,
  });
  write(LAST_ANALYSIS_KEY, analysisId);
  return result;
};

/* ------------------------------------------------------------------ 个人中心映射 */

const asArray = <T = any>(value: unknown): T[] => (Array.isArray(value) ? (value as T[]) : []);
const asRecord = (value: unknown): Record<string, any> =>
  value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, any>) : {};

const dateKey = (date: Date): string => {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

const shift = (date: Date, days: number): Date => {
  const next = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  next.setDate(next.getDate() + days);
  return next;
};

const mapUser = (raw: unknown): UserProfile => {
  const user = asRecord(raw);
  const id = user.id ?? user.user_no ?? "";
  return {
    handle: String(user.nickname || user.username || "小蜜用户"),
    uid: String(user.username || user.user_no || id).slice(0, 24),
    phone: String(user.phone_masked || ""),
    member: String(user.membership_level || user.plan_name || "普通会员"),
    joinedAt: String(user.created_at || "").slice(0, 10),
  };
};

const MILESTONE_TITLES: Record<number, { title: string; desc: string }> = {
  3: { title: "初见成效", desc: "连续打卡 3 天，头皮开始适应新的节奏" },
  7: { title: "屏障观察建议", desc: "解锁头皮屏障 7 天观察清单" },
  14: { title: "成分复盘", desc: "解锁一次成分耐受复盘模板" },
  21: { title: "趋势证书", desc: "生成 21 天发质趋势证书" },
};

interface CalendarPayload {
  days?: Array<{ date: string; checked: boolean }>;
}

const fetchCalendarDays = async (today: Date): Promise<Record<string, boolean>> => {
  const months: Array<{ year: number; month: number }> = [{ year: today.getFullYear(), month: today.getMonth() + 1 }];
  if (today.getDate() <= 6) {
    const prev = new Date(today.getFullYear(), today.getMonth() - 1, 1);
    months.push({ year: prev.getFullYear(), month: prev.getMonth() + 1 });
  }
  const result: Record<string, boolean> = {};
  for (const item of months) {
    const payload = await request<CalendarPayload>("GET", "/user-center/checkins/calendar", {
      query: { year: item.year, month: item.month },
    });
    asArray(payload?.days).forEach((day) => {
      if (day?.date && day.checked) result[day.date] = true;
    });
  }
  return result;
};

const buildCheckinStatus = (
  todayPayload: any,
  checkedDays: Record<string, boolean>,
  totalCheckins: number,
  now = new Date(),
): CheckinStatus => {
  const today = String(todayPayload?.today || dateKey(now));
  const todayChecked = Boolean(todayPayload?.checked_in);
  const streak = Number(todayPayload?.current_streak || 0);
  const cycleDay = streak === 0 ? 0 : ((streak - 1) % 21) + 1;
  const displayDay = Math.min(todayChecked ? Math.max(cycleDay, 1) : streak + 1, 21);
  const tiers = asArray(todayPayload?.rewards?.tiers);
  const tiersByDay: Record<number, any> = {};
  tiers.forEach((tier) => {
    tiersByDay[Number(tier.milestone)] = tier;
  });
  const milestones = [3, 7, 14, 21]
    .filter((day) => tiersByDay[day])
    .map((day) => {
      const tier = tiersByDay[day];
      return {
        day,
        title: MILESTONE_TITLES[day]?.title ?? `连续 ${day} 天`,
        desc: MILESTONE_TITLES[day]?.desc ?? "",
        reward: Number(tier.points || 0),
        unlocked: streak >= day,
        isNext: !todayChecked && displayDay === day && streak < day,
      };
    });
  const nextReward = (() => {
    const target = todayChecked ? Math.min(cycleDay + 1, 21) : displayDay;
    const tier = tiersByDay[target];
    return tier && streak < target ? Number(tier.points || 0) : Number(todayPayload?.base_points || 5);
  })();
  const week = Array.from({ length: 7 }, (_, index) => {
    const date = shift(now, index - 6);
    const key = dateKey(date);
    return {
      date: key,
      weekday: ["日", "一", "二", "三", "四", "五", "六"][date.getDay()],
      checked: Boolean(checkedDays[key]),
      isToday: key === dateKey(now),
      isFuture: false,
    };
  });
  return {
    today,
    todayChecked,
    streak,
    displayDay,
    cycleDay,
    cycleLength: 21,
    progressPercent: Math.round((displayDay / 21) * 100),
    nextReward,
    totalCheckins,
    completedCycles: Math.floor(streak / 21),
    milestones,
    week,
  };
};

const fetchFavorites = async (): Promise<{ ids: string[]; rows: Array<{ id: string; item_id: string }> }> => {
  if (!isRemoteLogin()) {
    // remote 未登录：清掉本地演示收藏，避免把 mock 收藏显示成账号收藏
    store.favorites = [];
    return { ids: [], rows: [] };
  }
  try {
    const payload = await request<any>("GET", "/user-center/favorites", { query: { item_type: "product" } });
    const rows = asArray(payload?.items).map((item: any) => ({
      id: String(item.id),
      item_id: String(item.item_id),
    }));
    const ids = rows.map((row) => row.item_id);
    // 以服务端收藏为准同步到本地响应式 store（页面用于渲染收藏态）
    store.favorites = ids;
    return { ids, rows };
  } catch {
    return { ids: [], rows: [] };
  }
};

const isRemoteLogin = (): boolean => Boolean(getToken());

/* ------------------------------------------------------------------ 认证 */

export interface RemoteUser {
  id?: string;
  username?: string;
  nickname?: string;
  phone_masked?: string;
  membership_level?: string;
  created_at?: string;
  [key: string]: any;
}

const persistSession = (data: any): RemoteUser => {
  const token = data?.token ?? data ?? {};
  const accessToken = String(token.access_token || data?.access_token || "");
  const refreshToken = String(token.refresh_token || data?.refresh_token || "");
  if (!accessToken) {
    throw new ApiError(500, "AUTH_RESPONSE_INVALID", "登录响应缺少 access_token，无法建立登录态");
  }
  write(TOKEN_KEY, accessToken);
  if (refreshToken) write(REFRESH_KEY, refreshToken);
  const user: RemoteUser = data?.user ?? {};
  write(USER_KEY, JSON.stringify(user));
  return user;
};

export const remoteAuth = {
  isLoggedIn: isRemoteLogin,
  getUser(): RemoteUser | null {
    const raw = read(USER_KEY);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as RemoteUser;
    } catch {
      return null;
    }
  },
  profile(): UserProfile | null {
    const user = this.getUser();
    return user ? mapUser(user) : null;
  },
  async login(account: string, password: string): Promise<RemoteUser> {
    const data = await request<any>("POST", "/auth/login", { body: { account: account.trim(), password }, anonymous: true });
    return persistSession(data);
  },
  async register(payload: { account: string; password: string; nickname: string }): Promise<RemoteUser> {
    const data = await request<any>("POST", "/auth/register", {
      body: { ...payload, consent_privacy: true },
      anonymous: true,
    });
    return persistSession(data);
  },
  async loginWithWechat(): Promise<RemoteUser> {
    const code = await new Promise<string>((resolve, reject) => {
      uni.login({
        provider: "weixin",
        success: (res) => resolve(String((res as any)?.code ?? "")),
        fail: () => reject(new ApiError(0, "WECHAT_LOGIN_CANCELLED", "未获取到微信登录凭证")),
      } as any);
    });
    if (!code) throw new ApiError(0, "WECHAT_LOGIN_CANCELLED", "未获取到微信登录凭证");
    const data = await request<any>("POST", "/auth/wechat", { body: { code }, anonymous: true });
    return persistSession(data);
  },
  async logout(): Promise<void> {
    const refreshToken = read(REFRESH_KEY);
    try {
      await request("POST", "/auth/logout", { body: refreshToken ? { refresh_token: refreshToken } : {} });
    } catch {
      // 服务端吊销失败也要清本地登录态，避免卡在无法退出的状态
    } finally {
      clearSession();
    }
  },
  async me(): Promise<RemoteUser | null> {
    if (!isRemoteLogin()) return null;
    try {
      const payload = await request<any>("GET", "/auth/me");
      const user = payload?.user ?? payload;
      if (user && typeof user === "object") write(USER_KEY, JSON.stringify(user));
      return user as RemoteUser;
    } catch {
      return null;
    }
  },
};

/* ------------------------------------------------------------------ Adapter */

const advisorSessionId = (): string => {
  const existing = read(ADVISOR_KEY);
  if (existing) return existing;
  const created = uuid();
  write(ADVISOR_KEY, created);
  return created;
};

const mapServerMessage = (raw: unknown, index: number): ChatMessage => {
  const item = asRecord(raw);
  return {
    id: String(item.id || `srv-${index}-${Date.now()}`),
    role: item.role === "user" ? "user" : "assistant",
    text: String(item.text || ""),
    createdAt: String(item.createdAt || item.created_at || new Date().toISOString()),
    productIds: asArray(item.productIds).map((id) => String(id)),
    ingredientIds: asArray(item.ingredientIds).map((id) => String(id)),
    chips: asArray(item.chips || item.suggestions).map((text) => String(text)),
    disclaimer: Boolean(item.disclaimer),
    link: item.link && item.link.to ? { label: String(item.link.label || "查看详情"), to: String(item.link.to) } : undefined,
  };
};

const mapReportDetail = (detail: any, id: string): AnalysisReport => {
  const metrics = asRecord(detail?.metrics);
  const issues: AnalysisReport["issues"] = [];
  const metricMap: Array<{ key: "oil" | "sensitivity" | "flake" | "damage" | "density"; label: string; metric: string }> = [
    { key: "oil", label: "头皮出油", metric: "scalp_health" },
    { key: "sensitivity", label: "头皮敏感", metric: "frizz_control" },
    { key: "flake", label: "头屑反复", metric: "moisture" },
    { key: "damage", label: "发丝受损", metric: "elasticity" },
    { key: "density", label: "细软扁塌", metric: "density" },
  ];
  metricMap.forEach((item) => {
    const raw = Number(metrics[item.metric]);
    const score = Number.isFinite(raw) ? Math.max(0, Math.min(100, 100 - raw)) : 0;
    issues.push({
      key: item.key,
      label: item.label,
      score,
      level: score >= 58 ? "需留意" : score >= 35 ? "轻度" : "稳定",
      summary: `个人中心投影指标「${item.metric}」= ${Number.isFinite(raw) ? raw : "未提供"}（分值越高越好；此处按 100 − 指标 反推关注度）。`,
    });
  });
  const { profile, secondaryProfile } = pickProfiles(issues);
  const recommendations: AnalysisReport["recommendations"] = [];
  return {
    id,
    createdAt: String(detail?.created_at || detail?.report_date || new Date().toISOString()),
    score: Number(detail?.overall_score || 0),
    confidence: 0,
    profile,
    secondaryProfile,
    title: String(detail?.title || "个人中心报告"),
    summary: String(detail?.summary || "该报告来自个人中心投影，仅包含六项指标与建议摘要。"),
    issues,
    ingredientGoals: [],
    avoidIngredients: [],
    recommendations,
    personalizationEnabled: false,
    imageQuality: "questionnaire_only",
    disclaimer: "该报告为个人中心投影摘要，完整 AI 报告请以检测详情为准；仅供日常护理参考，不构成医疗诊断。",
    input: {},
    source: "cloud",
    aiMetadata: {
      isAiGenerated: false,
      disclosure: "rule_engine_assisted",
      generationMethod: "rule_engine",
      provider: "personal-center",
      model: "projection",
      promptVersion: "projection-v1",
      generatedAt: String(detail?.created_at || new Date().toISOString()),
      confidence: 0,
      schemaVersion: "projection-v1",
    },
  };
};

export const httpAdapter: ApiClient = {
  mode: "remote",

  async getHomeOverview(): Promise<HomeOverview> {
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "请先在个人中心登录，登录后可同步报告、打卡与收藏");
    }
    try {
      const payload = await request<any>("GET", "/home/overview", { anonymous: true });
      const raw = asRecord(payload);
      const latestRaw = raw.latestReport;
      let latestReport: AnalysisReport | null = null;
      if (latestRaw) {
        if (asRecord(latestRaw).profile && asRecord(latestRaw).issues) {
          latestReport = latestRaw as AnalysisReport;
        } else {
          latestReport = mapRemoteReport({
            analysisId: String(asRecord(latestRaw).id || "latest"),
            content: asRecord(latestRaw).content ?? latestRaw,
            personalCenter: latestRaw,
          });
        }
      }
      return {
        user: mapUser(raw.user ?? remoteAuth.getUser()),
        latestReport,
        checkin: raw.checkin as CheckinStatus,
        beans: Number(raw.beans ?? 0),
        couponCount: Number(raw.couponCount ?? 0),
        favoriteCount: Number(raw.favoriteCount ?? 0),
        reportCount: Number(raw.reportCount ?? 0),
        recommendations: asArray(raw.recommendations).map((item: any) => ({
          product: mapRemoteProduct(item.product ?? item),
          fitScore: Math.round(Number(item.fitScore ?? (item.final_score ?? 0) * 100) || 0),
          reasons: asArray(item.reasons || item.why_recommended).map((line) => String(line)),
          matchedIngredients: [],
        })),
      };
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        // 聚合概览端点未上线：用个人中心真实数据降级，不伪造推荐
        const profile = await httpAdapter.getProfileOverview();
        return {
          user: profile.user,
          latestReport: null,
          checkin: profile.checkin,
          beans: profile.beans,
          couponCount: profile.couponCount,
          favoriteCount: profile.favoriteCount,
          reportCount: profile.reportCount,
          recommendations: [],
        };
      }
      throw err;
    }
  },

  async getQuestionnaire() {
    try {
      const payload = await request<any>("GET", "/questionnaire", { anonymous: true });
      const questions = asArray(payload?.questions);
      if (questions.length > 0) {
        return { questions: questions as any };
      }
    } catch (err) {
      if (!(err instanceof ApiError && (err.status === 404 || err.status === 0))) throw err;
      // 服务端问卷端点未上线时使用前端内置的同一份 8 题配置（静态配置，非用户数据）
    }
    return { questions: diagnosisQuestions.map((item) => ({ ...item, options: item.options.map((opt) => ({ ...opt })) })) };
  },

  async listProducts(query: ProductQuery = {}) {
    const favorites = await fetchFavorites();
    const efficacy = query.category && query.category !== "all" ? categoryToEfficacy(query.category) : "";
    const payload = await request<any>("GET", "/products", {
      query: { keyword: query.q || undefined, efficacy: efficacy || undefined, page_size: 100 },
      anonymous: true,
    });
    const items = asArray(payload?.items).map((raw: any) => ({
      product: mapRemoteProduct(raw),
      fitScore: 0,
      reasons: [] as string[],
      matchedIngredients: [],
      favorite: favorites.ids.includes(String(raw.product_uid ?? raw.id)),
    }));
    const sorted = [...items];
    if (query.sort === "price-asc") sorted.sort((a, b) => a.product.price - b.product.price);
    if (query.sort === "price-desc") sorted.sort((a, b) => b.product.price - a.product.price);
    return { items: sorted as ProductWithFit[], total: Number(payload?.total ?? sorted.length) };
  },

  async getProduct(id: string): Promise<ProductDetailResult> {
    const payload = await request<any>("GET", `/products/${encodeURIComponent(id)}`, { anonymous: true });
    const raw = asRecord(payload?.product ?? payload);
    const product = mapRemoteProduct(raw);
    const favorites = await fetchFavorites();
    const relatedPayload = await request<any>("GET", "/products", {
      query: {
        efficacy: asArray(raw.efficacy_tags)[0] || undefined,
        page_size: 4,
      },
      anonymous: true,
    }).catch(() => ({ items: [] }));
    const related = asArray(relatedPayload?.items)
      .map((item: any) => mapRemoteProduct(item))
      .filter((item) => item.id !== product.id)
      .slice(0, 3);
    return {
      product,
      fitScore: 0,
      reasons: [],
      matchedIngredients: [],
      favorite: favorites.ids.includes(product.id) || favorites.rows.some((row) => row.item_id === product.id),
      inTopThree: false,
      related,
    };
  },

  async listIngredients(_query = {}): Promise<{ items: IngredientFaq[]; total: number }> {
    throw new ApiError(
      503,
      "INGREDIENTS_API_MISSING",
      "服务端暂未提供成分库接口，已停止展示本地示例成分，避免被误认为真实数据",
    );
  },

  async listReports() {
    if (!isRemoteLogin()) {
      return { items: [], stats: { count: 0, average: 0, latestConfidence: 0, delta: 0 } };
    }
    const payload = await request<any>("GET", "/user-center/reports");
    const items: ReportListItem[] = asArray(payload?.items).map((raw: any) => {
      const metrics = asRecord(raw.metrics);
      const metricItems = asArray(raw.metric_items);
      const rows = metricItems.length
        ? metricItems.map((item: any) => ({ label: String(item.label), value: Number(item.value || 0) }))
        : Object.keys(metrics).map((key) => ({ label: key, value: Number(metrics[key] || 0) }));
      const lowest = [...rows].sort((a, b) => a.value - b.value)[0];
      const score = Number(raw.overall_score || 0);
      const profileId = lowest
        ? lowest.label.includes("头皮")
          ? "oil_control"
          : lowest.label.includes("丰盈")
            ? "volume_balance"
            : lowest.label.includes("强韧")
              ? "repair_damaged"
              : lowest.label.includes("水润")
                ? "sensitive_care"
                : "anti_dandruff"
        : "oil_control";
      return {
        id: String(raw.id),
        createdAt: String(raw.created_at || raw.report_date || ""),
        score,
        confidence: 0,
        profileId: profileId as ReportListItem["profileId"],
        profileName: String(raw.title || "发质报告").slice(0, 16),
        secondaryName: "个人中心投影",
        primaryIssue: lowest?.label ?? "",
        primaryIssueScore: lowest?.value ?? 0,
        primaryIssueLevel: lowest ? (lowest.value >= 80 ? "良好" : lowest.value >= 60 ? "一般" : "需留意") : "",
      };
    });
    const count = items.length;
    const average = count ? Math.round(items.reduce((sum, item) => sum + item.score, 0) / count) : 0;
    return {
      items,
      stats: { count, average, latestConfidence: items[0]?.confidence ?? 0, delta: count > 1 ? items[0].score - items[count - 1].score : 0 },
    };
  },

  async getReport(id?: string) {
    if (id) {
      const payload = await request<any>("GET", `/user-center/reports/${encodeURIComponent(id)}`);
      const detail = asRecord(payload?.report ?? payload);
      return { report: mapReportDetail(detail, id), isDemo: false };
    }
    const lastAnalysis = read(LAST_ANALYSIS_KEY);
    if (lastAnalysis) {
      try {
        return { report: await reportFromAnalysis(lastAnalysis), isDemo: false };
      } catch (err) {
        if (!(err instanceof ApiError && (err.status === 404 || err.status === 409))) throw err;
      }
    }
    if (isRemoteLogin()) {
      const list = await request<any>("GET", "/user-center/reports");
      const first = asArray(list?.items)[0];
      if (first?.id) {
        const payload = await request<any>("GET", `/user-center/reports/${encodeURIComponent(String(first.id))}`);
        return { report: mapReportDetail(asRecord(payload?.report ?? payload), String(first.id)), isDemo: false };
      }
    }
    throw new ApiError(404, "REPORT_NOT_FOUND", "你还没有生成过报告，先完成一次检测吧");
  },

  async submitAnalysis(payload: SubmitAnalysisPayload): Promise<AnalysisReport> {
    const emit = (event: AnalysisProgressEvent) => payload.onProgress?.(event);
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "请先在个人中心登录，登录后再开始检测");
    }
    const photos = pickPhotos(payload);
    const snapshot0 = await request<RemoteAnalysisSnapshot>("POST", "/user-center/analyses", {
      body: { nickname: "" },
    });
    const analysisId = snapshot0.id;
    emit({ stage: "create", snapshot: snapshot0 });

    for (let index = 0; index < photos.length; index += 1) {
      emit({ stage: "photos", photoIndex: index, photoTotal: photos.length });
      await uploadPhoto(analysisId, photos[index]);
    }
    emit({ stage: "photos", photoIndex: photos.length, photoTotal: photos.length });

    emit({ stage: "questionnaire" });
    const questionnaire = mapAnswersToRemoteQuestionnaire(payload.answers);
    const afterQuestionnaire = await request<RemoteAnalysisSnapshot>(
      "PUT",
      `/user-center/analyses/${encodeURIComponent(analysisId)}/questionnaire`,
      { body: questionnaire },
    );

    if (!afterQuestionnaire.photos_ready) {
      const missing = afterQuestionnaire.missing_views ?? [];
      throw new RemoteAnalysisError(
        422,
        "PHOTOS_NOT_READY",
        `远端分析需要至少 2 张通过质检的照片（头顶 + 发际线），当前缺少：${missing.join("、") || "照片数量不足"}`,
        afterQuestionnaire,
      );
    }

    emit({ stage: "start", snapshot: afterQuestionnaire });
    const started = await request<RemoteAnalysisSnapshot>("POST", `/user-center/analyses/${encodeURIComponent(analysisId)}/start`);
    emit({ stage: "start", snapshot: started });

    const finalSnapshot = isTerminal(started.state) ? started : await pollUntilTerminal(analysisId, emit);

    if (finalSnapshot.state === "blocked_config") {
      throw new RemoteAnalysisError(
        409,
        "ANALYSIS_BLOCKED_CONFIG",
        `${finalSnapshot.state_label}：${finalSnapshot.error_message || finalSnapshot.missing_service_labels?.join("、") || "AI 模型服务待接入"}`,
        finalSnapshot,
      );
    }
    if (finalSnapshot.state === "failed") {
      throw new RemoteAnalysisError(
        500,
        "ANALYSIS_FAILED",
        `${finalSnapshot.state_label}：${finalSnapshot.error_message || "分析执行失败，请稍后重试"}`,
        finalSnapshot,
      );
    }

    emit({ stage: "report", snapshot: finalSnapshot });
    return reportFromAnalysis(analysisId);
  },

  async getProfileOverview(): Promise<ProfileOverview> {
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "请先登录");
    }
    const [overview, today, couponsPayload, calendar] = await Promise.all([
      request<any>("GET", "/user-center/overview"),
      request<any>("GET", "/user-center/checkins/today"),
      request<any>("GET", "/user-center/coupons").catch(() => ({ my_coupons: [] })),
      fetchCalendarDays(new Date()).catch(() => ({})),
    ]);
    // 同步收藏到本地 store：个人中心收藏弹窗与商品卡收藏态都读 store.favorites
    await fetchFavorites();
    const stats = asRecord(overview?.stats);
    const membership = asRecord(overview?.membership);
    const checkin = buildCheckinStatus(today, calendar, Number(stats.checkin_days || 0));
    const coupons: Coupon[] = asArray(couponsPayload?.my_coupons)
      .map((item: any) => mapRemoteCoupon(item))
      .filter(Boolean) as Coupon[];
    const reportCount = Number(stats.reports || 0);
    return {
      user: mapUser(overview?.user ?? remoteAuth.getUser()),
      beans: Number(stats.points_balance || 0),
      couponCount: Number(stats.coupons_usable ?? coupons.filter((item) => !item.used).length),
      coupons,
      favoriteCount: Number(stats.favorites || 0),
      reportCount,
      checkin,
      member: {
        level: String(membership.plan_name || "普通会员"),
        nextLevel: "会员成长值",
        current: 0,
        target: 1,
        remaining: 1,
        hint: membership.active
          ? `会员有效期至 ${String(membership.expires_at || "").slice(0, 10)}；成长值进度服务端暂未提供`
          : "当前为免费用户；会员成长值进度服务端暂未提供",
      },
    };
  },

  async getCheckinOverview(): Promise<CheckinOverview> {
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "请先登录");
    }
    const [overview, today, calendar] = await Promise.all([
      request<any>("GET", "/user-center/overview").catch(() => ({})),
      request<any>("GET", "/user-center/checkins/today"),
      fetchCalendarDays(new Date()).catch(() => ({})),
    ]);
    const total = Number(asRecord(overview?.stats).checkin_days || 0);
    const status = buildCheckinStatus(today, calendar, total);
    const todayKey = dateKey(new Date());
    if (store.care.date !== todayKey) {
      store.care = { date: todayKey, done: [] };
    }
    const tasks = careTasks.map((task) => ({ ...task, done: store.care.done.includes(task.key) }));
    const plan = asRecord(today?.plan);
    const todayTask = asRecord(plan?.today_task);
    return {
      status,
      tasks,
      beans: Number(asRecord(overview?.stats).points_balance || 0),
      todayTip: String(todayTask?.description || today?.rewards?.rule || "每天 1 分钟，记录头皮变化。"),
    };
  },

  async checkIn() {
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "请先登录后再打卡");
    }
    try {
      const payload = await request<any>("POST", "/user-center/checkins", { body: { note: "" } });
      const checkin = await httpAdapter.getCheckinOverview();
      return {
        awarded: true,
        rewardPoints: Number(payload?.points_awarded || 0),
        day: checkin.status.cycleDay,
        status: checkin.status,
        beans: Number(payload?.points_balance ?? checkin.beans),
      };
    } catch (err) {
      if (err instanceof ApiError && (err.code === "ALREADY_CHECKED_IN" || err.status === 409)) {
        const checkin = await httpAdapter.getCheckinOverview();
        return { awarded: false, rewardPoints: 0, day: checkin.status.cycleDay, status: checkin.status, beans: checkin.beans };
      }
      throw err;
    }
  },

  async toggleCareTask(key: string) {
    // 服务端暂无「今日洗护清单」接口：勾选状态保存在本机，并明确不冒充云端记录
    toggleCareTaskLocal(key);
    return { done: [...store.care.done] };
  },

  async toggleFavorite(productId: string) {
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "登录后才能收藏商品");
    }
    const favorites = await fetchFavorites();
    const existing = favorites.rows.find((row) => row.item_id === productId);
    if (existing) {
      await request("DELETE", `/user-center/favorites/${encodeURIComponent(existing.id)}`);
    } else {
      let product: ReturnType<typeof mapRemoteProduct> | null = null;
      try {
        const payload = await request<any>("GET", `/products/${encodeURIComponent(productId)}`, { anonymous: true });
        product = mapRemoteProduct(asRecord(payload?.product ?? payload));
      } catch {
        product = null;
      }
      await request("POST", "/user-center/favorites", {
        body: {
          item_type: "product",
          item_id: productId,
          title: (product?.name || productId).slice(0, 80),
          subtitle: (product?.brand || "").slice(0, 200),
        },
      });
    }
    const next = await fetchFavorites();
    return { favorites: next.ids, favorite: next.ids.includes(productId) };
  },

  async updatePhone(phone: string) {
    if (!/^1[3-9]\d{9}$/.test(phone)) {
      throw new ApiError(422, "INVALID_PHONE", "请输入正确的 11 位手机号");
    }
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "请先登录");
    }
    const sent = await request<any>("POST", "/user-center/phone/send-code", { body: { phone } });
    const devCode = String(sent?.dev_code || "");
    if (!devCode) {
      throw new ApiError(
        422,
        "PHONE_CODE_REQUIRED",
        "服务端已发送短信验证码：小程序端两步验证码绑定界面尚未接入，请在 Web 个人中心完成手机号绑定",
      );
    }
    const bound = await request<any>("POST", "/user-center/phone/bind", { body: { phone, code: devCode } });
    const masked = String(bound?.phone_masked || bound?.user?.phone_masked || maskPhone(phone));
    return { phoneMasked: masked };
  },

  async listMessages() {
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "登录后才能和小蜜对话");
    }
    const payload = await request<any>("GET", "/advisor/messages", {
      headers: { "X-Advisor-Session": advisorSessionId() },
    });
    const messages = asArray(payload?.messages).map((item, index) => mapServerMessage(item, index));
    return { messages, suggestions: asArray(payload?.suggestions).map((text) => String(text)) };
  },

  async sendAdvisorMessage(text: string) {
    const content = text.trim();
    if (!content) throw new ApiError(422, "EMPTY_MESSAGE", "和小蜜说点什么吧");
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "登录后才能和小蜜对话");
    }
    const payload = await request<any>("POST", "/advisor/messages", {
      body: { text: content },
      headers: { "X-Advisor-Session": advisorSessionId() },
    });
    return { reply: mapServerMessage(payload?.reply, 0) };
  },

  async claimCoupon(id: string) {
    if (!isRemoteLogin()) {
      throw new ApiError(401, "AUTH_REQUIRED", "请先登录");
    }
    const payload = await request<any>("POST", `/user-center/coupons/${encodeURIComponent(id)}/claim`);
    const coupon = mapRemoteCoupon(payload?.coupon);
    let beans = 0;
    try {
      const points = await request<any>("GET", "/user-center/points");
      beans = Number(points?.balance || 0);
    } catch {
      beans = 0;
    }
    return { coupon, beans };
  },
};

const categoryToEfficacy = (category: string): string => {
  const map: Record<string, string> = {
    oil_control: "oil_control",
    sensitive_care: "scalp_soothing",
    anti_dandruff: "anti_dandruff",
    repair_damaged: "repair_damage",
    volume_balance: "volume",
  };
  return map[category] || "";
};

/* 供检测页/报告页直接使用的辅助导出 */
export { careTasks };
export type { DiagnosisAnswers, SubmitAnalysisPayload };
