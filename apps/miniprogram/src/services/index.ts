/** 小程序静态演示版：仅使用本地 mock 适配层，不连接任何后端或真实 API */
import { mockAdapter } from "./mockAdapter";
import type { ApiClient } from "./types";

export const api: ApiClient = mockAdapter;
export { ApiError } from "./types";
export type { ApiClient } from "./types";
