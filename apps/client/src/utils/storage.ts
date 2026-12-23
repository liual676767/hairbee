/** 本地存储安全封装与键名常量 */
export const STORAGE_KEYS = {
  auth: 'hb_auth_v1',
  appMode: 'hb_app_mode_v1',
  privacyAccepted: 'hb_privacy_accepted_v1',
  onboardingSeen: 'hb_onboarding_seen_v1',
  detectDraft: 'hb_detect_draft_v1',
  questionnaireDraft: 'hb_questionnaire_draft_v1',
  modeNoticeDismissed: 'hb_mode_notice_dismissed_v1',
  searchHistory: 'hb_search_history_v1',
  demoFavorites: 'hb_demo_favorites_v1',
  compareIds: 'hb_compare_ids_v1',
  demoCheckin: 'hb_demo_checkin_v1'
} as const

export function getStorage<T>(key: string, fallback: T): T {
  try {
    const value = uni.getStorageSync(key)
    if (value === '' || value === null || value === undefined) return fallback
    return value as T
  } catch (e) {
    return fallback
  }
}

export function setStorage(key: string, value: unknown): void {
  try {
    uni.setStorageSync(key, value)
  } catch (e) {
    // 存储写入失败不阻塞主流程
  }
}

export function removeStorage(key: string): void {
  try {
    uni.removeStorageSync(key)
  } catch (e) {
    // ignore
  }
}
