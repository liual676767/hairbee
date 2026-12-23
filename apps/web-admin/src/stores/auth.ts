import { defineStore } from 'pinia'
import { adminLogin, fetchNav, type NavItem } from '@/api/ops'
import { TOKEN_KEY } from '@/api/http'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    admin: null as null | { username: string; display_name: string; role_code: string; permissions: string[] },
    nav: [] as NavItem[]
  }),
  getters: {
    isLoggedIn: (s) => !!s.token,
    can: (s) => (perm: string) => !!s.admin && (s.admin.role_code === 'super_admin' || s.admin.permissions.includes(perm))
  },
  actions: {
    async login(username: string, password: string) {
      const data = await adminLogin(username, password)
      this.token = data.token.access_token
      localStorage.setItem(TOKEN_KEY, this.token)
      await this.loadMe()
    },
    async loadMe() {
      const data = await fetchNav()
      this.admin = data.admin
      this.nav = data.nav
      return data.admin
    },
    logout() {
      this.token = ''
      this.admin = null
      this.nav = []
      localStorage.removeItem(TOKEN_KEY)
    }
  }
})
