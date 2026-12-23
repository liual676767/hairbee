import { STORAGE_KEYS, getStorage, setStorage, removeStorage } from './storage'
import type { AuthUser, TokenPair } from '@/types'

interface StoredAuth {
  accessToken: string
  refreshToken: string
  user: AuthUser | null
}

let memory: StoredAuth = { accessToken: '', refreshToken: '', user: null }
let loaded = false

function load(): StoredAuth {
  if (!loaded) {
    memory = getStorage<StoredAuth>(STORAGE_KEYS.auth, { accessToken: '', refreshToken: '', user: null })
    loaded = true
  }
  return memory
}

export function getAccessToken(): string {
  return load().accessToken
}

export function getRefreshToken(): string {
  return load().refreshToken
}

export function getStoredUser(): AuthUser | null {
  return load().user
}

export function setTokens(pair: Pick<TokenPair, 'access_token' | 'refresh_token'>, user?: AuthUser | null): void {
  const current = load()
  memory = {
    accessToken: pair.access_token,
    refreshToken: pair.refresh_token,
    user: user === undefined ? current.user : user
  }
  setStorage(STORAGE_KEYS.auth, memory)
}

export function setStoredUser(user: AuthUser | null): void {
  const current = load()
  memory = { ...current, user }
  setStorage(STORAGE_KEYS.auth, memory)
}

export function clearTokens(): void {
  memory = { accessToken: '', refreshToken: '', user: null }
  loaded = true
  removeStorage(STORAGE_KEYS.auth)
}
