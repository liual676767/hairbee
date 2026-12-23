import { del, get, post, put } from '@/utils/request'
import type { MeData, UserConsent, UserPreference } from '@/types'

export interface UpdateMePayload {
  nickname?: string
  avatar_url?: string | null
  gender?: string | null
  birth_year?: number | null
  city?: string | null
  bio?: string | null
}

export function getMeApi(): Promise<MeData> {
  return get<MeData>('/users/me')
}

export function updateMeApi(payload: UpdateMePayload): Promise<MeData> {
  // 后端同时支持 PUT 与 PATCH /users/me，客户端统一用 PUT 以兼容微信小程序
  return put<MeData>('/users/me', payload)
}

export function getPreferencesApi(): Promise<UserPreference> {
  return get<UserPreference>('/users/me/preferences')
}

export function updatePreferencesApi(payload: Partial<UserPreference>): Promise<UserPreference> {
  return put<UserPreference>('/users/me/preferences', payload)
}

export function getConsentsApi(): Promise<UserConsent[]> {
  return get<UserConsent[]>('/users/me/consents')
}

export function postConsentApi(payload: { consent_type: string; version?: string; granted: boolean; source?: string }): Promise<UserConsent> {
  return post<UserConsent>('/users/me/consents', { version: '1.0', source: 'client', ...payload })
}

export function deleteAccountApi(payload: { confirm_text: string; password?: string; reason?: string }): Promise<{ message: string }> {
  return del<{ message: string }>('/users/me', payload)
}
