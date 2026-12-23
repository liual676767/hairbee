import { defineStore } from 'pinia'
import { fetchDemoOverview, fetchMetaConfig } from '@/api/meta'
import { BUILD_MODE, ENABLE_DEMO_MODE, type AppMode } from '@/config/env'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import type { DemoOverview, MetaConfig } from '@/types'

interface AppState {
  ready: boolean
  runtimeMode: AppMode
  demoEnabled: boolean
  meta: MetaConfig | null
  backendStatus: 'unknown' | 'online' | 'offline'
  demoOverview: DemoOverview | null
  demoLoading: boolean
  demoError: string
  privacyAccepted: boolean
  onboardingSeen: boolean
}

export const useAppStore = defineStore('app', {
  state: (): AppState => ({
    ready: false,
    runtimeMode: ENABLE_DEMO_MODE
      ? getStorage<AppMode>(STORAGE_KEYS.appMode, BUILD_MODE)
      : 'production',
    demoEnabled: ENABLE_DEMO_MODE,
    meta: null,
    backendStatus: 'unknown',
    demoOverview: null,
    demoLoading: false,
    demoError: '',
    privacyAccepted: getStorage<boolean>(STORAGE_KEYS.privacyAccepted, false),
    onboardingSeen: getStorage<boolean>(STORAGE_KEYS.onboardingSeen, false)
  }),
  getters: {
    isDemoMode(state): boolean {
      return state.runtimeMode === 'demo'
    },
    modeLabel(state): string {
      return state.runtimeMode === 'demo' ? '演示模式' : '正式模式'
    },
    features(state) {
      return (
        state.meta?.features || {
          demo_mode: state.demoEnabled,
          wechat_login: false,
          ai_analysis: false,
          knowledge_base: false,
          recommendation: false,
          care_plan: false,
          membership_payment: false
        }
      )
    }
  },
  actions: {
    async bootstrap() {
      this.demoEnabled = ENABLE_DEMO_MODE
      this.privacyAccepted = getStorage<boolean>(STORAGE_KEYS.privacyAccepted, false)
      this.onboardingSeen = getStorage<boolean>(STORAGE_KEYS.onboardingSeen, false)
      await this.refreshMeta()
      this.ready = true
    },
    async refreshMeta() {
      try {
        const meta = await fetchMetaConfig()
        this.meta = meta
        this.backendStatus = 'online'
        // 后端若关闭演示模式，则前端强制回到正式模式，避免演示入口泄露
        if (!meta.features.demo_mode) {
          this.demoEnabled = false
          if (this.runtimeMode === 'demo') {
            this.runtimeMode = 'production'
            setStorage(STORAGE_KEYS.appMode, 'production')
          }
        } else if (ENABLE_DEMO_MODE) {
          this.demoEnabled = true
        }
      } catch (e) {
        this.backendStatus = 'offline'
      }
    },
    acceptPrivacy() {
      this.privacyAccepted = true
      setStorage(STORAGE_KEYS.privacyAccepted, true)
    },
    markOnboardingSeen() {
      this.onboardingSeen = true
      setStorage(STORAGE_KEYS.onboardingSeen, true)
    },
    setRuntimeMode(mode: AppMode) {
      if (mode === 'demo' && !this.demoEnabled) return
      this.runtimeMode = mode
      setStorage(STORAGE_KEYS.appMode, mode)
      if (mode !== 'demo') {
        this.demoOverview = null
        this.demoError = ''
      }
    },
    async loadDemoOverview(force = false) {
      if (!this.isDemoMode) return null
      if (this.demoOverview && !force) return this.demoOverview
      this.demoLoading = true
      this.demoError = ''
      try {
        const data = await fetchDemoOverview()
        this.demoOverview = data
        return data
      } catch (e: any) {
        this.demoError = e?.message || '演示数据加载失败'
        throw e
      } finally {
        this.demoLoading = false
      }
    }
  }
})
