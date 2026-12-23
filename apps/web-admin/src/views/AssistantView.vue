<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowRight, ChatLineSquare, CircleCheck, DocumentAdd, DocumentChecked, InfoFilled, Loading,
  MagicStick, PriceTag, Reading, Refresh, Tickets, TrendCharts, WarningFilled
} from '@element-plus/icons-vue'
import { fetchAssistant, generateAssistant } from '@/api/ops'
import { fmtDateTime, money, num, statusLabel } from '@/utils/format'

const router = useRouter()
const loading = ref(false)
const error = ref('')
const data = ref<any>({})
const generating = ref('')
const resultVisible = ref(false)
const draft = ref<any>({})

const CATEGORY_LABELS: Record<string, string> = {
  suggestion: '建议', bug: '功能异常', price: '价格反馈', product: '商品反馈', analysis: '检测体验',
  complaint: '投诉', praise: '好评', other: '其他', 未分类: '未分类',
}
const catLabel = (v: any) => CATEGORY_LABELS[String(v || '')] || String(v || '未分类')
const KB_LABELS: Record<string, string> = { scalp_hair: '头皮与发丝', ingredient: '成分知识', regulation: '法规标准', care_routine: '洗护流程' }
const kbLabel = (v: any) => KB_LABELS[String(v || '')] || String(v || '知识库')

const daily = computed(() => data.value.daily || { stats: {} })
const weekly = computed(() => data.value.weekly || { stats: {}, deltas_pct: {}, top_products: [] })
const dailyStats = computed(() => daily.value.stats || {})
const weeklyStats = computed(() => weekly.value.stats || {})
const deltas = computed(() => weekly.value.deltas_pct || {})
const cost = computed(() => data.value.cost || { week: {}, budgets: {} })
const budgets = computed(() => cost.value.budgets || {})
const needs = computed(() => data.value.needs || { items: [], note: '' })
const faqs = computed(() => data.value.faqs || { items: [], note: '' })
const pendingKnowledge = computed(() => data.value.pending_knowledge || { count: 0, items: [] })
const priceAlerts = computed(() => data.value.price_alerts || { count: 0, items: [], stale_days: 90, rule: '' })
const completeness = computed(() => data.value.completeness || { count: 0, items: [], threshold: 80 })
const marketingDrafts = computed<any[]>(() => data.value.marketing_drafts || [])
const reports = computed<any[]>(() => data.value.reports || [])
const feedbackAll = computed<any[]>(() => data.value.feedback_categories?.all_time || [])
const feedbackToday = computed<any[]>(() => data.value.feedback_categories?.today || [])

const feedbackMax = computed(() => Math.max(1, ...feedbackAll.value.map((x: any) => Number(x.count || 0))))
const alertTotal = computed(() => pendingKnowledge.value.count + priceAlerts.value.count + completeness.value.count)

const dailyCards = computed(() => [
  { label: '新增用户', value: num(dailyStats.value.new_users), suffix: '人', tone: 'green' },
  { label: '发起发质检测', value: num(dailyStats.value.analyses), suffix: '次', tone: 'blue' },
  { label: '生成检测报告', value: num(dailyStats.value.reports), suffix: '份', tone: 'gold' },
  { label: '新增用户反馈', value: num(dailyStats.value.feedback), suffix: '条', tone: 'plum' },
  { label: 'AI 调用', value: num(dailyStats.value.ai_calls), suffix: `次 · 失败 ${dailyStats.value.ai_failed ?? 0}`, tone: 'ink' },
  { label: 'Token 消耗', value: num(dailyStats.value.ai_tokens), suffix: 'tokens', tone: 'ink' },
  { label: '今日 AI 估算费用', value: `¥${Number(dailyStats.value.ai_cost_cny || 0).toFixed(4)}`, suffix: '估算', tone: 'gold' },
  { label: '新增推荐任务', value: num(dailyStats.value.recommendations), suffix: '次', tone: 'blue' },
])

const weeklyCards = computed(() => [
  { key: 'new_users', label: '新增用户', value: weeklyStats.value.new_users, fmt: 'num' },
  { key: 'analyses', label: '发起检测', value: weeklyStats.value.analyses, fmt: 'num' },
  { key: 'reports', label: '生成报告', value: weeklyStats.value.reports, fmt: 'num' },
  { key: 'ai_calls', label: 'AI 调用', value: weeklyStats.value.ai_calls, fmt: 'num' },
  { key: 'ai_cost_cny', label: 'AI 估算费用', value: weeklyStats.value.ai_cost_cny, fmt: 'money' },
])

const quickActions = [
  { kind: 'daily', title: '生成每日摘要', desc: '将今日真实运营数据整理为带审核状态的运营摘要', icon: Tickets, accent: 'honey' },
  { kind: 'weekly', title: '生成每周运营报告', desc: '近 7 天关键指标、环比与待办提醒，一键落入报告草稿', icon: TrendCharts, accent: 'green' },
  { kind: 'marketing', title: '生成营销内容草稿', desc: '基于商品库与运营数据产出选题建议，默认进入待审核', icon: MagicStick, accent: 'plum' },
  { kind: 'feedback_analysis', title: '生成反馈分类草稿', desc: '汇总用户反馈分类与高频问题，辅助客服与产品判断', icon: ChatLineSquare, accent: 'blue' },
]

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await fetchAssistant()
  } catch (e: any) {
    error.value = e?.message || '小蜜运营助手数据加载失败'
  } finally {
    loading.value = false
  }
}
onMounted(load)

