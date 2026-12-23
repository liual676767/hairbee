/** 客户端构建期配置（来自 .env.*，禁止在此写入任何密钥） */
export type AppMode = 'demo' | 'production'

export const BUILD_MODE: AppMode = import.meta.env.VITE_APP_MODE === 'production' ? 'production' : 'demo'
export const ENABLE_DEMO_MODE = String(import.meta.env.VITE_ENABLE_DEMO_MODE ?? 'true') === 'true'
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1'
export const REQUEST_TIMEOUT = 15000
export const APP_VERSION = '0.1.0'
export const DEMO_BADGE_TEXT = '演示数据'
