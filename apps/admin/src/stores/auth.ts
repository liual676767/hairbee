import { defineStore } from 'pinia'
import { adminLoginApi, adminLogoutApi, adminMeApi } from '@/api/auth'
import { clearAdminAuth, getAdminAuth, setAdminAuth } from '@/utils/auth'
import type { AdminInfo } from '@/types'

interface AuthState {
  accessToken: string
  refreshToken: string
  admin: AdminInfo | null
}

const stored = getAdminAuth()

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    accessToken: stored.accessToken,
    refreshToken: stored.refreshToken,
    admin: stored.admin
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.accessToken),
    permissions: (state) => state.admin?.permissions || []
  },
  actions: {
    async login(username: string, password: string) {
      const result = await adminLoginApi(username, password)
      setAdminAuth(result.token, result.admin)
      this.accessToken = result.token.access_token
      this.refreshToken = result.token.refresh_token
      this.admin = result.admin
      return result
    },
    async fetchMe() {
      const admin = await adminMeApi()
      this.admin = admin
      const auth = getAdminAuth()
      if (auth.accessToken) setAdminAuth({ access_token: auth.accessToken, refresh_token: auth.refreshToken }, admin)
      return admin
    },
    async logout() {
      try {
        if (this.accessToken) await adminLogoutApi()
      } catch (e) {
        // 即使服务端登出失败也清理本地会话
      } finally {
        clearAdminAuth()
        this.accessToken = ''
        this.refreshToken = ''
        this.admin = null
      }
    }
  }
})
