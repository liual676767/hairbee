import { post } from '@/utils/request'
import type { AuthResult } from '@/types'

export interface RegisterPayload {
  account: string
  password: string
  nickname: string
  consent_privacy: boolean
}

export function registerApi(payload: RegisterPayload): Promise<AuthResult> {
  return post<AuthResult>('/auth/register', payload, { auth: false })
}

export function loginApi(account: string, password: string): Promise<AuthResult> {
  return post<AuthResult>('/auth/login', { account, password }, { auth: false })
}

export function demoLoginApi(): Promise<AuthResult> {
  return post<AuthResult>('/auth/demo', undefined, { auth: false, silent: true })
}

export function wechatLoginApi(code: string, nickname?: string): Promise<AuthResult> {
  return post<AuthResult>('/auth/wechat', { code, nickname }, { auth: false })
}

export function logoutApi(refreshToken: string | null, allDevices = false): Promise<{ revoked: number }> {
  return post<{ revoked: number }>('/auth/logout', { refresh_token: refreshToken || null, all_devices: allDevices }, { silent: true })
}
