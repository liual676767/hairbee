<template>
  <div class="page overview" v-loading="loading">
    <div class="page-head">
      <div>
        <div class="eyebrow">Operations Overview</div>
        <h1>运营数据总览</h1>
        <div class="sub">把用户、检测、知识与 AI 费用放在同一张经营驾驶舱里。数据快照：{{ fmtDateTime(data?.generated_at) }}。</div>
      </div>
      <div class="head-actions">
        <el-button plain @click="router.push('/monitor')"><el-icon><Monitor /></el-icon> 实时监控</el-button>
        <el-button type="primary" @click="router.push('/assistant')"><el-icon><Guide /></el-icon> 打开小蜜运营助手</el-button>
      </div>
    </div>

    <div v-if="loadError" class="card card-pad error-box">
      <el-icon><WarningFilled /></el-icon>
      <div><b>运营数据加载失败</b><span>{{ loadError }}</span></div>
      <el-button size="small" @click="load">重试</el-button>
    </div>

    <section v-if="data" class="card card-pad">
      商品收藏 {{ num(m.product_favorites) }} 次　养护计划 {{ num(m.care_plans) }} 份　打卡 {{ num(m.checkins) }} 次　
      检测完成率 {{ m.analyses_total ? (100*m.analyses_done/m.analyses_total).toFixed(1)+'%' : '暂无检测' }}
    </section>
    <section v-if="data" class="kpi-grid">
      <article v-for="k in kpiCards" :key="k.label" class="card kpi-card" :class="k.tone">
        <div class="kpi-head">
          <span>{{ k.label }}</span>
          <span class="kpi-ico"><el-icon><component :is="k.icon" /></el-icon></span>
        </div>
        <div class="kpi-value"><b>{{ k.value }}</b><small v-if="k.unit">{{ k.unit }}</small></div>
        <div class="kpi-foot">
          <span class="kpi-delta" :class="k.deltaTone">{{ k.delta }}</span>
          <span>{{ k.hint }}</span>
        </div>
      </article>
    </section>

    <section class="main-grid">
      <div class="card card-pad trend-card">
        <div class="card-title-row">
          <div>
            <h3>业务与 AI 消耗趋势</h3>
            <div class="hint">近 14 个自然日 · 用户增长、发质检测与 AI 成本（估算）</div>
          </div>
          <div class="legend-pills">
            <span><i style="background:#245442"></i>新增用户</span>
            <span><i style="background:#e7aa45"></i>检测任务</span>
            <span><i style="background:#8b9b87"></i>生成报告</span>
          </div>
        </div>
        <EChart :option="trendOption" height="300px" />
        <div class="trend-strip">
          <div><span>累计检测任务</span><b>{{ num(m.analyses_total) }}</b></div>
          <div><span>已完成检测</span><b>{{ num(m.analyses_done) }}</b></div>
          <div><span>已生成报告</span><b>{{ num(m.reports_total) }}</b></div>
          <div><span>今日调用次数</span><b>{{ num(m.ai_calls_today) }}</b></div>
          <div><span>今日 Token</span><b>{{ compact(numRaw(m.ai_tokens_today)) }}</b></div>
        </div>
      </div>

      <div class="side-stack">
        <div class="card card-pad">
          <div class="card-title-row">
            <h3>检测任务状态</h3>
            <span class="hint">实时聚合</span>
          </div>
          <div class="donut-wrap">
            <EChart :option="stateOption" height="190px" />
            <div v-if="!stateList.length" class="donut-center"><b>0</b><span>暂无任务</span></div>
          </div>
          <div class="donut-legend">
            <div v-for="(s, i) in stateList" :key="s.name">
              <i :style="{ background: palette[i % palette.length] }"></i>
              <span>{{ statusLabel(s.name) }}</span><b>{{ num(s.value) }}</b>
            </div>
            <div v-if="!stateList.length" class="muted tiny">尚无发质检测任务，首条检测完成后将在此展示状态分布。</div>
          </div>
        </div>
        <div class="card card-pad">
          <div class="card-title-row">
            <h3>用户反馈分类</h3>
            <router-link to="/feedback" class="hint link">全部反馈 →</router-link>
          </div>
          <EChart :option="feedbackOption" height="170px" />
        </div>
      </div>
    </section>

    <section class="bottom-grid">
      <div class="card card-pad">
        <div class="card-title-row">
          <div><h3>待处理提醒</h3><div class="hint">来自审核队列、商品资料与反馈闭环</div></div>
          <span class="pill" :class="totalAlerts ? 'warning' : 'success'">{{ totalAlerts ? totalAlerts + ' 项待处理' : '运营状态良好' }}</span>
        </div>
        <div class="alert-grid">
          <router-link v-for="a in alertCards" :key="a.key" :to="a.to" class="alert-item" :class="{ active: a.count > 0 }">
            <span class="alert-ico"><el-icon><component :is="a.icon" /></el-icon></span>
            <div class="alert-main">
              <div class="alert-title">{{ a.label }} <b :class="{ hot: a.count > 0 }">{{ a.count }}</b></div>
              <div class="alert-desc">{{ a.desc }}</div>
            </div>
            <el-icon class="arrow"><ArrowRight /></el-icon>
          </router-link>
        </div>
        <div v-if="data?.alerts?.stale_prices?.rule" class="rule-note">
          <el-icon><InfoFilled /></el-icon>{{ data.alerts.stale_prices.rule }}；商品完整度阈值 {{ data.alerts.incomplete_products?.threshold ?? 80 }} 分。
        </div>
      </div>

      <div class="card card-pad">
        <div class="card-title-row">
          <div><h3>最近发质检测</h3><div class="hint">最新进入系统的检测任务</div></div>
          <router-link to="/analyses" class="hint link">查看全部 →</router-link>
        </div>
        <div v-if="data?.recent_analyses?.length" class="mini-list">
          <div v-for="a in data.recent_analyses" :key="a.id" class="mini-row">
            <span class="mini-avatar"><el-icon><Camera /></el-icon></span>
            <div class="mini-main"><b>{{ a.nickname || a.user_nickname || a.user_name || a.user_id || '用户' }}</b><span>{{ fmtDateTime(a.created_at) }}</span></div>
            <span class="pill" :class="statusTone(a.status)">{{ statusLabel(a.status) }}</span>
          </div>
        </div>
        <div v-else class="empty-box"><strong>还没有发质检测记录</strong>用户完成问卷与图片上传后，检测任务会同步出现在这里。</div>
      </div>

      <div class="card card-pad">
        <div class="card-title-row">
          <div><h3>最近操作审计</h3><div class="hint">关键管理动作已留痕</div></div>
          <router-link to="/audit" class="hint link">审计日志 →</router-link>
        </div>
        <div v-if="data?.recent_audit?.length" class="audit-list">
          <div v-for="a in data.recent_audit.slice(0, 6)" :key="a.id" class="audit-row">
            <span class="audit-dot"></span>
            <div class="audit-main"><b>{{ actionLabel(a.action) }}</b><span>{{ a.actor_username || a.actor_type || 'system' }} · {{ fmtDateTime(a.created_at) }}</span></div>
            <span class="pill plain">{{ a.resource || 'system' }}</span>
          </div>
        </div>
        <div v-else class="empty-box"><strong>暂无审计记录</strong>管理员的关键修改动作将记录在此。</div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowRight, Bell, Camera, ChatDotRound, Coin, Collection, Document, EditPen, Guide, InfoFilled,
  Monitor, User, WarningFilled
} from '@element-plus/icons-vue'
import { fetchOverview } from '@/api/ops'
import { errorMessage } from '@/api/http'
import { cents, fmtDateTime, money, num, statusLabel, statusTone } from '@/utils/format'
import EChart from '@/components/EChart.vue'

