<template>
  <div class="shell" :class="{ collapsed }">
    <aside class="shell-side">
      <div class="brand">
        <div class="brand-mark">
          <svg viewBox="0 0 40 40" width="34" height="34" aria-hidden="true">
            <path d="M20 2.5 35.2 11.3v17.4L20 37.5 4.8 28.7V11.3Z" fill="none" stroke="#e7aa45" stroke-width="2.2" />
            <path d="M14 13v14M26 13v14M14 20h12" stroke="#f8f3e5" stroke-width="2.6" stroke-linecap="round" />
          </svg>
        </div>
        <div v-show="!collapsed" class="brand-text">
          <div class="brand-name">发小蜜 <span>OPC</span></div>
          <div class="brand-sub">智能运营中枢</div>
        </div>
      </div>

      <div v-show="!collapsed" class="entity-card">
        <div class="entity-kicker"><span class="dot-live"></span> ONE PERSON COMPANY</div>
        <div class="entity-title">一人公司 · AI 协同</div>
        <div class="entity-row">
          <div><b>1</b><span>运营主体</span></div>
          <i></i>
          <div><b>5</b><span>专业智能体</span></div>
          <i></i>
          <div><b>24</b><span>业务模块</span></div>
        </div>
      </div>

      <nav class="nav-scroll">
        <div v-for="group in groups" :key="group.label" class="nav-group">
          <div v-show="!collapsed" class="nav-group-label">{{ group.label }}</div>
          <el-tooltip v-for="item in group.items" :key="item.key" :content="item.label" placement="right" :disabled="!collapsed">
            <router-link :to="'/' + item.key" class="nav-item" :class="{ active: isActive(item.key) }">
              <span class="nav-ico"><component :is="iconFor(item.key)" /></span>
              <span v-show="!collapsed" class="nav-label">{{ item.label }}</span>
              <span v-show="!collapsed" class="nav-index">{{ item.index }}</span>
              <span v-if="isActive(item.key)" class="nav-active-bar"></span>
            </router-link>
          </el-tooltip>
        </div>
      </nav>

      <div class="side-foot">
        <div v-show="!collapsed" class="side-foot-text">
          <span class="dot-live"></span> 发小蜜 · 第七阶段
          <div>管理后台 v7.0</div>
        </div>
        <button class="collapse-btn" :title="collapsed ? '展开侧栏' : '收起侧栏'" @click="toggleCollapse">
          <el-icon><component :is="collapsed ? Expand : Fold" /></el-icon>
        </button>
      </div>
    </aside>

    <div class="shell-main">
      <header class="shell-top">
        <div class="top-left">
          <div class="crumbs"><span>发小蜜</span><i>/</i><span>OPC 运营中心</span><i>/</i><b>{{ currentTitle }}</b></div>
          <div class="top-date">{{ todayText }} <span>·</span> {{ clock }}</div>
        </div>
        <div class="top-right">
          <div class="live-chip"><span class="dot-live pulse"></span> 后端服务在线</div>
          <el-tooltip content="刷新当前页面数据" placement="bottom">
            <button class="icon-btn" :class="{ spinning: loading }" @click="refresh"><el-icon><Refresh /></el-icon></button>
          </el-tooltip>
          <el-dropdown trigger="click" @command="onCommand">
            <button class="admin-chip">
              <span class="admin-avatar">{{ avatarLetter }}</span>
              <span class="admin-meta">
                <b>{{ auth.admin?.display_name || auth.admin?.username || '管理员' }}</b>
                <small>{{ roleLabel }}</small>
              </span>
              <el-icon><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="settings"><el-icon><Setting /></el-icon>系统设置</el-dropdown-item>
                <el-dropdown-item command="monitor"><el-icon><Monitor /></el-icon>智能体监控</el-dropdown-item>
                <el-dropdown-item divided command="logout"><el-icon><SwitchButton /></el-icon>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="shell-content">
        <router-view :key="route.fullPath + '#' + refreshKey" />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowDown, Bell, Calendar, Camera, ChatDotRound, Coin, Collection, Connection, Cpu, DataAnalysis,
  Document, EditPen, Expand, Files, Fold, Goods, Guide, Handbag, Histogram, List, MagicStick, Medal,
  Monitor, Odometer, Operation, Promotion, Refresh, Service, SetUp, Setting, Shop, Star, SwitchButton,
  Ticket, TrendCharts, User, Warning
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { useOpsStore } from '@/stores/ops'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ops = useOpsStore()