async function generate(kind: string) {
  if (generating.value) return
  generating.value = kind
  try {
    const res = await generateAssistant(kind)
    draft.value = res
    resultVisible.value = true
    ElMessage.success('已生成草稿并标记为待审核')
    await load()
  } catch (e: any) {
    ElMessage.error(e?.message || '生成失败，请稍后重试')
  } finally {
    generating.value = ''
  }
}

function goReview() {
  resultVisible.value = false
  router.push({ path: '/content', query: { status: 'pending_review' } })
}

function deltaText(key: string) {
  const v = deltas.value[key]
  if (v === null || v === undefined) return '—'
  return `${Number(v) > 0 ? '+' : ''}${Number(v).toFixed(1)}%`
}
function deltaClass(key: string) {
  const v = deltas.value[key]
  if (v === null || v === undefined || Number(v) === 0) return 'is-flat'
  return Number(v) > 0 ? 'is-up' : 'is-down'
}
function weeklyFmt(item: any) {
  if (item.fmt === 'money') return `¥${Number(item.value || 0).toFixed(4)}`
  return num(item.value)
}
function deltaHint(key: string) {
  if (key === 'ai_cost_cny') return '估算费用环比（非账单）'
  return '较前 7 天'
}
function typeLabel(t: string) {
  const m: Record<string, string> = { post: '推文', article: '图文文章', community: '社群内容', faq: 'FAQ 问答', note: '笔记', campaign: '活动' }
  return m[t] || t || '内容'
}
</script>

