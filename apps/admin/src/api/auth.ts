import { request } from '@/utils/request'
import type { AdminAuthResult, AdminInfo, TokenPair } from '@/types'

export function adminLoginApi(username: string, password: string): Promise<AdminAuthResult> {
  return request<AdminAuthResult>({
    url: '/admin/auth/login',
    method: 'POST',
    data: { username, password },
    silent: true
  })
}

export function adminMeApi(): Promise<AdminInfo> {
  return request<AdminInfo>({ url: '/admin/auth/me', method: 'GET' })
}

export function adminLogoutApi(): Promise<{ message: string }> {
  return request<{ message: string }>({ url: '/admin/auth/logout', method: 'POST', silent: true })
}

export function adminRefreshApi(refreshToken: string): Promise<TokenPair> {
  return request<TokenPair>({ url: '/admin/auth/refresh', method: 'POST', data: { refresh_token: refreshToken }, silent: true })
}
