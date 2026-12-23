import axios, { AxiosError, type AxiosRequestConfig, type InternalAxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import { clearAdminAuth, getAdminAuth, setAdminAuth } from './auth'
import type { TokenPair } from '@/types'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

const service = axios.create({
  baseURL: BASE_URL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' }
})

interface RetryConfig extends InternalAxiosRequestConfig {
  _retry?: boolean
  silent?: boolean
}

service.interceptors.request.use((config) => {
  const auth = getAdminAuth()
  if (auth.accessToken) {
    config.headers.Authorization = `Bearer ${auth.accessToken}`
  }
  return config
})

let refreshPromise: Promise<boolean> | null = null

async function refreshSession(): Promise<boolean> {
  const auth = getAdminAuth()
  if (!auth.refreshToken) return false
  try {
    const resp = await axios.post(`${BASE_URL}/admin/auth/refresh`, { refresh_token: auth.refreshToken }, { timeout: 10000 })
    const body = resp.data
    if (body?.code === 0 && body.data?.access_token) {
      setAdminAuth(body.data as TokenPair)
      return true
    }
    return false
  } catch (e) {
    return false
  }
}

function goLogin() {
  clearAdminAuth()
  if (!window.location.hash.startsWith('#/login')) {
    window.location.hash = '#/login'
  }
}

service.interceptors.response.use(
  (response) => {
    const body = response.data
    if (body && typeof body === 'object' && 'code' in body) {
      if (body.code === 0) {
        return body.data
      }
      return Promise.reject(new Error(body.message || '请求失败'))
    }
    return body
  },
  async (error: AxiosError<any>) => {
    const config = error.config as RetryConfig | undefined
    const status = error.response?.status
    const body = error.response?.data
    const silent = Boolean(config?.silent)

    if (status === 401 && config && !config._retry && !String(config.url || '').includes('/admin/auth/')) {
      config._retry = true
      if (!refreshPromise) {
        refreshPromise = refreshSession().finally(() => {
          refreshPromise = null
        })
      }
      const ok = await refreshPromise
      if (ok) {
        return service(config)
      }
      goLogin()
      if (!silent) ElMessage.error('登录已过期，请重新登录')
      return Promise.reject(new Error('登录已过期，请重新登录'))
    }

    let message = body?.message || '请求失败'
    if (!error.response) {
      message = error.code === 'ECONNABORTED' ? '请求超时，请检查后端服务' : '无法连接后端服务，请确认服务已启动'
    } else if (status === 401 && !body?.message) {
      message = '登录已过期，请重新登录'
    } else if (status === 403 && body?.code === 40320) {
      message = body?.message || '账号或密码不正确'
    }
    if (!silent) {
      ElMessage.error({ message, grouping: true })
    }
    return Promise.reject(new Error(message))
  }
)

export function request<T>(config: AxiosRequestConfig & { silent?: boolean }): Promise<T> {
  return service.request(config) as unknown as Promise<T>
}

export default service
