/**
 * remote 模式底层请求。
 * - 统一 /api/v1 前缀与错误信封解析（`{code,message,data}` / `{error:{code,message}}`）
 * - Bearer 取自 `fxm:token`（见 ./session）
 * - 首次 401 时尝试用 `fxm:refresh` 换新令牌并重放一次；刷新失败则清空会话并跳转 /login
 */
import { ApiError } from "./types";
import { clearSession, getAccessToken, getRefreshToken, saveSession } from "./session";

export const BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

export type QueryValue = string | number | boolean | undefined | null;

export interface RequestOptions {
  query?: Record<string, QueryValue>;
  body?: unknown;
  formData?: FormData;
  headers?: Record<string, string>;
  /** false = 不带 Authorization（登录/注册等） */
  auth?: boolean;
  /** 内部使用：401 后是否允许刷新重试 */
  retried?: boolean;
  timeoutMs?: number;
}

const DEFAULT_TIMEOUT = 30000;

export const buildUrl = (path: string, query?: Record<string, QueryValue>): string => {
  const url = `${BASE_URL}${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  Object.entries(query).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  });
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
};

const asRecord = (value: unknown): Record<string, unknown> | null =>
  value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null;

const extractError = (payload: unknown, status: number): { code: string; message: string; detail: unknown } => {
  const body = asRecord(payload);
  const err = asRecord(body?.error);
  const rawCode = body?.code ?? err?.code;
  const message =
    (typeof body?.message === "string" && body.message) ||
    (typeof err?.message === "string" && err.message) ||
    "请求失败，请稍后重试";
  return {
    code: rawCode === undefined || rawCode === null ? `HTTP_${status}` : String(rawCode),
    message,
    detail: body?.detail ?? err?.details,
  };
};

/** 成功信封 `{code:0,data}` 时解包；其余（uc / analysis 原始体）原样返回。 */
export const unwrap = <T>(payload: unknown): T => {
  const body = asRecord(payload);
  if (body && typeof body.code === "number" && "data" in body) return body.data as T;
  return payload as T;
};

export const redirectToLogin = (): void => {
  if (typeof window === "undefined") return;
  const hash = window.location.hash.replace(/^#/, "");
  if (hash.startsWith("/login")) return;
  const target = hash && hash !== "/logout" ? hash : "/home";
  window.location.hash = `#/login?redirect=${encodeURIComponent(target)}`;
};

const refreshSession = async (): Promise<boolean> => {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return false;
  try {
    const response = await fetch(buildUrl("/auth/refresh"), {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!response.ok) return false;
    const payload = unwrap<{ token?: { access_token?: string; refresh_token?: string } }>(await response.json());
    const token = payload?.token;
    if (!token?.access_token || !token.refresh_token) return false;
    saveSession({ accessToken: token.access_token, refreshToken: token.refresh_token });
    return true;
  } catch {
    return false;
  }
};

let refreshInFlight: Promise<boolean> | null = null;

/** 并发请求共享同一次刷新，避免 refresh 轮换互踢。 */
export const ensureRefreshed = (): Promise<boolean> => {
  if (!refreshInFlight) {
    refreshInFlight = refreshSession().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
};

/**
 * 发起请求并返回**解包后**的业务数据。
 * 失败抛 ApiError（status / code / message）。
 */
export const request = async <T>(method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE", path: string, options: RequestOptions = {}): Promise<T> => {
  const headers: Record<string, string> = { Accept: "application/json", ...(options.headers ?? {}) };
  let body: BodyInit | undefined;
  if (options.formData) {
    body = options.formData;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }
  if (options.auth !== false) {
    const token = getAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = controller ? window.setTimeout(() => controller.abort(), options.timeoutMs ?? DEFAULT_TIMEOUT) : 0;

  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.query), {
      method,
      headers,
      body,
      credentials: "include",
      signal: controller?.signal,
    });
  } catch (err) {
    if (timer) window.clearTimeout(timer);
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(0, "TIMEOUT", "请求超时，请稍后重试");
    }
    throw new ApiError(0, "NETWORK_ERROR", "网络连接失败，请检查网络后重试");
  } finally {
    if (timer) window.clearTimeout(timer);
  }

  const contentType = response.headers.get("content-type") ?? "";
  const payload = contentType.includes("application/json") ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    const { code, message } = extractError(payload, response.status);
    if (response.status === 401 && options.auth !== false && !options.retried && getRefreshToken()) {
      const refreshed = await ensureRefreshed();
      if (refreshed) {
        return request<T>(method, path, { ...options, retried: true });
      }
      clearSession();
      redirectToLogin();
    }
    throw new ApiError(response.status, code, message);
  }

  return unwrap<T>(payload);
};

/** 带 Bearer 的单次请求（不自动跳转登录），供表单上传等场景复用。 */
export const requestRaw = async (method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE", path: string, options: RequestOptions = {}): Promise<Response> => {
  const headers: Record<string, string> = { ...(options.headers ?? {}) };
  if (options.auth !== false) {
    const token = getAccessToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }
  return fetch(buildUrl(path, options.query), {
    method,
    headers,
    body: options.formData ?? (options.body === undefined ? undefined : JSON.stringify(options.body)),
    credentials: "include",
  });
};
