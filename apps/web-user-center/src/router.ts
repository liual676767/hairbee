import { createRouter, createWebHistory } from 'vue-router'
import { authState, bootstrapAuth } from './stores/auth'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('./views/LoginView.vue'),
    meta: { public: true, title: '登录 · 发小蜜' },
  },
  {
    path: '/',
    name: 'home',
    component: () => import('./views/HomeView.vue'),
    meta: { tab: 'home', title: '个人中心 · 发小蜜' },
  },
  {
    path: '/profile',
    name: 'profile',
    component: () => import('./views/ProfileView.vue'),
    meta: { tab: 'profile', title: '个人资料 · 发小蜜' },
  },
  {
    path: '/phone',
    name: 'phone',
    component: () => import('./views/PhoneView.vue'),
    meta: { title: '手机号绑定 · 发小蜜' },
  },
  {
    path: '/favorites',
    name: 'favorites',
    component: () => import('./views/FavoritesView.vue'),
    meta: { title: '我的收藏 · 发小蜜' },
  },
  {
    path: '/reports',
    name: 'reports',
    component: () => import('./views/ReportsView.vue'),
    meta: { title: '我的报告 · 发小蜜' },
  },
  {
    path: '/reports/:id',
    name: 'report-detail',
    component: () => import('./views/ReportDetailView.vue'),
    meta: { title: '报告详情 · 发小蜜' },
  },
  {
    path: '/compare',
    name: 'compare',
    component: () => import('./views/CompareView.vue'),
    meta: { title: '历史报告对比 · 发小蜜' },
  },
  {
    path: '/trends',
    name: 'trends',
    component: () => import('./views/TrendsView.vue'),
    meta: { title: '发质趋势分析 · 发小蜜' },
  },
  {
    path: '/points',
    name: 'points',
    component: () => import('./views/PointsView.vue'),
    meta: { title: '蜜豆积分 · 发小蜜' },
  },
  {
    path: '/coupons',
    name: 'coupons',
    component: () => import('./views/CouponsView.vue'),
    meta: { title: '优惠券 · 发小蜜' },
  },
  {
    path: '/plan',
    name: 'plan',
    component: () => import('./views/PlanView.vue'),
    meta: { tab: 'plan', title: '21 天养护计划 · 发小蜜' },
  },
  {
    path: '/checkin',
    name: 'checkin',
    component: () => import('./views/CheckinView.vue'),
    meta: { tab: 'checkin', title: '每日打卡 · 发小蜜' },
  },
  {
    path: '/calendar',
    name: 'calendar',
    component: () => import('./views/CalendarView.vue'),
    meta: { title: '打卡日历 · 发小蜜' },
  },
  {
    path: '/rewards',
    name: 'rewards',
    component: () => import('./views/RewardsView.vue'),
    meta: { title: '连续打卡奖励 · 发小蜜' },
  },
  {
    path: '/membership',
    name: 'membership',
    component: () => import('./views/MembershipView.vue'),
    meta: { title: '会员权益 · 发小蜜' },
  },
  {
    path: '/invites',
    name: 'invites',
    component: () => import('./views/InvitesView.vue'),
    meta: { title: '邀请记录 · 发小蜜' },
  },
  {
    path: '/notifications',
    name: 'notifications',
    component: () => import('./views/NotificationsView.vue'),
    meta: { title: '通知提醒 · 发小蜜' },
  },
  {
    path: '/feedback',
    name: 'feedback',
    component: () => import('./views/FeedbackView.vue'),
    meta: { title: '意见反馈 · 发小蜜' },
  },
  {
    path: '/privacy',
    name: 'privacy',
    component: () => import('./views/PrivacyView.vue'),
    meta: { title: '隐私授权管理 · 发小蜜' },
  },
  {
    path: '/data-deletion',
    name: 'data-deletion',
    component: () => import('./views/DataDeletionView.vue'),
    meta: { title: '数据删除 · 发小蜜' },
  },
  {
    path: '/account-delete',
    name: 'account-delete',
    component: () => import('./views/AccountDeleteView.vue'),
    meta: { title: '账号注销 · 发小蜜' },
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  // 第六阶段集成：base 取自 Vite 的 `base`（默认 '/'，保持第五阶段 E2E 行为不变）；
  // 统一部署时用 `vite build --base=/user-center/` 构建，即可挂在统一入口的子路径下。
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(_to, _from, savedPosition) {
    return savedPosition || { top: 0 }
  },
})

router.beforeEach(async (to) => {
  if (to.meta.public) {
    if (to.name === 'login' && authState.token) {
      const ok = await bootstrapAuth()
      if (ok) return '/'
    }
    return true
  }
  const ok = await bootstrapAuth()
  if (!ok) return { path: '/login', query: { redirect: to.fullPath } }
  return true
})

router.afterEach((to) => {
  document.title = String(to.meta.title || '发小蜜 · 个人中心')
})

export default router
