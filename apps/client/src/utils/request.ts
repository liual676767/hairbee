/** 统一请求封装：鉴权、令牌自动刷新、统一错误结构、网络异常处理 */
import { API_BASE_URL, REQUEST_TIMEOUT, ENABLE_DEMO_MODE, BUILD_MODE } from '@/config/env'
import type { ApiResponse, TokenPair } from '@/types'
import { clearTokens, getAccessToken, getRefreshToken, setTokens } from './authToken'
import { STORAGE_KEYS, getStorage } from './storage'

export type ErrorKind = 'business' | 'network' | 'timeout' | 'auth' | 'server' | 'unknown'

export class ApiError extends Error {
  code: number
  statusCode: number
  requestId: string | null
  detail?: unknown
  kind: ErrorKind

  constructor(message: string, options: { code?: number; statusCode?: number; requestId?: string | null; detail?: unknown; kind?: ErrorKind } = {}) {
    super(message)
    this.name = 'ApiError'
    this.code = options.code ?? -1
    this.statusCode = options.statusCode ?? 0
    this.requestId = options.requestId ?? null
    this.detail = options.detail
    this.kind = options.kind ?? 'unknown'
  }
}

export interface RequestOptions {
  url: string
  // 微信小程序 wx.request 不支持 PATCH，全端统一使用 GET/POST/PUT/DELETE
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  data?: unknown
  auth?: boolean
  silent?: boolean
  timeout?: number
  header?: Record<string, string>
  _retried?: boolean
}

function buildUrl(url: string): string {
  if (/^https?:\/\//.test(url)) return url
  return `${API_BASE_URL}${url.startsWith('/') ? url : `/${url}`}`
}

function currentRuntimeMode(): 'demo' | 'production' {
  if (!ENABLE_DEMO_MODE) return 'production'
  return getStorage<'demo' | 'production'>(STORAGE_KEYS.appMode, BUILD_MODE)
}

function rawRequest<T>(options: RequestOptions, token?: string): Promise<ApiResponse<T>> {
  return new Promise((resolve, reject) => {
    const header: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.header || {})
    }
    if (token) header.Authorization = `Bearer ${token}`
    uni.request({
      url: buildUrl(options.url),
      method: options.method || 'GET',
      data: options.data as any,
      header,
      timeout: options.timeout || REQUEST_TIMEOUT,
      success: (res) => {
        const status = res.statusCode || 0
        const body = res.data as ApiResponse<T> | string | null
        if (typeof body === 'string' || body === null || body === undefined) {
          reject(new ApiError('服务返回数据格式异常，请稍后重试', { statusCode: status, kind: 'server' }))
          return
        }
        if (status >= 200 && status < 300 && body.code === 0) {
          resolve(body)
          return
        }
        const err = new ApiError(body.message || `请求失败（${status}）`, {
          code: body.code ?? -1,
          statusCode: status,
          requestId: body.request_id ?? null,
          detail: body.detail,
          kind: status === 401 ? 'auth' : status >= 500 ? 'server' : 'business'
        })
        reject(err)
      },
      fail: (err: any) => {
        const msg = String(err?.errMsg || '')
        if (msg.includes('timeout')) {
          reject(new ApiError('请求超时，请检查网络后重试', { code: -2, kind: 'timeout' }))
        } else {
          reject(new ApiError('网络连接不可用，请检查网络或确认后端服务已启动', { code: -1, kind: 'network' }))
        }
      }
    })
  })
}

let refreshPromise: Promise<boolean> | null = null
let demoLoginPromise: Promise<boolean> | null = null

async function refreshTokenPair(): Promise<boolean> {
  const refreshToken = getRefreshToken()
  if (!refreshToken) return false
  try {
    const resp = await rawRequest<TokenPair>({ url: '/auth/refresh', method: 'POST', data: { refresh_token: refreshToken } })
    if (resp.data) {
      setTokens(resp.data)
      return true
    }
    return false
  } catch (e) {
    return false
  }
}

async function demoRelogin(): Promise<boolean> {
  try {
    const resp = await rawRequest<{ token: TokenPair; user: any }>({ url: '/auth/demo', method: 'POST' })
    if (resp.data?.token) {
      setTokens(resp.data.token, resp.data.user)
      return true
    }
    return false
  } catch (e) {
    return false
  }
}

async function tryRecoverSession(): Promise<boolean> {
  if (getRefreshToken()) {
    if (!refreshPromise) {
      refreshPromise = refreshTokenPair().finally(() => {
        refreshPromise = null
      })
    }
    const ok = await refreshPromise
    if (ok) return true
  }
  if (currentRuntimeMode() === 'demo' && ENABLE_DEMO_MODE) {
    if (!demoLoginPromise) {
      demoLoginPromise = demoRelogin().finally(() => {
        demoLoginPromise = null
      })
    }
    return demoLoginPromise
  }
  return false
}

export function notifyError(message: string): void {
  uni.showToast({ title: message, icon: 'none', duration: 2200 })
}

export async function request<T>(options: RequestOptions): Promise<T> {
  const auth = options.auth !== false
  try {
    const resp = await rawRequest<T>(options, auth ? getAccessToken() : undefined)
    return resp.data as T
  } catch (err) {
    const apiError = err instanceof ApiError ? err : new ApiError('请求失败，请稍后重试', { kind: 'unknown' })
    const isAuthExpired = apiError.kind === 'auth' && [40100, 40101, 40102].includes(apiError.code)
    if (isAuthExpired && auth && !options._retried) {
      const recovered = await tryRecoverSession()
      if (recovered) {
        return request<T>({ ...options, _retried: true })
      }
      clearTokens()
      uni.$emit('hb:auth-expired')
    }
    if (!options.silent && (apiError.kind === 'network' || apiError.kind === 'timeout' || apiError.kind === 'server')) {
      notifyError(apiError.message)
    }
    throw apiError
  }
}

export function get<T>(url: string, options: Omit<RequestOptions, 'url' | 'method'> = {}): Promise<T> {
  return request<T>({ ...options, url, method: 'GET' })
}

export function post<T>(url: string, data?: unknown, options: Omit<RequestOptions, 'url' | 'method' | 'data'> = {}): Promise<T> {
  return request<T>({ ...options, url, method: 'POST', data })
}

export function put<T>(url: string, data?: unknown, options: Omit<RequestOptions, 'url' | 'method' | 'data'> = {}): Promise<T> {
  return request<T>({ ...options, url, method: 'PUT', data })
}

export function del<T>(url: string, data?: unknown, options: Omit<RequestOptions, 'url' | 'method' | 'data'> = {}): Promise<T> {
  return request<T>({ ...options, url, method: 'DELETE', data })
}
