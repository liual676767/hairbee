/** 统一导航工具：五栏 tab 使用 reLaunch 避免页面栈堆积 */
import type { TabKey } from '@/types'

export const TAB_ROUTES: Record<TabKey, string> = {
  home: '/pages/home/index',
  recommend: '/pages/recommend/index',
  detect: '/pages/detect/index',
  report: '/pages/report/index',
  mine: '/pages/mine/index'
}

export const ROUTES = {
  launch: '/pages/launch/index',
  onboarding: '/pages/onboarding/index',
  privacyConsent: '/pages/legal/privacy-consent',
  login: '/pages/auth/login',
  bindPhone: '/pages/auth/bind-phone',
  uploadQuality: '/pages/detect/upload-quality',
  questionnaire: '/pages/detect/questionnaire',
  analysisProgress: '/pages/detect/progress',
  deepCare: '/pages/report/deep-care',
  category: '/pages/products/category',
  search: '/pages/products/search',
  productDetail: '/pages/products/detail',
  compare: '/pages/products/compare',
  ingredients: '/pages/ingredients/index',
  ingredientDetail: '/pages/ingredients/detail',
  advisor: '/pages/advisor/index',
  history: '/pages/report/history',
  reportCompare: '/pages/report/compare',
  trend: '/pages/report/trend',
  poster: '/pages/report/poster',
  profile: '/pages/mine/profile',
  favorites: '/pages/mine/favorites',
  points: '/pages/mine/points',
  coupons: '/pages/mine/coupons',
  membership: '/pages/mine/membership',
  carePlan: '/pages/care/plan',
  checkin: '/pages/care/checkin',
  calendar: '/pages/care/calendar',
  invite: '/pages/mine/invite',
  notifications: '/pages/mine/notifications',
  subscribe: '/pages/mine/subscribe',
  help: '/pages/support/help',
  feedback: '/pages/support/feedback',
  settings: '/pages/mine/settings',
  privacyAuth: '/pages/mine/privacy',
  deleteAccount: '/pages/mine/delete-account',
  about: '/pages/mine/about'
} as const

export function goTab(key: TabKey): void {
  uni.reLaunch({ url: TAB_ROUTES[key] })
}

export function go(url: string, replace = false): void {
  const target = url.startsWith('/') ? url : `/${url}`
  const current = getCurrentPages()
  if (current.length && `/${(current[current.length - 1] as any).route}` === target) return
  if (replace) {
    uni.redirectTo({ url: target })
  } else {
    uni.navigateTo({ url: target })
  }
}

export function back(fallback: string = ROUTES.launch): void {
  const pages = getCurrentPages()
  if (pages.length > 1) {
    uni.navigateBack({ delta: 1 })
  } else {
    uni.reLaunch({ url: fallback })
  }
}
