/**
 * 小程序路由桥接：保持与 H5 vue-router 相同的调用方式（router.push / replace / back），
 * 内部映射到 uni.switchTab / uni.navigateTo / uni.redirectTo / uni.navigateBack。
 */
import { reactive } from "vue";

const TAB_PAGES = new Set([
  "/pages/home/index",
  "/pages/products/index",
  "/pages/report/index",
  "/pages/profile/index",
]);

const ROUTE_MAP: Record<string, string> = {
  "/": "/pages/home/index",
  "/home": "/pages/home/index",
  "/products": "/pages/products/index",
  "/product": "/pages/product-detail/index",
  "/ingredients": "/pages/ingredients/index",
  "/detect/photo": "/pages/detect/photo",
  "/detect/quiz": "/pages/detect/quiz",
  "/detect/analyzing": "/pages/detect/analyzing",
  "/report": "/pages/report/index",
  "/advisor": "/pages/advisor/index",
  "/profile": "/pages/profile/index",
  "/checkin": "/pages/checkin/index",
  "/history": "/pages/history/index",
};

export const currentRoute = reactive({ path: "/pages/home/index", query: {} as Record<string, string> });

const parse = (to: string | { path: string; query?: Record<string, string> }): { path: string; query: Record<string, string> } => {
  if (typeof to === "object" && to?.path) {
    const dyn = to.path.match(/^\/product\/([^/]+)$/);
    const path = dyn ? "/pages/product-detail/index" : to.path.startsWith("/pages/") ? to.path : ROUTE_MAP[to.path] ?? "/pages/home/index";
    const query: Record<string, string> = {};
    Object.entries(to.query ?? {}).forEach(([k, v]) => { query[k] = String(v); });
    if (dyn) query.id = decodeURIComponent(dyn[1]);
    return { path, query };
  }
  const [rawPath, rawQuery = ""] = String(to).split("?");
  let path = rawPath.startsWith("/pages/") ? rawPath : ROUTE_MAP[rawPath] ?? "/pages/home/index";
  const dynamicId = rawPath.match(/^\/product\/([^/]+)$/);
  if (dynamicId) path = "/pages/product-detail/index";
  const query: Record<string, string> = {};
  rawQuery.split("&").filter(Boolean).forEach((part) => {
    const [k, v = ""] = part.split("=");
    query[decodeURIComponent(k)] = decodeURIComponent(v);
  });
  if (dynamicId) query.id = decodeURIComponent(dynamicId[1]);
  return { path, query };
};

const serialize = (path: string, query: Record<string, string>): string => {
  const qs = Object.entries(query)
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
    .join("&");
  return qs ? `${path}?${qs}` : path;
};

/** 从当前页面栈同步路由状态（用于自定义 tabBar 高亮等） */
export const syncRoute = (): void => {
  try {
    const pages = getCurrentPages();
    const page = pages[pages.length - 1] as unknown as { route?: string; options?: Record<string, string> } | undefined;
    if (page?.route) {
      currentRoute.path = `/${page.route}`;
      currentRoute.query = page.options ?? {};
    }
  } catch {
    // 忽略非页面上下文
  }
};

export const useRoute = () => currentRoute;
export const useRouter = () => router;

export const router = {
  push(to: string | { path: string; query?: Record<string, string> }): void {
    const { path, query } = parse(to);
    const url = serialize(path, query);
    currentRoute.path = path;
    currentRoute.query = query;
    if (TAB_PAGES.has(path)) {
      uni.switchTab({ url, fail: () => uni.reLaunch({ url }) });
      return;
    }
    // 避免页面栈超过 10 层：从报告页跳检测时先重定向
    try {
      if (getCurrentPages().length >= 9) {
        uni.redirectTo({ url });
      } else {
        uni.navigateTo({ url, fail: () => uni.redirectTo({ url }) });
      }
    } catch {
      uni.navigateTo({ url });
    }
  },
  replace(to: string | { path: string; query?: Record<string, string> }): void {
    const { path, query } = parse(to);
    const url = serialize(path, query);
    currentRoute.path = path;
    currentRoute.query = query;
    if (TAB_PAGES.has(path)) {
      uni.switchTab({ url, fail: () => uni.reLaunch({ url }) });
    } else {
      uni.redirectTo({ url, fail: () => uni.reLaunch({ url }) });
    }
  },
  back(delta = 1): void {
    uni.navigateBack({ delta });
  },
  reLaunch(to: string | { path: string; query?: Record<string, string> }): void {
    const { path, query } = parse(to);
    const url = serialize(path, query);
    currentRoute.path = path;
    currentRoute.query = query;
    uni.reLaunch({ url });
  },
};

export default router;
