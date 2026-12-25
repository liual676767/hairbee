/**
 * 服务适配层入口：按构建期环境变量切换 mock / remote。
 *
 * - 默认 mock：本地演示数据，零网络请求，演示零回归；
 * - VITE_API_MODE=remote：走统一入口 /api/v1（见 httpAdapter.ts），需要服务端在跑且已登录。
 *
 * 页面组件只依赖 `api` 与 `ApiClient`，不需要感知当前模式；
 * 仅在需要显示「登录 / 远端状态」的页面读取 `apiMode`、`isRemoteMode` 与 `remoteAuth`。
 */
import { httpAdapter, remoteAuth, RemoteAnalysisError } from "./httpAdapter";
import { mockAdapter } from "./mockAdapter";
import { ApiError, type ApiClient } from "./types";

const rawMode = String(import.meta.env.VITE_API_MODE ?? "mock")
  .trim()
  .toLowerCase();

export type ApiMode = "mock" | "remote";

export const apiMode: ApiMode = rawMode === "remote" ? "remote" : "mock";
export const isRemoteMode = apiMode === "remote";

export const api: ApiClient = apiMode === "remote" ? httpAdapter : mockAdapter;

export { ApiError, RemoteAnalysisError, remoteAuth };
export type { ApiClient } from "./types";
