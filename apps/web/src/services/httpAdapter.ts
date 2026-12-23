/**
 * 真实服务端适配器（/api/v1）。
 * 约定：Bearer Token 通过 localStorage["fxm:token"] 注入；凭证走 Cookie 时使用 credentials: "include"。
 * 与 mockAdapter 实现同一 ApiClient 接口，页面组件无需感知差异。
 */
import { ApiError, type ApiClient } from "./types";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

type Query = Record<string, string | number | boolean | undefined | null>;

interface RequestOptions {
  query?: Query;
  body?: unknown;
}

const buildUrl = (path: string, query?: Query): string => {
  const url = `${BASE_URL}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  });
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
};

const request = async <T>(method: "GET" | "POST" | "PUT" | "DELETE", path: string, options: RequestOptions = {}): Promise<T> => {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  const token = typeof window !== "undefined" ? window.localStorage.getItem("fxm:token") : null;
  if (token) headers.Authorization = `Bearer ${token}`;

  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method,
      headers,
      credentials: "include",
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "网络连接失败，请检查网络后重试");
  }

  const contentType = response.headers.get("content-type") ?? "";
  const payload = contentType.includes("application/json") ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    const code = (payload && (payload.code || payload.error?.code)) || `HTTP_${response.status}`;
    const message = (payload && (payload.message || payload.error?.message)) || "请求失败，请稍后重试";
    throw new ApiError(response.status, String(code), String(message));
  }
  return payload as T;
};

export const httpAdapter: ApiClient = {
  mode: "remote",
  getHomeOverview: () => request("GET", "/home/overview"),
  getQuestionnaire: () => request("GET", "/questionnaire"),
  listProducts: (query = {}) =>
    request("GET", "/products", { query: { q: query.q, category: query.category, sort: query.sort } }),
  getProduct: (id) => request("GET", `/products/${encodeURIComponent(id)}`),
  listIngredients: (query = {}) =>
    request("GET", "/ingredients", { query: { q: query.q, verdict: query.verdict } }),
  listReports: () => request("GET", "/reports"),
  getReport: (id) => (id ? request("GET", `/reports/${encodeURIComponent(id)}`) : request("GET", "/reports/latest")),
  submitAnalysis: (payload) => request("POST", "/analysis", { body: payload }),
  getProfileOverview: () => request("GET", "/profile/overview"),
  getCheckinOverview: () => request("GET", "/checkins/today"),
  checkIn: () => request("POST", "/checkins"),
  toggleCareTask: (key) => request("POST", "/checkins/care-tasks", { body: { key } }),
  toggleFavorite: (productId) => request("POST", `/favorites/${encodeURIComponent(productId)}/toggle`),
  updatePhone: (phone) => request("POST", "/user/phone", { body: { phone } }),
  listMessages: () => request("GET", "/advisor/messages"),
  sendAdvisorMessage: (text) => request("POST", "/advisor/messages", { body: { text } }),
  claimCoupon: (id) => request("POST", `/coupons/${encodeURIComponent(id)}/claim`),
};
