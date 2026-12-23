import type { AdminInfo, TokenPair } from '@/types'

const KEY = 'hb_admin_auth_v1'

export interface AdminAuthStorage {
  accessToken: string
  refreshToken: string
  admin: AdminInfo | null
}

const EMPTY: AdminAuthStorage = { accessToken: '', refreshToken: '', admin: null }

export function getAdminAuth(): AdminAuthStorage {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return { ...EMPTY }
    const parsed = JSON.parse(raw) as AdminAuthStorage
    return {
      accessToken: parsed.accessToken || '',
      refreshToken: parsed.refreshToken || '',
      admin: parsed.admin || null
    }
  } catch (e) {
    return { ...EMPTY }
  }
}

export function setAdminAuth(pair: Pick<TokenPair, 'access_token' | 'refresh_token'>, admin?: AdminInfo | null): void {
  const current = getAdminAuth()
  const next: AdminAuthStorage = {
    accessToken: pair.access_token,
    refreshToken: pair.refresh_token,
    admin: admin === undefined ? current.admin : admin
  }
  localStorage.setItem(KEY, JSON.stringify(next))
}

export function clearAdminAuth(): void {
  localStorage.removeItem(KEY)
}