<template>
  <div class="page assistant-page">
    <header class="page-head">
      <div>
        <div class="eyebrow">OPC INTELLIGENCE · HUMAN IN THE LOOP</div>
        <h1>OPC 智能运营中心 <span class="head-badge">小蜜运营助手</span></h1>
        <p>一人主体 + AI 辅助运营。所有分析均基于真实数据库统计，所有 AI 生成内容默认进入待审核状态，由管理员最终决策。</p>
      </div>
      <div class="head-actions">
        <el-button plain :loading="loading" @click="load"><el-icon><Refresh /></el-icon>刷新数据</el-button>
      </div>
    </header>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="mb-14">
      <template #default><el-button size="small" text type="primary" @click="load">重新加载</el-button></template>
    </el-alert>

    <!-- hero -->
    <section class="opc-hero">
      <div class="hero-pattern"></div>
      <div class="hero-main">
        <div class="hero-avatar">蜜</div>
        <div class="hero-copy">
          <div class="hero-kicker"><span class="live-dot"></span>{{ data.assistant_name || '小蜜运营助手' }} · {{ data.generation_mode === 'database_summary' ? '真实数据统计' : '智能分析' }}</div>
          <h2>把重复的运营分析交给 AI，<br />把最终的决定留给人。</h2>
          <p>{{ data.generation_note || '分析结果来自真实数据库，不编造经营数据。' }}</p>
          <div class="hero-meta">
            <span>数据生成于 {{ data.generated_at ? fmtDateTime(data.generated_at) : '—' }}</span>
            <span class="dot-sep"></span>
            <span>操作主体：OPC 运营者（1 人）</span>
            <span class="dot-sep"></span>
            <span>辅助方式：数据库统计 + 规则分析</span>
          </div>
        </div>
      </div>
      <div class="hero-side">
        <div class="hero-side-label">今日待你确认</div>
        <div class="hero-number">{{ alertTotal }}</div>
        <div class="hero-side-sub">知识 / 价格 / 完整度提醒</div>
        <div class="hero-people">
          <span>1 位运营者</span><i></i><span>5 位智能体</span><i></i><span>你掌舵，AI 划桨</span>
        </div>
      </div>
    </section>

    <!-- quick generation -->
    <section class="quick-grid">
      <button v-for="a in quickActions" :key="a.kind" class="quick-card" :class="`accent-${a.accent}`" :disabled="Boolean(generating)" @click="generate(a.kind)">
        <div class="quick-icon"><el-icon><component :is="a.icon" /></el-icon></div>
        <div class="quick-body">
          <b>{{ a.title }}</b>
          <span>{{ a.desc }}</span>
        </div>
        <el-icon v-if="generating === a.kind" class="is-loading quick-arrow"><Loading /></el-icon>
        <el-icon v-else class="quick-arrow"><ArrowRight /></el-icon>
      </button>
    </section>

    <!-- daily summary -->
    <section class="panel daily-panel" v-loading="loading">
      <div class="panel-head">
        <div>
          <div class="eyebrow">DAILY BRIEF · {{ daily.date || '今日' }}</div>
          <h2>每日运营摘要</h2>
        </div>
        <span class="soft-chip">真实数据 · 实时汇总</span>
      </div>
      <div class="daily-grid">
        <div v-for="c in dailyCards" :key="c.label" class="daily-card" :class="`tone-${c.tone}`">
          <span>{{ c.label }}</span>
          <b>{{ c.value }} <small>{{ c.suffix }}</small></b>
        </div>
      </div>
      <div class="brief-lines">
        <div v-for="(b, i) in daily.bullets || []" :key="i" class="brief-line">
          <span class="line-no">0{{ i + 1 }}</span><p>{{ b }}</p>
        </div>
      </div>
    </section>

    <!-- needs & faqs -->
    <div class="two-col">
      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="eyebrow">USER DEMAND</div>
            <h2>用户需求分析</h2>
          </div>
          <el-link underline="never" type="primary" @click="$router.push('/analyses')">看检测任务 <el-icon><ArrowRight /></el-icon></el-link>
        </div>
        <div v-if="needs.items.length" class="need-list">
          <div v-for="(n, i) in needs.items" :key="i" class="need-row">
            <span class="need-dim">{{ n.dimension }}</span>
            <span class="need-val">{{ n.value }}</span>
            <div class="need-bar"><i :style="{ width: `${Math.min(100, (Number(n.count) / Math.max(...needs.items.map((x: any) => Number(x.count || 1)))) * 100)}%` }"></i></div>
            <b>{{ n.count }} 次</b>
          </div>
        </div>
        <div v-else class="empty-block">
          <div class="empty-mark">需</div>
          <b>暂无可统计的需求画像</b>
          <p>{{ needs.note || '暂无问卷提交数据' }}</p>
        </div>
        <div class="panel-foot-note">{{ needs.note }}</div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="eyebrow">HIGH-FREQUENCY QUESTIONS</div>
            <h2>用户高频问题汇总</h2>
          </div>
          <el-link underline="never" type="primary" @click="$router.push('/feedback')">处理反馈 <el-icon><ArrowRight /></el-icon></el-link>
        </div>
        <div v-if="faqs.items.length" class="faq-list">
          <div v-for="(f, i) in faqs.items" :key="i" class="faq-row">
            <span class="faq-rank">{{ String(i + 1).padStart(2, '0') }}</span>
            <div class="faq-main">
              <p>{{ f.question }}</p>
              <span>{{ catLabel(f.category) }} · 最近出现 {{ f.last_seen ? fmtDateTime(f.last_seen) : '—' }}</span>
            </div>
            <span class="mention-chip">提及 {{ f.mentions }} 次</span>
          </div>
        </div>
        <div v-else class="empty-block">
          <div class="empty-mark">问</div>
          <b>暂无高频问题</b>
          <p>{{ faqs.note || '暂无用户反馈可聚合' }}</p>
        </div>
        <div class="panel-foot-note">{{ faqs.note }}</div>
      </section>
    </div>

    <!-- alerts -->
    <div class="three-col">
      <section class="panel alert-panel">
        <div class="panel-head">
          <div><div class="eyebrow">KNOWLEDGE REVIEW</div><h2>待审核知识提醒</h2></div>
          <span class="count-bubble" :class="{ 'has-count': pendingKnowledge.count > 0 }">{{ pendingKnowledge.count }}</span>
        </div>
        <div v-if="pendingKnowledge.items.length" class="alert-list">
          <div v-for="k in pendingKnowledge.items" :key="k.id" class="alert-row">
            <div class="alert-icon bg-honey"><el-icon><Reading /></el-icon></div>
            <div class="alert-main">
              <b :title="k.title">{{ k.title }}</b>
              <span>{{ kbLabel(k.kb_code) }} · {{ statusLabel(k.review_status) }} · {{ k.updated_at ? fmtDateTime(k.updated_at) : '—' }}</span>
            </div>
            <el-button link type="primary" size="small" @click="$router.push({ path: '/knowledge', query: { review_status: 'pending' } })">去审核</el-button>
          </div>
        </div>
        <div v-else class="empty-compact"><el-icon><CircleCheck /></el-icon><span>暂无待审核知识，知识库状态良好。</span></div>
        <div class="panel-foot-link" @click="$router.push({ path: '/knowledge', query: { review_status: 'pending' } })">进入知识库管理 <el-icon><ArrowRight /></el-icon></div>
      </section>

      <section class="panel alert-panel">
        <div class="panel-head">
          <div><div class="eyebrow">PRICE EXPIRY</div><h2>商品价格过期提醒</h2></div>
          <span class="count-bubble" :class="{ 'has-count': priceAlerts.count > 0 }">{{ priceAlerts.count }}</span>
        </div>
        <div class="alert-rule">{{ priceAlerts.rule || `上架商品价格/资料超过 ${priceAlerts.stale_days} 天未更新即提醒复核` }}</div>
        <div v-if="priceAlerts.items.length" class="alert-list">
          <div v-for="p in priceAlerts.items" :key="p.id" class="alert-row">
            <div class="alert-icon bg-rose"><el-icon><PriceTag /></el-icon></div>
            <div class="alert-main">
              <b :title="p.name">{{ p.name }}</b>
              <span>{{ p.brand }} · {{ money((p.price_cents || 0) / 100) }} · 已 {{ p.age_days }} 天未更新</span>
            </div>
            <el-button link type="primary" size="small" @click="$router.push('/products')">去核价</el-button>
          </div>
        </div>
        <div v-else class="empty-compact"><el-icon><CircleCheck /></el-icon><span>暂无超过 {{ priceAlerts.stale_days }} 天未更新的上架商品。</span></div>
        <div class="panel-foot-link" @click="$router.push('/products')">进入商品管理 <el-icon><ArrowRight /></el-icon></div>
      </section>

      <section class="panel alert-panel">
        <div class="panel-head">
          <div><div class="eyebrow">DATA COMPLETENESS</div><h2>商品信息完整度检查</h2></div>
          <span class="count-bubble" :class="{ 'has-count': completeness.count > 0 }">{{ completeness.count }}</span>
        </div>
        <div class="alert-rule">完整度低于 {{ completeness.threshold }} 分的上架商品会被列出，便于补齐成分、适用人群与购买说明</div>
        <div v-if="completeness.items.length" class="alert-list">
          <div v-for="p in completeness.items" :key="p.id" class="alert-row">
            <div class="alert-icon bg-blue"><el-icon><DocumentChecked /></el-icon></div>
            <div class="alert-main">
              <b :title="p.name">{{ p.name }}</b>
              <span>完整度 {{ p.score }} 分 · 缺少：{{ (p.missing || []).slice(0, 3).join('、') || '—' }}{{ (p.missing || []).length > 3 ? ' 等' : '' }}</span>
            </div>
            <el-button link type="primary" size="small" @click="$router.push('/products')">去完善</el-button>
          </div>
        </div>
        <div v-else class="empty-compact"><el-icon><CircleCheck /></el-icon><span>上架商品信息完整度均达到 {{ completeness.threshold }} 分。</span></div>
        <div class="panel-foot-link" @click="$router.push('/products')">进入商品管理 <el-icon><ArrowRight /></el-icon></div>
      </section>
    </div>

    <!-- feedback categories + cost -->
    <div class="two-col">
      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="eyebrow">VOICE OF USER</div>
            <h2>用户反馈分类</h2>
          </div>
          <el-link underline="never" type="primary" @click="$router.push('/feedback')">全部反馈 <el-icon><ArrowRight /></el-icon></el-link>
        </div>
        <div v-if="feedbackAll.length" class="fb-bars">
          <div v-for="c in feedbackAll" :key="c.category" class="fb-row">
            <span class="fb-name">{{ catLabel(c.category) }}</span>
            <div class="fb-track"><i :style="{ width: `${Math.max(4, (Number(c.count) / feedbackMax) * 100)}%` }"></i></div>
            <b>{{ c.count }} 条</b>
          </div>
        </div>
        <div v-else class="empty-block small"><b>暂无反馈数据</b><p>用户提交反馈后，小蜜会自动按分类聚合。</p></div>
        <div class="fb-foot">
          <span>全部时间合计 {{ feedbackAll.reduce((s: number, c: any) => s + Number(c.count || 0), 0) }} 条</span>
          <span>今日新增 {{ feedbackToday.reduce((s: number, c: any) => s + Number(c.count || 0), 0) }} 条</span>
          <span v-if="feedbackToday.length">今日：{{ feedbackToday.map((c: any) => `${catLabel(c.category)} ${c.count}`).join(' / ') }}</span>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="eyebrow">AI COST WATCH</div>
            <h2>AI 调用费用分析</h2>
          </div>
          <el-link underline="never" type="primary" @click="$router.push('/cost')">成本明细 <el-icon><ArrowRight /></el-icon></el-link>
        </div>
        <div class="cost-band">
          <div><span>近 7 天调用</span><b>{{ num(cost.week?.calls) }} <small>次</small></b></div>
          <div><span>Token 消耗</span><b>{{ num(cost.week?.tokens) }}</b></div>
          <div><span>周估算费用</span><b>¥{{ Number(cost.week?.cost_cny || 0).toFixed(4) }}</b></div>
          <div><span>失败调用估算费用</span><b>¥{{ Number(cost.week?.failed_cost_cny || 0).toFixed(4) }}</b></div>
        </div>
        <div class="budget-box">
          <div class="budget-row">
            <div class="budget-label"><span>今日预算消耗</span><b>{{ Number(budgets.today_cost_cny || 0).toFixed(4) }} / ¥{{ Number(budgets.daily || 0).toFixed(2) }}</b></div>
            <el-progress :percentage="Math.min(100, Number(budgets.daily_pct || 0))" :stroke-width="9" :show-text="false" color="#d89a3c" />
            <span class="budget-pct">{{ Number(budgets.daily_pct || 0).toFixed(2) }}%</span>
          </div>
          <div class="estimated-note"><el-icon><WarningFilled /></el-icon>{{ cost.cost_basis || '估算费用，非服务商正式账单' }}</div>
        </div>
      </section>
    </div>

    <!-- weekly + marketing drafts -->
    <div class="two-col">
      <section class="panel weekly-panel">
        <div class="panel-head">
          <div>
            <div class="eyebrow">WEEKLY PULSE · {{ weekly.start || '—' }} → {{ weekly.end || '—' }}</div>
            <h2>每周运营报告</h2>
          </div>
          <el-button type="primary" class="btn-forest" size="small" :loading="generating === 'weekly'" @click="generate('weekly')"><el-icon><DocumentAdd /></el-icon>生成周报草稿</el-button>
        </div>
        <div class="weekly-cards">
          <div v-for="c in weeklyCards" :key="c.key" class="weekly-card">
            <span>{{ c.label }}</span>
            <b>{{ weeklyFmt(c) }}</b>
            <em :class="deltaClass(c.key)">{{ deltaText(c.key) }} <small>{{ deltaHint(c.key) }}</small></em>
          </div>
        </div>
        <div class="week-bullets">
          <div v-for="(b, i) in weekly.bullets || []" :key="i" class="week-bullet"><span></span><p>{{ b }}</p></div>
        </div>
        <div v-if="weekly.top_products?.length" class="top-products">
          <span class="mini-heading">适合本周内容选题的商品（来自真实商品库）</span>
          <div class="top-product-list">
            <div v-for="p in weekly.top_products" :key="p.name" class="top-product"><b>{{ p.name }}</b><span>{{ p.brand }} · {{ money((p.price_cents || 0) / 100) }} · {{ statusLabel(p.review_status) }}</span></div>
          </div>
        </div>
        <div v-if="reports.length" class="report-history">
          <span class="mini-heading">已生成报告草稿</span>
          <div v-for="r in reports" :key="r.id" class="report-row">
            <div><b>{{ r.title }}</b><span>{{ r.report_type === 'weekly' ? '每周报告' : '每日摘要' }} · {{ r.data_as_of ? fmtDateTime(r.data_as_of) : '' }} · {{ r.generation_mode === 'database_summary' ? '真实数据统计' : (r.generation_mode || '—') }}</span></div>
            <span class="op-pill" :class="['approved', 'published'].includes(r.status) ? 'is-good' : r.status === 'rejected' ? 'is-warn' : 'is-neutral'">{{ statusLabel(r.status) }}</span>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="eyebrow">CONTENT STUDIO · HUMAN REVIEW</div>
            <h2>营销内容草稿</h2>
          </div>
          <el-link underline="never" type="primary" @click="$router.push({ path: '/content', query: { status: 'pending_review' } })">去审核 <el-icon><ArrowRight /></el-icon></el-link>
        </div>
        <div v-if="marketingDrafts.length" class="draft-list">
          <div v-for="d in marketingDrafts" :key="d.id" class="draft-row">
            <div class="draft-main">
              <div class="draft-tags"><span>{{ typeLabel(d.content_type) }}</span><span>{{ d.channel || '站内' }}</span><span class="draft-source">小蜜草稿</span></div>
              <b>{{ d.title }}</b>
              <p>{{ d.summary || '暂无摘要' }}</p>
              <span class="draft-time">{{ d.created_at ? fmtDateTime(d.created_at) : '—' }}</span>
            </div>
            <span class="op-pill" :class="d.status === 'approved' || d.status === 'published' ? 'is-good' : d.status === 'rejected' ? 'is-warn' : 'is-neutral'">{{ statusLabel(d.status) }}</span>
          </div>
        </div>
        <div v-else class="empty-block">
          <div class="empty-mark">稿</div>
          <b>还没有 AI 营销草稿</b>
          <p>点击上方「生成营销内容草稿」，小蜜会基于真实商品库与本周运营数据生成待审核选题。</p>
          <el-button size="small" type="primary" plain :loading="generating === 'marketing'" @click="generate('marketing')">立即生成一份</el-button>
        </div>
        <div class="review-flow">
          <div class="flow-step done"><span>1</span><b>小蜜生成</b><small>数据库统计</small></div>
          <i></i>
          <div class="flow-step active"><span>2</span><b>人工审核</b><small>通过 / 驳回</small></div>
          <i></i>
          <div class="flow-step"><span>3</span><b>发布上线</b><small>可随时下线</small></div>
        </div>
      </section>
    </div>

    <!-- generation result dialog -->
    <el-dialog v-model="resultVisible" width="760px" top="7vh" class="draft-dialog">
      <template #header>
        <div class="draft-dialog-head">
          <div class="eyebrow">AI DRAFT · PENDING HUMAN REVIEW</div>
          <h3>{{ draft.title || '运营助手草稿' }}</h3>
          <div class="draft-dialog-meta">
            <span class="op-pill is-neutral">{{ statusLabel(draft.status) }}</span>
            <span>{{ draft.report_type === 'weekly' ? '每周运营报告' : draft.kind === 'daily' || draft.report_type === 'daily' ? '每日摘要' : draft.kind === 'marketing' ? '营销内容' : '反馈分析' }}</span>
            <span>·</span><span>来源：小蜜运营助手（真实数据统计 + 规则分析）</span>
          </div>
        </div>
      </template>
      <p v-if="draft.summary" class="draft-dialog-summary">{{ draft.summary }}</p>
      <pre class="draft-body">{{ draft.body || '—' }}</pre>
      <template #footer>
        <div class="dialog-footer">
          <span class="dialog-tip"><el-icon><InfoFilled /></el-icon>草稿已保存并进入待审核，未对外发布</span>
          <div>
            <el-button @click="resultVisible = false">稍后处理</el-button>
            <el-button type="primary" class="btn-forest" @click="goReview">去内容运营审核 <el-icon><ArrowRight /></el-icon></el-button>
          </div>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