const router = useRouter()
const loading = ref(false)
const loadError = ref('')
const data = ref<any>(null)
const palette = ['#245442', '#e7aa45', '#6e8f7b', '#c87b59', '#5d7ea3', '#9b8a62', '#89a38f']
const m = computed<any>(() => data.value?.metrics || {})
const numRaw = (v: any) => Number(v || 0)
function compact(v: number) {
  if (v >= 1000000) return (v / 1000000).toFixed(2) + 'M'
  if (v >= 1000) return (v / 1000).toFixed(1) + 'K'
  return String(v)
}

const totalAlerts = computed(() => {
  const a = data.value?.alerts || {}
  return Object.values(a).reduce((sum: number, item: any) => sum + Number(item?.count || 0), 0)
})
const kpiCards = computed(() => [
  { label: '在册用户', value: num(m.value.users_total), unit: '人', icon: User, tone: 'green', delta: `今日 +${m.value.users_today || 0}`, deltaTone: 'good', hint: '真实用户主数据' },
  { label: '发质检测任务', value: num(m.value.analyses_total), unit: '次', icon: Camera, tone: 'honey', delta: `今日 +${m.value.analyses_today || 0}`, deltaTone: 'good', hint: `已完成 ${m.value.analyses_done || 0} 次` },
  { label: '今日 AI 调用', value: num(m.value.ai_calls_today), unit: '次', icon: Monitor, tone: 'slate', delta: `${compact(numRaw(m.value.ai_tokens_today))} Tokens`, deltaTone: 'normal', hint: '跨五个专业智能体' },
  { label: '本月 AI 费用（估算）', value: money(m.value.ai_cost_cny_month), unit: '', icon: Coin, tone: 'rust', delta: `今日 ${money(m.value.ai_cost_cny_today)}`, deltaTone: 'normal', hint: '未获取账单时按配置单价估算' }
])

