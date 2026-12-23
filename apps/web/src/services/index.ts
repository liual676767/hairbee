import { httpAdapter } from "./httpAdapter";
import { mockAdapter } from "./mockAdapter";
import type { ApiClient } from "./types";

const useMock = (import.meta.env.VITE_API_MODE ?? "mock") !== "remote";

/** 统一 API 入口：mock = 本地演示适配层；remote = 真实 /api/v1 服务 */
export const api: ApiClient = useMock ? mockAdapter : httpAdapter;

if (import.meta.env.DEV && typeof console !== "undefined") {
  console.info(`[发小蜜] API 模式：${api.mode === "mock" ? "MOCK（本地演示适配层，非真实接口）" : "REMOTE（/api/v1）"}`);
}

export { ApiError } from "./types";
export type { ApiClient } from "./types";
