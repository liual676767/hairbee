import { createRouter, createWebHashHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { TOKEN_KEY } from '@/api/http'

const RESOURCE_KEYS = 'users|analyses|reports|products|brands|ingredients|knowledge|agents|models|reco|questionnaires|care|points|memberships|coupons|partners|content|feedback|settings|audit'

const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'login', component: () => import('@/views/Login.vue'), meta: { public: true, title: '登录' } },
  {
    path: '/',
    component: () => import('@/layout/AdminShell.vue'),
    redirect: '/overview',
    children: [
      { path: 'overview', name: 'overview', component: () => import('@/views/Overview.vue'), meta: { title: '运营数据总览' } },
      { path: 'assistant', name: 'assistant', component: () => import('@/views/AssistantView.vue'), meta: { title: '小蜜运营助手' } },
      { path: 'monitor', name: 'monitor', component: () => import('@/views/MonitorView.vue'), meta: { title: '智能体实时监控' } },
      { path: 'cost', name: 'cost', component: () => import('@/views/CostView.vue'), meta: { title: 'AI 成本管理' } },
      { path: ':resource(' + RESOURCE_KEYS + ')', name: 'resource', component: () => import('@/views/ResourceView.vue'), meta: { title: '运营管理' } }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/overview' }
]

const router = createRouter({ history: createWebHashHistory(), routes })

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  const token = localStorage.getItem(TOKEN_KEY)
  auth.token = auth.token || token || ''
  if (to.meta.public) {
    if (auth.token && to.path === '/login') return '/overview'
    return true
  }
  if (!auth.token) return { path: '/login', query: { redirect: to.fullPath } }
  if (!auth.admin) {
    try {
      await auth.loadMe()
    } catch {
      auth.logout()
      return { path: '/login', query: { redirect: to.fullPath } }
    }
  }
  const nav = auth.nav.find((n) => n.key === (to.params.resource as string) || n.key === String(to.name))
  if (nav) document.title = `${nav.label} · 发小蜜 OPC 智能运营中心`
  else document.title = `${String(to.meta.title || '运营中心')} · 发小蜜`
  return true
})

export default router