const alertDefs = [
  { key: 'pending_knowledge', label: '待审核知识', desc: '专业知识库草稿待人工审核', icon: Collection, to: '/knowledge?status=pending_review' },
  { key: 'stale_prices', label: '价格过期提醒', desc: '上架商品价格超过阈值未复核', icon: Bell, to: '/products' },
  { key: 'incomplete_products', label: '商品信息待完善', desc: '低于完整度阈值的在售商品', icon: Document, to: '/products' },
  { key: 'pending_content', label: '营销内容待审', desc: 'AI 草稿与待发布内容', icon: EditPen, to: '/content?status=pending_review' },
  { key: 'pending_feedback', label: '用户反馈待回复', desc: '待处理与跟进中的用户声音', icon: ChatDotRound, to: '/feedback?status=pending' }
]
const alertCards = computed(() => alertDefs.map((d) => ({ ...d, count: Number(data.value?.alerts?.[d.key]?.count || 0) })))

const stateList = computed(() => (data.value?.analysis_states || []).map((s: any) => ({ name: s.status || s.name || s.state, value: Number(s.count ?? s.value ?? 0) })).filter((s: any) => s.value > 0))
const stateOption = computed(() => ({
  tooltip: { trigger: 'item' },
  color: palette,
  series: [{
    type: 'pie', radius: ['64%', '86%'], center: ['50%', '50%'], avoidLabelOverlap: true,
    itemStyle: { borderColor: '#fff', borderWidth: 3, borderRadius: 6 },
    label: { show: false },
    data: stateList.value.length ? stateList.value : [{ name: '暂无任务', value: 1, itemStyle: { color: '#edf0ea' } }]
  }]
}))

const feedbackList = computed(() => data.value?.feedback_categories || [])
const feedbackLabel: Record<string, string> = { suggestion: '建议', complaint: '投诉', bug: '故障', praise: '表扬', consult: '咨询', other: '其他' }
const feedbackOption = computed(() => {
  const arr = [...feedbackList.value].reverse()
  return {
    grid: { left: 12, right: 22, top: 6, bottom: 2, containLabel: true },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    xAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef0ea' } }, axisLabel: { color: '#98a39c', fontSize: 10 } },
    yAxis: { type: 'category', data: arr.map((f: any) => feedbackLabel[f.name] || f.name), axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: '#5d6b63', fontSize: 11 } },
    series: [{ type: 'bar', data: arr.map((f: any) => f.value), barWidth: 11, itemStyle: { color: '#e7aa45', borderRadius: [0, 6, 6, 0] }, showBackground: true, backgroundStyle: { color: '#f4f5f1', borderRadius: 6 } }]
  }
})