.assistant-page { animation: rise .35s ease both; }
.mb-14 { margin-bottom: 14px; }
.head-badge { display: inline-flex; vertical-align: middle; margin-left: 10px; padding: 4px 11px; border-radius: 30px; background: #fff2d8; color: #a26815; font-size: 12px; font-weight: 600; letter-spacing: .02em; border: 1px solid #f0dcb4; }
.head-actions { display: flex; gap: 10px; }
.opc-hero { position: relative; overflow: hidden; display: flex; justify-content: space-between; gap: 24px; padding: 28px 30px; border-radius: 22px; background: radial-gradient(circle at 84% 12%, rgba(231,170,69,.24), transparent 29%), linear-gradient(128deg, #10261d 0%, #17392b 55%, #204c39 100%); color: #eef5ed; box-shadow: 0 18px 36px rgba(14, 35, 26, .19); margin-bottom: 18px; }
.hero-pattern { position: absolute; inset: 0; opacity: .16; background-image: radial-gradient(#e9b55b 1.1px, transparent 1.2px); background-size: 20px 20px; mask-image: linear-gradient(120deg, transparent 20%, #000 100%); }
.hero-main { position: relative; display: flex; gap: 18px; align-items: flex-start; }
.hero-avatar { flex-shrink: 0; width: 64px; height: 64px; border-radius: 20px; display: grid; place-items: center; font-family: Georgia, 'Noto Serif SC', serif; font-size: 30px; color: #173224; background: linear-gradient(145deg, #f8dc9e, #dfa142); box-shadow: 0 8px 20px rgba(0,0,0,.22); }
.hero-kicker { display: flex; align-items: center; gap: 8px; color: #e6b969; font-size: 12px; font-weight: 600; letter-spacing: .06em; }
.live-dot { width: 6px; height: 6px; border-radius: 50%; background: #8ce0ac; box-shadow: 0 0 0 4px rgba(140,224,172,.14); }
.hero-copy h2 { margin: 9px 0 8px; font-size: 26px; line-height: 1.32; letter-spacing: .01em; color: #fffdf4; font-weight: 600; }
.hero-copy p { margin: 0; color: #b8cdbf; font-size: 12.5px; line-height: 1.7; max-width: 630px; }
.hero-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 17px; color: #85a594; font-size: 11.5px; }
.dot-sep { width: 3px; height: 3px; background: #6e9680; border-radius: 50%; }
.hero-side { position: relative; min-width: 205px; padding-left: 25px; border-left: 1px solid rgba(214, 232, 216, .16); display: flex; flex-direction: column; justify-content: center; align-items: flex-end; text-align: right; }
.hero-side-label { color: #c3d9c8; font-size: 12px; }
.hero-number { font-family: Georgia, 'Noto Serif SC', serif; font-size: 50px; line-height: 1.1; color: #f1c771; font-weight: 700; }
.hero-side-sub { color: #9fbaa9; font-size: 11.5px; }
.hero-people { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 7px; margin-top: 18px; font-size: 11px; color: #a8c3b2; }
.hero-people i { width: 3px; height: 3px; border-radius: 50%; background: #6f9480; align-self: center; }
.quick-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }
.quick-card { display: flex; align-items: center; gap: 12px; text-align: left; padding: 17px 16px; border: 1px solid #e6e0d1; border-radius: 16px; background: #fff; cursor: pointer; transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease; box-shadow: 0 6px 16px rgba(24, 44, 33, .035); &:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 12px 24px rgba(24, 44, 33, .09); border-color: #d8c9a8; } &:disabled { cursor: wait; opacity: .72; } }
.quick-icon { flex-shrink: 0; width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center; font-size: 20px; }
.accent-honey .quick-icon { background: #fbf1da; color: #b77c20; }
.accent-green .quick-icon { background: #e8f3ec; color: #25704d; }
.accent-plum .quick-icon { background: #f2ebf4; color: #7d4d83; }
.accent-blue .quick-icon { background: #eaf1f6; color: #3c6b8d; }
.quick-body { flex: 1; min-width: 0; b { display: block; font-size: 13.5px; color: #1c372c; font-weight: 650; margin-bottom: 4px; } span { display: block; color: #8b897a; font-size: 11.5px; line-height: 1.55; } }
.quick-arrow { color: #b9b3a2; flex-shrink: 0; }
.panel { background: #fff; border: 1px solid #e6e0d2; border-radius: 18px; padding: 21px 22px; box-shadow: 0 9px 22px rgba(22, 43, 32, .04); min-width: 0; }
.panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 16px; h2 { margin: 5px 0 0; font-size: 18px; letter-spacing: .01em; color: #183428; font-weight: 650; } }
.soft-chip { display: inline-block; padding: 4px 9px; border-radius: 6px; background: #f3f5ee; color: #7c8a7f; font-size: 11.5px; white-space: nowrap; }
.daily-panel { margin-bottom: 18px; }
.daily-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 18px; }
.daily-card { padding: 13px 14px; border-radius: 12px; background: #f8f7f1; border: 1px solid #efebdf; span { display: block; color: #8a8778; font-size: 11.5px; margin-bottom: 7px; } b { color: #19392c; font-family: Georgia, 'Noto Serif SC', serif; font-size: 23px; font-weight: 700; font-variant-numeric: tabular-nums; } small { font-family: inherit; font-size: 11px; color: #999281; font-weight: 400; margin-left: 2px; } &.tone-gold b { color: #a16d1d; } &.tone-blue b { color: #355e78; } &.tone-plum b { color: #79517f; } }
.brief-lines { display: grid; gap: 8px; }
.brief-line { display: flex; gap: 12px; align-items: flex-start; background: #faf9f4; border: 1px solid #efebe0; border-radius: 10px; padding: 10px 12px; .line-no { flex-shrink: 0; font-family: Georgia, serif; font-size: 12px; font-weight: 700; color: #bc8731; letter-spacing: .04em; margin-top: 2px; } p { margin: 0; font-size: 12.5px; line-height: 1.7; color: #4c5e54; } }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-bottom: 18px; align-items: start; }
.three-col { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-bottom: 18px; align-items: stretch; }
.empty-block { text-align: center; padding: 22px 10px 16px; b { display: block; color: #5e6e62; font-size: 13px; margin: 8px 0 4px; } p { margin: 0 auto 12px; color: #969485; font-size: 12px; line-height: 1.7; max-width: 330px; } &.small { padding: 26px 10px; } }
.empty-mark { width: 38px; height: 38px; border: 1px dashed #d8cfba; border-radius: 12px; margin: 0 auto; display: grid; place-items: center; color: #b39a6a; background: #fbf8ef; font-family: Georgia, serif; font-size: 17px; }
.panel-foot-note { border-top: 1px dashed #ebe5d7; margin-top: 12px; padding-top: 10px; color: #9d9786; font-size: 11.5px; line-height: 1.6; }
.need-list { display: grid; gap: 9px; }
.need-row { display: flex; align-items: center; gap: 8px; font-size: 12px; .need-dim { width: 70px; flex-shrink: 0; color: #888675; font-size: 11.5px; } .need-val { width: 78px; flex-shrink: 0; color: #264638; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; } .need-bar { height: 5px; flex: 1; border-radius: 4px; background: #f0eee6; overflow: hidden; i { display: block; height: 100%; border-radius: 4px; background: linear-gradient(90deg, #467f65, #87b093); } } b { flex-shrink: 0; width: 40px; text-align: right; color: #6e7c71; font-weight: 500; font-size: 11.5px; } }
.faq-list { display: grid; gap: 2px; }
.faq-row { display: flex; align-items: flex-start; gap: 10px; padding: 9px 0; border-bottom: 1px dashed #eee9dc; &:last-child { border-bottom: 0; } }
.faq-rank { width: 25px; flex-shrink: 0; color: #ba8a3f; font-family: Georgia, serif; font-size: 13px; font-weight: 700; margin-top: 1px; }
.faq-main { flex: 1; min-width: 0; p { margin: 0 0 4px; color: #344c40; font-size: 12.5px; line-height: 1.6; } span { color: #9b9684; font-size: 11px; } }
.mention-chip { flex-shrink: 0; padding: 2px 7px; border-radius: 6px; background: #faf3e4; color: #a27227; font-size: 11px; white-space: nowrap; }
.alert-panel { display: flex; flex-direction: column; }
.count-bubble { width: 32px; height: 32px; border-radius: 50%; display: grid; place-items: center; background: #f0f2ed; color: #7c8a7e; font-family: Georgia, serif; font-weight: 700; font-size: 15px; &.has-count { background: #fff0d7; color: #a66c16; } }
.alert-rule { color: #908b79; font-size: 11.5px; line-height: 1.6; margin: -6px 0 10px; padding-bottom: 10px; border-bottom: 1px dashed #ebe6d8; }
.alert-list { display: grid; gap: 10px; }
.alert-row { display: flex; gap: 9px; align-items: flex-start; .alert-icon { flex-shrink: 0; width: 27px; height: 27px; border-radius: 8px; display: grid; place-items: center; font-size: 14px; } .alert-main { flex: 1; min-width: 0; b { display: block; color: #2f493c; font-size: 12.5px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } span { display: block; margin-top: 3px; color: #939080; font-size: 11px; line-height: 1.5; } } :deep(.el-button) { flex-shrink: 0; padding: 0 0 0 4px; font-size: 11.5px; } }
.bg-honey { background: #faf0dc; color: #b47c21; } .bg-rose { background: #f9eae1; color: #b36140; } .bg-blue { background: #e8f1f5; color: #4a7a95; }
.empty-compact { display: flex; align-items: center; gap: 7px; padding: 18px 0 14px; color: #8e988b; font-size: 12px; line-height: 1.6; .el-icon { font-size: 17px; color: #72a78a; flex-shrink: 0; } }
.panel-foot-link { margin-top: auto; padding-top: 13px; border-top: 1px dashed #ebe5d7; color: #9a6a20; font-size: 11.5px; display: flex; align-items: center; justify-content: space-between; cursor: pointer; &:hover { color: #744b10; } }
.fb-bars { display: grid; gap: 11px; padding: 4px 0 8px; }
.fb-row { display: flex; align-items: center; gap: 10px; .fb-name { width: 70px; flex-shrink: 0; color: #536357; font-size: 12px; } .fb-track { flex: 1; height: 8px; background: #f1eee4; border-radius: 6px; overflow: hidden; i { display: block; height: 100%; border-radius: 6px; background: linear-gradient(90deg, #d39b44, #eac47e); } } b { width: 46px; text-align: right; font-size: 12px; color: #48584c; font-weight: 600; } }
.fb-foot { display: flex; flex-wrap: wrap; gap: 8px 18px; margin-top: 12px; padding-top: 11px; border-top: 1px dashed #ebe5d7; color: #979282; font-size: 11.5px; }
.cost-band { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 13px; div { border: 1px solid #efecdf; background: #faf9f4; border-radius: 10px; padding: 10px 12px; } span { display: block; font-size: 11px; color: #939080; margin-bottom: 5px; } b { color: #224233; font-family: Georgia, 'Noto Serif SC', serif; font-size: 18px; small { font-family: inherit; font-size: 11px; color: #989180; font-weight: 400; } } }
.budget-box { background: #fbf8ef; border: 1px solid #f0e7d3; border-radius: 11px; padding: 12px; }
.budget-row { position: relative; .budget-label { display: flex; justify-content: space-between; gap: 12px; font-size: 11.5px; color: #847b65; margin-bottom: 7px; b { color: #5d5039; font-weight: 600; } } .budget-pct { display: block; text-align: right; margin-top: 4px; font-size: 11px; color: #a77a35; } }
.estimated-note { display: flex; align-items: flex-start; gap: 5px; margin-top: 9px; font-size: 11px; line-height: 1.5; color: #9b8b6d; .el-icon { margin-top: 2px; flex-shrink: 0; } }
.weekly-cards { display: grid; grid-template-columns: repeat(5, 1fr); gap: 7px; margin-bottom: 13px; }
.weekly-card { background: #f9f8f2; border: 1px solid #efebdd; border-radius: 10px; padding: 10px 9px; min-width: 0; span { display: block; font-size: 10.5px; color: #8e8a7b; margin-bottom: 5px; white-space: nowrap; } b { display: block; font-family: Georgia, 'Noto Serif SC', serif; color: #1d3d2e; font-size: 17px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } em { display: flex; flex-wrap: wrap; align-items: baseline; gap: 3px; margin-top: 4px; font-style: normal; font-size: 11px; font-weight: 600; small { font-weight: 400; color: #a09b8a; font-size: 9.5px; } &.is-up { color: #2b8060; } &.is-down { color: #b76245; } &.is-flat { color: #99958a; } } }
.week-bullets { display: grid; gap: 7px; margin-bottom: 10px; }
.week-bullet { display: flex; gap: 8px; align-items: flex-start; span { width: 5px; height: 5px; flex-shrink: 0; border-radius: 50%; background: #d5a553; margin-top: 7px; } p { margin: 0; color: #5c6a60; font-size: 12px; line-height: 1.7; } }
.mini-heading { display: block; color: #8b8473; font-size: 11px; letter-spacing: .04em; text-transform: uppercase; margin: 12px 0 7px; }
.top-product-list { display: flex; flex-direction: column; gap: 5px; }
.top-product { display: flex; justify-content: space-between; align-items: center; gap: 10px; background: #faf8f1; border-radius: 8px; padding: 7px 10px; b { color: #3a5144; font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } span { color: #948d7b; font-size: 11px; white-space: nowrap; flex-shrink: 0; } }
.report-history { margin-top: 4px; }
.report-row { display: flex; justify-content: space-between; gap: 8px; align-items: center; padding: 7px 0; border-bottom: 1px dashed #ede8db; &:last-child { border-bottom: 0; } b { display: block; color: #465a4d; font-size: 12px; font-weight: 600; } span { display: block; color: #999484; font-size: 10.5px; margin-top: 2px; } }
.op-pill { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 20px; font-size: 11px; line-height: 1.5; white-space: nowrap; flex-shrink: 0; &.is-good { background: #e9f4ed; color: #1e724f; } &.is-warn { background: #fbefe1; color: #a36121; } &.is-neutral { background: #eef1f4; color: #536878; } }
.draft-list { display: grid; gap: 10px; }
.draft-row { display: flex; gap: 10px; align-items: flex-start; background: #faf9f4; border: 1px solid #efebdf; border-radius: 11px; padding: 11px 12px; .draft-main { flex: 1; min-width: 0; b { display: block; color: #2d493b; font-size: 13px; margin: 5px 0 3px; } p { margin: 0 0 5px; color: #7c8376; font-size: 11.5px; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; } } }
.draft-tags { display: flex; flex-wrap: wrap; gap: 5px; span { padding: 1px 6px; border-radius: 4px; background: #eef1ea; color: #718174; font-size: 10px; } .draft-source { background: #faf0d9; color: #a57222; } }
.draft-time { color: #a3a092; font-size: 10.5px; }
.review-flow { display: flex; align-items: center; justify-content: space-between; gap: 4px; margin-top: 16px; padding: 12px 11px; background: #fbfaf6; border: 1px dashed #e5dfd0; border-radius: 11px; i { flex: 1; height: 1px; background: #ddd5c3; min-width: 8px; } }
.flow-step { display: flex; flex-direction: column; align-items: center; gap: 2px; span { width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center; font-family: Georgia, serif; font-size: 11px; background: #eeeee8; color: #989587; } b { font-size: 11px; color: #7e7d70; font-weight: 600; } small { font-size: 9.5px; color: #a6a193; white-space: nowrap; } &.done span { background: #e5f1ea; color: #36805f; } &.done b { color: #3c6551; } &.active span { background: #dca23f; color: #fff; box-shadow: 0 0 0 4px rgba(220,162,63,.15); } &.active b { color: #98651a; } }
.draft-dialog-head h3 { margin: 5px 0 7px; font-size: 20px; color: #173429; } .draft-dialog-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; color: #8e8979; font-size: 11.5px; }
.draft-dialog-summary { background: #faf7ed; border: 1px solid #ede5d3; border-radius: 10px; padding: 11px 13px; margin: 0 0 13px; color: #655c48; font-size: 12.5px; line-height: 1.7; }
.draft-body { margin: 0; white-space: pre-wrap; word-break: break-word; background: #fcfbf7; border: 1px solid #ebe5d6; border-radius: 12px; padding: 17px 18px; max-height: 46vh; overflow: auto; color: #364b3f; font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; font-size: 13px; line-height: 1.9; }
.dialog-footer { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.dialog-tip { display: inline-flex; gap: 5px; align-items: center; color: #948e7d; font-size: 11.5px; }
@media (max-width: 1250px) {
  .quick-grid { grid-template-columns: repeat(2, 1fr); }
  .three-col { grid-template-columns: 1fr; }
  .weekly-cards { grid-template-columns: repeat(3, 1fr); }
}
@media (max-width: 900px) {
  .opc-hero { flex-direction: column; padding: 22px; }
  .hero-side { border-left: 0; border-top: 1px solid rgba(214,232,216,.16); padding: 15px 0 0; align-items: flex-start; text-align: left; }
  .hero-people { justify-content: flex-start; }
  .two-col { grid-template-columns: 1fr; }
  .daily-grid { grid-template-columns: repeat(2, 1fr); }
  .quick-grid { grid-template-columns: 1fr; }
}
@keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
</style>
