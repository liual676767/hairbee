import { reactive } from 'vue'
import { authApi } from '../api'
import { getStoredToken, setStoredToken } from '../api/http'
import type { UserPublic } from '../types'

export const authState = reactive<{
  token: string
  user: UserPublic | null
  bootstrapped: boolean
}>({
  token: getStoredToken(),
  user: null,
  bootstrapped: false,
})

export function setAuth(token: string, user: UserPublic): void {
  authState.token = token
  authState.user = user
  setStoredToken(token)
}

export function clearAuth(): void {
  authState.token = ''
  authState.user = null
  setStoredToken('')
}

export async function bootstrapAuth(): Promise<boolean> {
  if (authState.bootstrapped) return Boolean(authState.token && authState.user)
  authState.token = getStoredToken()
  if (!authState.token) {
    authState.bootstrapped = true
    return false
  }
  try {
    const data = await authApi.me()
    authState.user = data.user
    authState.bootstrapped = true
    return true
  } catch {
    clearAuth()
    authState.bootstrapped = true
    return false
  }
}

export async function login(username: string, password: string): Promise<UserPublic> {
  const data = await authApi.login({ username, password })
  setAuth(data.access_token, data.user)
  authState.bootstrapped = true
  return data.user
}

export async function register(payload: {
  username: string
  password: string
  nickname: string
  invite_code: string
  agreed: boolean
}): Promise<UserPublic> {
  const data = await authApi.register(payload)
  setAuth(data.access_token, data.user)
  authState.bootstrapped = true
  return data.user
}

export async function logout(): Promise<void> {
  try {
    if (authState.token) await authApi.logout()
  } catch {
    // 令牌已失效时仍然清理本地登录态
  } finally {
    clearAuth()
  }
}