const trendOption = computed(() => {
  const t = data.value?.trend || {}
  const dates = (t.dates || []).map((d: string) => String(d).slice(5))
  return {
    color: ['#245442', '#e7aa45', '#8b9b87'],
    tooltip: { trigger: 'axis', backgroundColor: '#10231c', borderWidth: 0, textStyle: { color: '#eef4ee', fontSize: 12 }, axisPointer: { type: 'line', lineStyle: { color: '#ccd6cd', type: 'dashed' } } },
    legend: { show: false },
    grid: { left: 12, right: 18, top: 18, bottom: 8, containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: dates, axisLine: { lineStyle: { color: '#dfe5dc' } }, axisTick: { show: false }, axisLabel: { color: '#8a978f', fontSize: 10.5 } },
    yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef1eb', type: 'dashed' } }, axisLabel: { color: '#98a39c', fontSize: 10.5 } },
    series: [
      { name: '新增用户', type: 'line', smooth: 0.4, data: t.users || [], symbol: 'circle', symbolSize: 5, showSymbol: false, lineStyle: { width: 2.5 }, areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(36,84,66,.18)' }, { offset: 1, color: 'rgba(36,84,66,0)' }] } } },
      { name: '检测任务', type: 'line', smooth: 0.4, data: t.analyses || [], symbol: 'circle', symbolSize: 5, showSymbol: false, lineStyle: { width: 2.5 } },
      { name: '生成报告', type: 'line', smooth: 0.4, data: t.reports || [], symbol: 'circle', symbolSize: 4, showSymbol: false, lineStyle: { width: 1.8, type: 'dashed' } }
    ]
  }
})

const actionMap: Record<string, string> = {
  'admin.login': '管理员登录', 'ops.products.update': '更新商品资料', 'ops.products.create': '新增商品', 'ops.products.delete': '删除商品',
  'ops.knowledge.update': '更新知识库并重向量化', 'ops.questionnaires.update': '更新问卷版本', 'ops.reco.update': '调整推荐算法权重',
  'ops.content.review': '审核运营内容', 'ops.settings.update': '修改系统设置'
}
function actionLabel(a: string) { return actionMap[a] || a?.replace(/^ops\./, '').replace(/\./g, ' · ') || '系统操作' }

async function load() {
  loading.value = true
  loadError.value = ''
  try { data.value = await fetchOverview() }
  catch (e) { loadError.value = errorMessage(e); ElMessage.error(loadError.value) }
  finally { loading.value = false }
}
onMounted(load)
</script>

<style scoped lang="scss">
.kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 18px; }
.kpi-card { position: relative; padding: 18px 20px 16px; overflow: hidden; transition: transform .2s, box-shadow .2s; }
.kpi-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); }
.kpi-card::after { content: ""; position: absolute; right: -32px; top: -32px; width: 100px; height: 100px; border-radius: 50%; background: var(--soft); opacity: .6; }
.kpi-card.green { --soft: #e5f0e9; --accent: #245442; }
.kpi-card.honey { --soft: #fdf1d9; --accent: #b87d22; }
.kpi-card.slate { --soft: #e8eeea; --accent: #4b675a; }
.kpi-card.rust { --soft: #f8e9df; --accent: #af6a44; }
.kpi-head { display: flex; justify-content: space-between; align-items: center; font-size: 12.5px; color: #67786e; font-weight: 600; position: relative; z-index: 1; }
.kpi-ico { width: 32px; height: 32px; border-radius: 10px; background: var(--soft); color: var(--accent); display: grid; place-items: center; font-size: 16px; }
.kpi-value { display: flex; align-items: baseline; gap: 5px; margin: 9px 0 10px; position: relative; z-index: 1; }
.kpi-value b { font-size: 29px; font-weight: 800; letter-spacing: -.8px; color: var(--forest-950); font-variant-numeric: tabular-nums; line-height: 1.1; }
.kpi-value small { font-size: 11.5px; color: var(--ink-mute); }
.kpi-foot { display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--ink-mute); position: relative; z-index: 1; white-space: nowrap; }
.kpi-delta { font-size: 10.5px; font-weight: 700; padding: 2px 6px; border-radius: 5px; background: #eef3ef; color: #45705c; }
.kpi-delta.good { background: #e5f2ea; color: #2d7857; }
.main-grid { display: grid; grid-template-columns: minmax(0, 1.75fr) minmax(280px, 1fr); gap: 16px; margin-bottom: 18px; }
.trend-card { min-width: 0; }
.hint { font-size: 11.5px; color: var(--ink-mute); }
.link { color: var(--forest-600); font-weight: 600; }
.legend-pills { display: flex; gap: 14px; flex-wrap: wrap; }
.legend-pills span { font-size: 11px; color: #6d7d73; display: inline-flex; align-items: center; gap: 5px; }
.legend-pills i { width: 8px; height: 8px; border-radius: 3px; display: inline-block; }
.trend-strip { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; border-top: 1px solid #eef0ea; padding-top: 15px; margin-top: 4px; }
.trend-strip div { display: flex; flex-direction: column; gap: 4px; padding-left: 12px; border-left: 1px solid #edf0ea; }
.trend-strip div:first-child { border-left: 0; padding-left: 0; }
.trend-strip span { font-size: 10.5px; color: #8c9a91; }
.trend-strip b { font-size: 16px; color: var(--forest-950); font-weight: 700; font-variant-numeric: tabular-nums; }
.side-stack { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.donut-wrap { position: relative; }
.donut-center { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; pointer-events: none; }
.donut-center b { font-size: 25px; color: var(--forest-950); line-height: 1; }
.donut-center span { font-size: 10px; color: var(--ink-mute); margin-top: 5px; }
.donut-legend { display: flex; flex-wrap: wrap; gap: 8px 16px; justify-content: center; min-height: 20px; }
.donut-legend div { display: flex; align-items: center; gap: 5px; font-size: 11px; color: #607067; }
.donut-legend i { width: 6px; height: 6px; border-radius: 50%; }
.donut-legend b { color: var(--forest-950); margin-left: 2px; }
.tiny { font-size: 11px; line-height: 1.7; text-align: center; }
.bottom-grid { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr) minmax(0, 1fr); gap: 16px; align-items: start; }
.alert-grid { display: flex; flex-direction: column; gap: 7px; }
.alert-item { display: flex; align-items: center; gap: 11px; padding: 10px 11px; border-radius: 11px; border: 1px solid #edf0ea; background: #fbfbf8; transition: .18s; }
.alert-item:hover { border-color: #d8e1d8; background: #fff; }
.alert-item.active { background: #fffaf0; border-color: #f2e1be; }
.alert-ico { width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center; background: #eef2ee; color: #607a6c; font-size: 14px; flex-shrink: 0; }
.alert-item.active .alert-ico { background: #fff0d2; color: #b2791f; }
.alert-main { flex: 1; min-width: 0; }
.alert-title { font-size: 12px; font-weight: 700; color: #2c4035; display: flex; gap: 7px; align-items: center; }
.alert-title b { font-size: 13px; color: #5f7a6b; font-variant-numeric: tabular-nums; }
.alert-title b.hot { color: #b57418; }
.alert-desc { font-size: 10.5px; color: #8c9a91; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.arrow { color: #b5c1b8; font-size: 12px; }
.rule-note { display: flex; align-items: flex-start; gap: 6px; margin-top: 12px; padding-top: 11px; border-top: 1px dashed #e7e9e1; color: #8b978d; font-size: 10.5px; line-height: 1.7; }
.rule-note .el-icon { margin-top: 2px; color: #9aab9d; }
.mini-list, .audit-list { display: flex; flex-direction: column; }
.mini-row { display: flex; align-items: center; gap: 10px; padding: 9px 0; border-bottom: 1px solid #f1f2ed; }
.mini-row:last-child { border-bottom: 0; }
.mini-avatar { width: 29px; height: 29px; border-radius: 9px; background: #edf3ef; color: #47705d; display: grid; place-items: center; font-size: 14px; flex-shrink: 0; }
.mini-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.mini-main b { font-size: 12px; color: #31473b; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mini-main span { font-size: 10px; color: #91a096; }
.audit-row { display: flex; align-items: center; gap: 9px; padding: 8px 0; border-bottom: 1px solid #f1f2ed; }
.audit-row:last-child { border-bottom: 0; }
.audit-dot { width: 6px; height: 6px; border-radius: 50%; background: #9bb5a4; box-shadow: 0 0 0 3px #edf4ef; margin-left: 2px; flex-shrink: 0; }
.audit-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.audit-main b { font-size: 11.5px; font-weight: 600; color: #3a4e42; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.audit-main span { font-size: 10px; color: #92a097; }
.audit-row .pill { font-size: 9.5px; padding: 2px 7px; }
.error-box { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; border-color: #f0d9d3; background: #fff9f7; color: #a95145; }
.error-box div { flex: 1; display: flex; flex-direction: column; gap: 3px; } .error-box b { font-size: 13px; } .error-box span { font-size: 11.5px; color: #9a6a62; }
@media (max-width: 1320px) { .bottom-grid { grid-template-columns: 1.2fr 1fr; } .bottom-grid > :first-child { grid-column: span 2; } .alert-grid { display: grid; grid-template-columns: 1fr 1fr; } }
@media (max-width: 1120px) { .kpi-grid { grid-template-columns: 1fr 1fr; } .main-grid { grid-template-columns: 1fr; } .side-stack { display: grid; grid-template-columns: 1fr 1fr; } }
@media (max-width: 780px) { .bottom-grid, .side-stack { grid-template-columns: 1fr; } .bottom-grid > :first-child { grid-column: auto; } .alert-grid { grid-template-columns: 1fr; } .trend-strip { grid-template-columns: repeat(3, 1fr); gap: 12px; } }
</style>
