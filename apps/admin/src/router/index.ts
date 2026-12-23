import { createRouter, createWebHashHistory, type RouteRecordRaw } from 'vue-router'
import { getAdminAuth } from '@/utils/auth'
import { useAuthStore } from '@/stores/auth'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/Login.vue'),
    meta: { title: '登录', public: true }
  },
  {
    path: '/',
    component: () => import('@/layout/AdminLayout.vue'),
    redirect: '/dashboard',
    children: [
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '运营数据看板' }
      },
      {
        path: 'users',
        name: 'users',
        component: () => import('@/views/Users.vue'),
        meta: { title: '用户管理' }
      },
      {
        path: 'agents',
        name: 'agents',
        component: () => import('@/views/Agents.vue'),
        meta: { title: '智能体监控中心' }
      },
      {
        path: 'system',
        name: 'system',
        component: () => import('@/views/System.vue'),
        meta: { title: '系统信息' }
      }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.beforeEach(async (to) => {
  document.title = `${String(to.meta.title || '运营管理中心')} · 发小蜜智能运营管理中心`
  const auth = getAdminAuth()
  const store = useAuthStore()

  if (to.meta.public) {
    if (auth.accessToken && to.path === '/login') return '/dashboard'
    return true
  }
  if (!auth.accessToken) return { path: '/login', query: { redirect: to.fullPath } }
  if (!store.admin) {
    try {
      store.accessToken = auth.accessToken
      await store.fetchMe()
    } catch (e) {
      return { path: '/login' }
    }
  }
  return true
})

export default router
