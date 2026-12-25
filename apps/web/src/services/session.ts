/**
 * 登录会话存储。
 * 约定（冻结契约）：access_token → localStorage["fxm:token"]，refresh_token → localStorage["fxm:refresh"]。
 * remote 模式下的登录页、路由守卫与 httpAdapter 共用本模块，避免各处重复拼 key。
 */

const TOKEN_KEY = "fxm:token";
const REFRESH_KEY = "fxm:refresh";
const USER_KEY = "fxm:user";
/** 远程模式最近查看的报告 id（个人中心报告列表的 id，仅本地记录查看位置） */
const REMOTE_REPORT_KEY = "fxm:remote:activeReportId";

export interface SessionUser {
  id: string;
  account?: string;
  nickname: string;
  phone?: string;
  isDemo: boolean;
}

export interface TokenPair {
  accessToken: string;
  refreshToken: string;
}

const storage = (): Storage | null => (typeof window === "undefined" ? null : window.localStorage);

export const getAccessToken = (): string | null => storage()?.getItem(TOKEN_KEY) ?? null;

export const getRefreshToken = (): string | null => storage()?.getItem(REFRESH_KEY) ?? null;

export const isAuthenticated = (): boolean => Boolean(getAccessToken());

export const getStoredUser = (): SessionUser | null => {
  const raw = storage()?.getItem(USER_KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<SessionUser>;
    if (!parsed || typeof parsed.nickname !== "string") return null;
    return {
      id: String(parsed.id ?? ""),
      account: parsed.account,
      nickname: parsed.nickname,
      phone: parsed.phone,
      isDemo: Boolean(parsed.isDemo),
    };
  } catch {
    return null;
  }
};

export const saveSession = (tokens: TokenPair, user?: SessionUser | null): void => {
  const box = storage();
  if (!box) return;
  box.setItem(TOKEN_KEY, tokens.accessToken);
  box.setItem(REFRESH_KEY, tokens.refreshToken);
  if (user) box.setItem(USER_KEY, JSON.stringify(user));
};

export const clearSession = (): void => {
  const box = storage();
  if (!box) return;
  box.removeItem(TOKEN_KEY);
  box.removeItem(REFRESH_KEY);
  box.removeItem(USER_KEY);
  box.removeItem(REMOTE_REPORT_KEY);
};

export const getRemoteReportId = (): string | null => storage()?.getItem(REMOTE_REPORT_KEY) ?? null;

export const setRemoteReportId = (id: string): void => {
  storage()?.setItem(REMOTE_REPORT_KEY, id);
};

export const clearRemoteReportId = (): void => {
  storage()?.removeItem(REMOTE_REPORT_KEY);
};