const collapsed = ref(localStorage.getItem('hairbee_admin_collapsed') === '1')
const refreshKey = ref(0)
const loading = ref(false)
const clock = ref('')
let clockTimer: number | undefined

const iconMap: Record<string, any> = {
  overview: Odometer, users: User, analyses: Camera, reports: Document, products: Goods, brands: Shop,
  ingredients: Histogram, knowledge: Collection, agents: MagicStick, models: Cpu, reco: SetUp,
  questionnaires: List, care: Calendar, points: Coin, memberships: Medal, coupons: Ticket,
  partners: Handbag, content: EditPen, feedback: ChatDotRound, settings: Setting, audit: Files,
  cost: DataAnalysis, assistant: Guide, monitor: Monitor
}
function iconFor(key: string) { return iconMap[key] || Operation }

const groupDefs: Array<{ label: string; keys: string[] }> = [
  { label: 'OPC 智能运营', keys: ['assistant', 'monitor'] },
  { label: '经营驾驶舱', keys: ['overview'] },
  { label: '用户与业务资产', keys: ['users', 'analyses', 'reports', 'products', 'brands', 'ingredients', 'knowledge'] },
  { label: 'AI 引擎与策略', keys: ['agents', 'models', 'reco', 'questionnaires'] },
  { label: '增长与会员运营', keys: ['care', 'points', 'memberships', 'coupons', 'partners', 'content', 'feedback'] },
  { label: '系统治理与成本', keys: ['settings', 'audit', 'cost'] }
]

const groups = computed(() =>
  groupDefs
    .map((g) => ({ label: g.label, items: g.keys.map((k) => auth.nav.find((n) => n.key === k)).filter(Boolean) as typeof auth.nav }))
    .filter((g) => g.items.length)
)

const currentKey = computed(() => String(route.params.resource || route.name || 'overview'))
const currentTitle = computed(() => {
  const item = auth.nav.find((n) => n.key === currentKey.value)
  if (item) return item.label
  if (route.name === 'cost') return 'AI 成本管理'
  if (route.name === 'assistant') return '小蜜运营助手'
  if (route.name === 'monitor') return '智能体实时监控'
  return String(route.meta.title || '运营中心')
})
function isActive(key: string) { return currentKey.value === key || (key === 'cost' && route.name === 'cost') }
function toggleCollapse() {
  collapsed.value = !collapsed.value
  localStorage.setItem('hairbee_admin_collapsed', collapsed.value ? '1' : '0')
}
const roleLabel = computed(() => {
  const map: Record<string, string> = { super_admin: '超级管理员', admin: '运营管理员', operator: '运营专员', viewer: '只读访客' }
  return map[String(auth.admin?.role_code || '')] || auth.admin?.role_code || '管理员'
})
const avatarLetter = computed(() => (auth.admin?.display_name || auth.admin?.username || 'A').slice(0, 1).toUpperCase())
const todayText = computed(() => {
  const d = new Date()
  const weeks = ['日', '一', '二', '三', '四', '五', '六']
  return `${d.getMonth() + 1}月${d.getDate()}日 · 星期${weeks[d.getDay()]}`
})
function tick() {
  const d = new Date()
  clock.value = d.toLocaleTimeString('zh-CN', { hour12: false })
}
function refresh() {
  loading.value = true
  refreshKey.value += 1
  ElMessage.success('已刷新当前页面数据')
  window.setTimeout(() => { loading.value = false }, 500)
}
function onCommand(cmd: string) {
  if (cmd === 'logout') {
    auth.logout()
    router.replace('/login')
  } else if (cmd === 'settings') router.push('/settings')
  else if (cmd === 'monitor') router.push('/monitor')
}
onMounted(() => {
  tick()
  clockTimer = window.setInterval(tick, 1000)
  ops.ensureCatalog().catch(() => undefined)
})
onBeforeUnmount(() => { if (clockTimer) window.clearInterval(clockTimer) })
</script>

