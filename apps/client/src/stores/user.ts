import { defineStore } from 'pinia'
import { demoLoginApi, loginApi, logoutApi, registerApi, type RegisterPayload } from '@/api/auth'
import { getMeApi, updateMeApi, type UpdateMePayload } from '@/api/user'
import type { AuthResult, AuthUser, MeData } from '@/types'
import {
  clearTokens,
  getAccessToken,
  getRefreshToken,
  getStoredUser,
  setStoredUser,
  setTokens
} from '@/utils/authToken'

interface UserState {
  accessToken: string
  refreshToken: string
  user: AuthUser | null
  me: MeData | null
  submitting: boolean
}

export const useUserStore = defineStore('user', {
  state: (): UserState => ({
    accessToken: getAccessToken(),
    refreshToken: getRefreshToken(),
    user: getStoredUser(),
    me: null,
    submitting: false
  }),
  getters: {
    isLoggedIn(state): boolean {
      return Boolean(state.accessToken && state.user)
    },
    isDemoAccount(state): boolean {
      return Boolean(state.user?.is_demo)
    },
    displayName(state): string {
      return state.user?.nickname || '未登录'
    }
  },
  actions: {
    applyAuth(result: AuthResult) {
      setTokens(result.token, result.user)
      this.accessToken = result.token.access_token
      this.refreshToken = result.token.refresh_token
      this.user = result.user
      this.me = null
    },
    resetAuth() {
      clearTokens()
      this.accessToken = ''
      this.refreshToken = ''
      this.user = null
      this.me = null
    },
    async login(account: string, password: string) {
      this.submitting = true
      try {
        const result = await loginApi(account, password)
        this.applyAuth(result)
        return result
      } finally {
        this.submitting = false
      }
    },
    async register(payload: RegisterPayload) {
      this.submitting = true
      try {
        const result = await registerApi(payload)
        this.applyAuth(result)
        return result
      } finally {
        this.submitting = false
      }
    },
    async loginDemo() {
      const result = await demoLoginApi()
      this.applyAuth(result)
      return result
    },
    async fetchMe() {
      if (!getAccessToken()) return null
      const me = await getMeApi()
      this.me = me
      this.user = me.user
      setStoredUser(me.user)
      return me
    },
    async updateProfile(payload: UpdateMePayload) {
      const me = await updateMeApi(payload)
      this.me = me
      this.user = me.user
      setStoredUser(me.user)
      return me
    },
    async logout() {
      try {
        if (getAccessToken()) {
          await logoutApi(getRefreshToken())
        }
      } catch (e) {
        // 登出接口异常也要清理本地凭证
      } finally {
        this.resetAuth()
      }
    },
    handleAuthExpired() {
      this.resetAuth()
    }
  }
})