<style scoped lang="scss">
.shell { display: flex; height: 100vh; overflow: hidden; background: var(--paper); }
.shell-side {
  width: 242px; flex-shrink: 0; height: 100vh; display: flex; flex-direction: column;
  background:
    radial-gradient(420px 280px at 0% 0%, rgba(231, 170, 69, 0.10), transparent 70%),
    radial-gradient(400px 320px at 100% 100%, rgba(70, 136, 106, 0.18), transparent 70%),
    linear-gradient(180deg, #132b23 0%, #0f221c 100%);
  color: #d5e1d9; transition: width 0.24s cubic-bezier(.4,0,.2,1); position: relative; z-index: 5;
}
.shell.collapsed .shell-side { width: 76px; }
.brand { display: flex; align-items: center; gap: 11px; padding: 20px 18px 14px; min-height: 76px; }
.brand-mark { width: 40px; height: 40px; flex-shrink: 0; display: grid; place-items: center; border-radius: 12px; background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.08); }
.brand-text { white-space: nowrap; }
.brand-name { font-size: 18px; font-weight: 800; color: #f5f1e6; letter-spacing: 1px; line-height: 1.2; }
.brand-name span { font-size: 10px; font-weight: 800; letter-spacing: 1px; color: #16251e; background: var(--honey); border-radius: 5px; padding: 2px 5px; margin-left: 3px; vertical-align: 2px; }
.brand-sub { font-size: 10.5px; color: #8ba99a; letter-spacing: 2.6px; margin-top: 4px; }
.entity-card {
  margin: 4px 14px 12px; padding: 12px 12px 11px; border-radius: 13px;
  background: linear-gradient(135deg, rgba(255,255,255,.075), rgba(255,255,255,.025));
  border: 1px solid rgba(255,255,255,.08); white-space: nowrap; overflow: hidden;
}
.entity-kicker { font-size: 8.5px; letter-spacing: 1.2px; color: #93b6a4; display: flex; align-items: center; gap: 6px; font-weight: 700; }
.entity-kicker .dot-live { width: 5px; height: 5px; box-shadow: 0 0 0 3px rgba(69,161,116,.18); }
.entity-title { font-size: 12.5px; color: #f3edde; font-weight: 700; margin: 6px 0 9px; }
.entity-row { display: flex; align-items: center; justify-content: space-between; }
.entity-row div { display: flex; flex-direction: column; gap: 1px; }
.entity-row b { font-size: 15px; color: var(--honey); line-height: 1; font-family: "JetBrains Mono", Consolas, monospace; }
.entity-row span { font-size: 9.5px; color: #88a696; margin-top: 2px; }
.entity-row i { width: 1px; height: 18px; background: rgba(255,255,255,.1); }
.nav-scroll { flex: 1; overflow-y: auto; overflow-x: hidden; padding: 0 10px 10px; scrollbar-width: thin; scrollbar-color: rgba(255,255,255,.16) transparent; }
.nav-scroll::-webkit-scrollbar-thumb { background: rgba(255,255,255,.14); }
.nav-group { margin-top: 12px; }
.nav-group-label { font-size: 10px; font-weight: 700; letter-spacing: 1.4px; color: #6f9080; padding: 0 10px 6px; }
.nav-item {
  position: relative; display: flex; align-items: center; gap: 10px; height: 35px; padding: 0 9px; margin-bottom: 2px;
  border-radius: 9px; color: #aac2b6; transition: background .18s, color .18s; overflow: hidden;
}
.nav-item:hover { background: rgba(255,255,255,.055); color: #f1f6f0; }
.nav-item.active { background: linear-gradient(90deg, rgba(231,170,69,.18), rgba(231,170,69,.06)); color: #fff4df; font-weight: 700; }
.nav-ico { width: 18px; height: 18px; flex-shrink: 0; display: grid; place-items: center; font-size: 16px; }
.nav-item.active .nav-ico { color: var(--honey); }
.nav-label { flex: 1; font-size: 12.8px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; letter-spacing: .2px; }
.nav-index { font-size: 9.5px; font-family: "JetBrains Mono", Consolas, monospace; color: #6f8e7e; letter-spacing: .3px; }
.nav-item.active .nav-index { color: #d3b477; }
.nav-active-bar { position: absolute; left: 0; top: 8px; bottom: 8px; width: 3px; border-radius: 3px; background: var(--honey); }
.collapsed .nav-item { justify-content: center; padding: 0; gap: 0; }
.collapsed .nav-group { margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,.07); }
.collapsed .nav-group:first-child { border-top: 0; margin-top: 4px; padding-top: 0; }
.side-foot { border-top: 1px solid rgba(255,255,255,.08); display: flex; align-items: center; justify-content: space-between; padding: 10px 12px 12px; min-height: 56px; gap: 6px; }
.side-foot-text { font-size: 10.5px; color: #8faa9c; line-height: 1.7; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; white-space: nowrap; }
.side-foot-text > div { width: 100%; padding-left: 13px; color: #678778; font-size: 9.5px; }
.side-foot-text .dot-live { width: 5px; height: 5px; box-shadow: none; }
.collapse-btn { width: 28px; height: 28px; border-radius: 8px; border: 1px solid rgba(255,255,255,.12); background: rgba(255,255,255,.05); color: #bdd2c5; display: grid; place-items: center; cursor: pointer; flex-shrink: 0; transition: .18s; }
.collapse-btn:hover { background: rgba(255,255,255,.13); color: #fff; }
.shell-main { flex: 1; min-width: 0; height: 100vh; display: flex; flex-direction: column; }
.shell-top {
  height: 68px; flex-shrink: 0; display: flex; align-items: center; justify-content: space-between; gap: 18px;
  padding: 0 30px; background: rgba(251, 250, 246, 0.88); backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--line); position: relative; z-index: 4;
}
.crumbs { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--ink-mute); }
.crumbs i { font-style: normal; color: #c2cabf; }
.crumbs b { color: var(--forest-900); font-weight: 700; font-size: 13px; }
.top-date { font-size: 11px; color: var(--ink-mute); margin-top: 4px; letter-spacing: .3px; }
.top-date span { margin: 0 4px; color: #c0c8bd; }
.top-right { display: flex; align-items: center; gap: 11px; }
.live-chip { display: inline-flex; align-items: center; gap: 7px; font-size: 11.5px; color: #47715d; background: #e9f2ec; padding: 6px 11px; border-radius: 99px; font-weight: 600; }
.icon-btn { width: 34px; height: 34px; border-radius: 10px; border: 1px solid var(--line); background: #fff; color: #687a70; display: grid; place-items: center; cursor: pointer; font-size: 15px; transition: .2s; }
.icon-btn:hover { color: var(--forest-700); border-color: #cfdcd2; }
.icon-btn.spinning :deep(svg) { animation: spin .7s linear; }
@keyframes spin { to { transform: rotate(360deg); } }
.admin-chip { display: flex; align-items: center; gap: 8px; border: 1px solid transparent; background: transparent; padding: 4px 6px 4px 5px; border-radius: 11px; cursor: pointer; color: var(--ink); transition: .2s; }
.admin-chip:hover { background: #fff; border-color: var(--line); }
.admin-avatar { width: 32px; height: 32px; border-radius: 10px; background: linear-gradient(135deg, #2a5b46, #10281f); color: var(--honey); font-weight: 800; display: grid; place-items: center; font-size: 14px; }
.admin-meta { display: flex; flex-direction: column; align-items: flex-start; line-height: 1.25; }
.admin-meta b { font-size: 12px; font-weight: 700; color: var(--forest-950); }
.admin-meta small { font-size: 9.5px; color: var(--ink-mute); margin-top: 2px; }
.admin-chip > .el-icon { font-size: 11px; color: #9aa89f; }
.shell-content { flex: 1; overflow-y: auto; overflow-x: hidden; background:
  radial-gradient(1200px 480px at 80% -160px, rgba(223, 233, 221, 0.52), transparent 70%),
  var(--paper); }
@media (max-width: 1180px) { .live-chip { display: none; } .shell-top { padding: 0 18px; } }
</style>
