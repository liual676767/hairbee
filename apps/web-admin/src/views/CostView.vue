<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight, Coin, Cpu, DataAnalysis, Histogram, Money, Refresh, Setting, Tickets,
  Timer, TrendCharts, WarningFilled
} from '@element-plus/icons-vue'
import EChart from '@/components/EChart.vue'
import { fetchCost } from '@/api/ops'
import { fmtDateTime, num, shortId } from '@/utils/format'

const router = useRouter()
const loading = ref(false)
const error = ref('')
const data = ref<any>({})

const summary = computed(() => data.value.summary || {})
const today = computed(() => data.value.today || {})
const month = computed(() => data.value.month || {})
const daily = computed<any[]>(() => data.value.daily || [])
const byAgent = computed<any[]>(() => data.value.by_agent || [])
const byModel = computed<any[]>(() => data.value.by_model || [])
const recent = computed<any[]>(() => data.value.recent_detections || [])
const pricing = computed<any[]>(() => data.value.pricing || [])
const isEstimated = computed(() => Boolean(data.value.is_estimated))
const costBasis = computed(() => data.value.cost_basis || '估算费用：未获取到真实计费账单，仅作为运营参考')

function yuan(v: any, digits = 4) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  return `¥${Number(v).toFixed(digits)}`
}
function latency(v: any) {
  if (v === null || v === undefined) return '—'
  const n = Number(v)
  return n >= 1000 ? `${(n / 1000).toFixed(2)} s` : `${Math.round(n)} ms`
}
function rate(v: any) {
  if (v === null || v === undefined) return '—'
  return `${Number(v).toFixed(1)}%`
}
function pct(v: any) {
  if (v === null || v === undefined) return 0
  return Math.min(100, Number(v))
}
function progressColor(v: any) {
  const n = Number(v || 0)
  if (n >= 100) return '#c2573d'
  if (n >= 80) return '#d28f37'
  return '#3e7c61'
}
function modalityLabel(m: string) {
  return ({ text: '文本', vision: '视觉', image: '图像', embedding: '向量' } as Record<string, string>)[m] || m || '—'
}
function priceOrDash(v: any) {
  if (v === null || v === undefined) return '—'
  return `¥${Number(v).toFixed(2)}`
}
function pricingNote(p: any) {
  return [
    p.input_price_per_million != null ? `输入 ¥${Number(p.input_price_per_million).toFixed(2)} / 百万 token` : '',
    p.output_price_per_million != null ? `输出 ¥${Number(p.output_price_per_million).toFixed(2)} / 百万 token` : '',
    p.image_price_per_call != null ? `图片 ¥${Number(p.image_price_per_call).toFixed(3)} / 次` : '',
    p.embedding_price_per_million != null ? `向量 ¥${Number(p.embedding_price_per_million).toFixed(2)} / 百万 token` : '',
  ].filter(Boolean).join('；') || '暂无单价配置'
}

const kpiCards = computed(() => [
  { label: '单次检测成本', value: yuan(summary.value.cost_per_detection_cny), icon: Timer, tone: 'gold', hint: `按 ${summary.value.sampled_analyses ?? 0} 个有调用样本的检测任务平均` },
  { label: '每日 AI 成本', value: yuan(today.value.cost_cny), icon: DataAnalysis, tone: 'green', hint: `今日 ${num(today.value.calls)} 次调用 · 预算 ${yuan(today.value.budget_cny, 2)}` },
  { label: '每月 AI 成本', value: yuan(month.value.cost_cny), icon: TrendCharts, tone: 'blue', hint: `本月 ${num(month.value.calls)} 次调用 · 预算 ${yuan(month.value.budget_cny, 2)}` },
  { label: '失败调用成本', value: yuan(summary.value.failed_cost_cny), icon: WarningFilled, tone: 'rose', hint: `失败 ${num(summary.value.failed_calls)} 次，仍计入已观测费用` },
  { label: '平均响应时间', value: latency(summary.value.avg_latency_ms), icon: Timer, tone: 'ink', hint: '全部模型调用 latency_ms 平均值' },
  { label: 'P90 响应时间', value: latency(summary.value.p90_latency_ms), icon: Histogram, tone: 'plum', hint: '90% 的调用耗时低于该值' },
])

const dailyOption = computed(() => {
  const rows = daily.value
  return {
    color: ['#78a68c', '#d9a146'],
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(20,45,34,.94)',
      borderWidth: 0,
      padding: [9, 12],
      textStyle: { color: '#f3f0e4', fontSize: 12 },
      axisPointer: { type: 'line', lineStyle: { color: '#c9c3b1', type: 'dashed' } },
      formatter: (params: any[]) => {
        if (!params?.length) return ''
        const idx = params[0].dataIndex
        const r = rows[idx] || {}
        return `<b>${r.date || ''}</b><br/>模型调用：${num(r.calls)} 次（失败 ${num(r.failed_calls)}）<br/>Token：${num(r.tokens)}<br/>估算费用：¥${Number(r.cost_cny || 0).toFixed(4)} ${r.is_estimated ? '（估算）' : ''}`
      }
    },
    legend: { top: 0, right: 6, itemWidth: 14, itemHeight: 7, icon: 'roundRect', textStyle: { color: '#8d8979', fontSize: 11 }, data: ['模型调用（次）', '估算费用（元）'] },
    grid: { left: 44, right: 52, top: 36, bottom: 27 },
    xAxis: {
      type: 'category', boundaryGap: true, data: rows.map((r: any) => String(r.date).slice(5)),
      axisLine: { lineStyle: { color: '#ddd8cb' } }, axisTick: { show: false },
      axisLabel: { color: '#989181', fontSize: 10, interval: 4 }
    },
    yAxis: [
      { type: 'value', name: '调用', minInterval: 1, nameTextStyle: { color: '#9d9786', fontSize: 10 }, splitLine: { lineStyle: { color: '#efebe1', type: 'dashed' } }, axisLabel: { color: '#9d9786', fontSize: 10 } },
      { type: 'value', name: '费用/元', nameTextStyle: { color: '#b08c50', fontSize: 10 }, splitLine: { show: false }, axisLabel: { color: '#b08c50', fontSize: 10 } }
    ],
    series: [
      { name: '模型调用（次）', type: 'bar', barWidth: 8, data: rows.map((r: any) => Number(r.calls || 0)), itemStyle: { color: '#7da68f', borderRadius: [3, 3, 0, 0] }, emphasis: { itemStyle: { color: '#4d8568' } } },
      { name: '估算费用（元）', type: 'line', yAxisIndex: 1, smooth: 0.35, symbol: 'circle', symbolSize: 5, showSymbol: false, data: rows.map((r: any) => Number(r.cost_cny || 0)), lineStyle: { width: 2.2, color: '#d5a04a' }, itemStyle: { color: '#d5a04a' }, areaStyle: { color: 'rgba(224,170,78,.12)' } }
    ]
  }
})

const modelOption = computed(() => {
  const rows = byModel.value
  const totalCost = rows.reduce((s, r) => s + Number(r.cost_cny || 0), 0)
  const useCalls = totalCost <= 0
  const palette = ['#2d6a50', '#d8a345', '#688fa8', '#9b78a5', '#c17a5c', '#829177', '#c7b687']
  return {
    color: palette,
    tooltip: {
      trigger: 'item', backgroundColor: 'rgba(20,45,34,.94)', borderWidth: 0, textStyle: { color: '#f3f0e4', fontSize: 12 },
      formatter: (p: any) => `${p.marker} ${p.name}<br/>${useCalls ? '调用 ' + num(p.value) + ' 次' : '估算费用 ¥' + Number(p.value).toFixed(4)} · ${p.percent.toFixed(1)}%`
    },
    legend: { orient: 'vertical', right: 0, top: 'middle', itemWidth: 8, itemHeight: 8, icon: 'circle', itemGap: 10, textStyle: { color: '#7e8477', fontSize: 10.5 }, formatter: (name: string) => name.length > 21 ? `${name.slice(0, 19)}…` : name },
    series: [{
      name: useCalls ? '调用次数' : '估算费用',
      type: 'pie', radius: ['56%', '78%'], center: ['33%', '52%'], avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 2, borderRadius: 4 },
      label: { show: false }, labelLine: { show: false }, emphasis: { scale: true, scaleSize: 4 },
      data: rows.map((r: any) => ({ name: r.model || '未标记', value: useCalls ? Number(r.calls || 0) : Number(r.cost_cny || 0) }))
    }]
  }
})
const modelDonutLabel = computed(() => byModel.value.reduce((s, r) => s + Number(r.cost_cny || 0), 0) > 0 ? '费用占比' : '调用占比')
const modelDonutTotal = computed(() => byModel.value.reduce((s, r) => s + Number(r.cost_cny || 0), 0) > 0
  ? `¥${byModel.value.reduce((s, r) => s + Number(r.cost_cny || 0), 0).toFixed(4)}`
  : `${num(byModel.value.reduce((s, r) => s + Number(r.calls || 0), 0))} 次`)

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await fetchCost()
  } catch (e: any) {
    error.value = e?.message || 'AI 成本数据加载失败'
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <div class="page cost-page">
    <header class="page-head">
      <div>
        <div class="eyebrow">COMPUTE &amp; MODEL COST GOVERNANCE</div>
        <h1>算力与模型成本管理</h1>
        <p>统一核算文本、视觉与向量模型调用成本：看清单次检测花费、每日 / 每月消耗、各智能体成本、响应时间与预算使用情况。</p>
      </div>
      <div class="head-actions">
        <el-button plain :loading="loading" @click="load"><el-icon><Refresh /></el-icon>刷新成本</el-button>
        <el-button type="primary" class="btn-forest" @click="router.push('/models')"><el-icon><Setting /></el-icon>模型与单价配置</el-button>
      </div>
    </header>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="mb-14" />

    <div class="basis-banner" :class="{ estimated: isEstimated }">
      <div class="basis-icon"><el-icon><WarningFilled /></el-icon></div>
      <div class="basis-copy">
        <b>{{ isEstimated ? '当前包含估算费用，不能视为服务商正式账单' : '费用基于已记录的模型定价与调用用量' }}</b>
        <span>{{ costBasis }}。费用币种 {{ data.currency || 'CNY' }}；模型单价可在「AI模型配置」中维护。数据快照：{{ data.generated_at ? fmtDateTime(data.generated_at) : '—' }}</span>
      </div>
      <div class="basis-tags">
        <span :class="{ warn: isEstimated }">{{ isEstimated ? '估算口径' : '已配置单价' }}</span>
        <span v-if="Number(summary.estimated_calls || 0) > 0" class="warn">{{ summary.estimated_calls }} 次调用未匹配真实单价</span>
        <span v-if="!summary.total_calls" class="muted">尚无调用记录</span>
      </div>
    </div>

    <section class="kpi-grid" v-loading="loading">
      <article v-for="k in kpiCards" :key="k.label" class="kpi-card" :class="`tone-${k.tone}`">
        <div class="kpi-top"><span>{{ k.label }}</span><span class="kpi-ico"><el-icon><component :is="k.icon" /></el-icon></span></div>
        <div class="kpi-value">{{ k.value }}</div>
        <div class="kpi-hint">{{ k.hint }}</div>
      </article>
    </section>

    <section class="usage-strip">
      <div><span>累计模型调用</span><b>{{ num(summary.total_calls) }}</b><small>次</small></div>
      <i></i>
      <div><span>调用成功率</span><b>{{ rate(summary.success_rate) }}</b><small>{{ num(summary.success_calls) }} 成功 · {{ num(summary.failed_calls) }} 失败</small></div>
      <i></i>
      <div><span>累计 Token</span><b>{{ num(summary.total_tokens) }}</b><small>tokens</small></div>
      <i></i>
      <div><span>累计估算费用</span><b>{{ yuan(summary.total_cost_cny) }}</b><small>CNY</small></div>
      <i></i>
      <div><span>单次调用平均成本</span><b>{{ yuan(summary.cost_per_call_cny, 5) }}</b><small>按全部调用平均</small></div>
      <i></i>
      <div><span>已记录 / 估算调用</span><b>{{ num(summary.priced_calls) }} <small class="slash">/</small> {{ num(summary.estimated_calls) }}</b><small>priced_calls / estimated_calls</small></div>
    </section>

    <div class="cost-two-col">
      <section class="panel trend-panel">
        <div class="panel-head">
          <div><div class="eyebrow">30-DAY COST TREND</div><h2>近 30 天调用与费用趋势</h2></div>
          <span class="hint">按北京时间自然日聚合 · 费用为估算口径</span>
        </div>
        <EChart :option="dailyOption" height="292px" />
      </section>

      <section class="panel budget-panel">
        <div class="panel-head">
          <div><div class="eyebrow">BUDGET CONSUMPTION</div><h2>预算消耗比例</h2></div>
          <router-link to="/settings" class="text-link">预算设置 <el-icon><ArrowRight /></el-icon></router-link>
        </div>
        <div class="budget-item">
          <div class="budget-head">
            <div><span class="budget-name">今日预算</span><small>每日重置 · 北京时间</small></div>
            <div class="budget-num"><b>{{ yuan(today.cost_cny) }}</b><span>/ {{ yuan(today.budget_cny, 2) }}</span></div>
          </div>
          <div class="budget-track"><div class="budget-fill" :style="{ width: pct(today.budget_pct) + '%', background: progressColor(today.budget_pct) }"></div></div>
          <div class="budget-foot">
            <span>已消耗 <b :style="{ color: progressColor(today.budget_pct) }">{{ today.budget_pct === null || today.budget_pct === undefined ? '未设置预算' : Number(today.budget_pct).toFixed(2) + '%' }}</b></span>
            <span>{{ num(today.calls) }} 次调用 · {{ num(today.tokens) }} tokens</span>
          </div>
        </div>
        <div class="budget-item">
          <div class="budget-head">
            <div><span class="budget-name">本月预算</span><small>每月 1 日重置</small></div>
            <div class="budget-num"><b>{{ yuan(month.cost_cny) }}</b><span>/ {{ yuan(month.budget_cny, 2) }}</span></div>
          </div>
          <div class="budget-track"><div class="budget-fill" :style="{ width: pct(month.budget_pct) + '%', background: progressColor(month.budget_pct) }"></div></div>
          <div class="budget-foot">
            <span>已消耗 <b :style="{ color: progressColor(month.budget_pct) }">{{ month.budget_pct === null || month.budget_pct === undefined ? '未设置预算' : Number(month.budget_pct).toFixed(2) + '%' }}</b></span>
            <span>{{ num(month.calls) }} 次调用 · {{ num(month.tokens) }} tokens</span>
          </div>
        </div>
        <div class="budget-note"><el-icon><WarningFilled /></el-icon>预算仅用于成本预警观测；当前接口未启用自动熔断。超过 80% 会以琥珀色提示，达到 100% 以红色提示。</div>
      </section>
    </div>

    <div class="cost-two-col lower">
      <section class="panel">
        <div class="panel-head">
          <div><div class="eyebrow">COST BY AGENT</div><h2>各智能体成本与响应</h2></div>
          <span class="hint">{{ byAgent.length }} 个有调用记录的智能体</span>
        </div>
        <div v-if="byAgent.length" class="data-table-wrap">
          <table class="data-table">
            <thead><tr><th>智能体</th><th>调用</th><th>成功率</th><th>Token</th><th>估算费用</th><th>失败成本</th><th>平均 / P90</th></tr></thead>
            <tbody>
              <tr v-for="a in byAgent" :key="a.agent">
                <td><b class="agent-cell">{{ a.agent }}</b></td>
                <td>{{ num(a.calls) }}<small v-if="a.failed_calls"> · 失败 {{ a.failed_calls }}</small></td>
                <td><span class="rate-chip" :class="{ low: a.success_rate !== null && a.success_rate < 90 }">{{ rate(a.success_rate) }}</span></td>
                <td>{{ num(a.tokens) }}</td>
                <td><b>{{ yuan(a.cost_cny) }}</b></td>
                <td :class="{ 'rose-text': Number(a.failed_cost_cny || 0) > 0 }">{{ yuan(a.failed_cost_cny) }}</td>
                <td class="nowrap">{{ latency(a.avg_latency_ms) }} <span class="slash">/</span> {{ latency(a.p90_latency_ms) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="empty-box">
          <div class="empty-mark">费</div>
          <b>暂无智能体调用成本</b>
          <p>真实模型调用成功后，ai_calls 日志会按智能体、模型、Token、耗时与费用汇总到这里。</p>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div><div class="eyebrow">COST BY MODEL</div><h2>{{ modelDonutLabel }} · 按模型</h2></div>
          <span class="hint">{{ byModel.length }} 个模型</span>
        </div>
        <div v-if="byModel.length" class="model-donut-wrap">
          <div class="donut-chart">
            <EChart :option="modelOption" height="222px" />
            <div class="donut-center"><b>{{ modelDonutTotal }}</b><span>{{ modelDonutLabel }}</span></div>
          </div>
          <div class="model-mini-list">
            <div v-for="m in byModel" :key="`${m.provider}-${m.model}-${m.modality}`" class="model-mini-row">
              <div><b>{{ m.model || '未标记' }}</b><span>{{ m.provider || '未知提供方' }} · {{ modalityLabel(m.modality) }}</span></div>
              <div class="model-mini-num"><b>{{ num(m.calls) }} 次</b><span>{{ yuan(m.cost_cny) }}<template v-if="m.is_estimated !== false"> · 估算</template></span></div>
            </div>
          </div>
        </div>
        <div v-else class="empty-box">
          <div class="empty-mark">模</div>
          <b>暂无模型费用分布</b>
          <p>模型调用记录产生后，这里会展示各模型的费用占比（无费用时展示调用次数占比）。</p>
        </div>
      </section>
    </div>

    <section class="panel pricing-panel">
      <div class="panel-head">
        <div>
          <div class="eyebrow">MODEL PRICE BOOK</div>
          <h2>模型单价配置</h2>
          <p class="panel-desc">支持分别配置输入价格、输出价格、图片处理费用与向量化费用。文本模型默认优先 <b>DeepSeek V4 Flash</b>；未取得服务商真实计费信息时，所有费用均明确标识为估算。</p>
        </div>
        <el-button plain size="small" @click="router.push('/models')"><el-icon><Setting /></el-icon>编辑模型与单价</el-button>
      </div>
      <div v-if="pricing.length" class="data-table-wrap">
        <table class="data-table pricing-table">
          <thead>
            <tr><th>模型</th><th>提供方 / 模型名称</th><th>模态</th><th>输入（元/百万 token）</th><th>输出（元/百万 token）</th><th>图片（元/次）</th><th>向量（元/百万 token）</th><th>价格来源 / 口径</th></tr>
          </thead>
          <tbody>
            <tr v-for="p in pricing" :key="p.model_key" :class="{ 'is-default-row': p.is_default && p.modality === 'text' }">
              <td>
                <div class="model-key-cell">
                  <b>{{ p.display_name }}</b>
                  <span class="model-key">{{ p.model_key }}</span>
                  <span v-if="p.is_default && p.modality === 'text'" class="default-badge">默认文本模型</span>
                  <span v-else-if="p.is_default" class="default-badge soft">默认 · {{ modalityLabel(p.modality) }}</span>
                </div>
              </td>
              <td><span class="provider-name">{{ p.provider }}</span><small class="model-name">{{ p.model_name }}</small></td>
              <td><span class="modality-chip" :class="`mod-${p.modality}`">{{ modalityLabel(p.modality) }}</span></td>
              <td>{{ priceOrDash(p.input_price_per_million) }}</td>
              <td>{{ priceOrDash(p.output_price_per_million) }}</td>
              <td>{{ p.image_price_per_call !== null && p.image_price_per_call !== undefined ? `¥${Number(p.image_price_per_call).toFixed(3)}` : '—' }}</td>
              <td>{{ priceOrDash(p.embedding_price_per_million) }}</td>
              <td>
                <span class="price-source">{{ p.price_source || '未说明' }}</span>
                <span class="estimate-tag" :class="{ real: p.is_estimated === false }">{{ p.is_estimated === false ? '已配置单价' : '估算' }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="empty-box compact"><b>尚未配置模型单价</b><p>前往「AI模型配置」新增模型，并填写输入、输出、图片与向量化费用。</p></div>
      <div v-if="pricing.length" class="pricing-foot">
        <span v-for="p in pricing.filter((x: any) => x.notes)" :key="p.model_key"><b>{{ p.display_name }}：</b>{{ p.notes }}</span>
        <span class="pricing-foot-hint"><el-icon><Coin /></el-icon>价格为管理员在后台维护的计费参数，用于估算；实际扣费以各模型服务商账单为准。</span>
      </div>
    </section>

    <section class="panel recent-panel">
      <div class="panel-head">
        <div><div class="eyebrow">RECENT DETECTIONS · COST TRACE</div><h2>最近检测任务成本</h2></div>
        <span class="hint">按任务汇总模型调用次数、Token、费用与模型耗时；单次检测成本取自这些样本</span>
      </div>
      <div v-if="recent.length" class="data-table-wrap">
        <table class="data-table">
          <thead><tr><th>检测任务 ID</th><th>模型调用</th><th>Token 合计</th><th>模型耗时合计</th><th>估算费用</th><th>最近调用时间</th></tr></thead>
          <tbody>
            <tr v-for="r in recent" :key="r.analysis_id">
              <td><code class="task-id" :title="r.analysis_id">{{ shortId(r.analysis_id, 18) }}</code></td>
              <td><b>{{ num(r.calls) }}</b> <small>次</small></td>
              <td>{{ num(r.tokens) }}</td>
              <td>{{ latency(r.latency_ms) }}</td>
              <td><b>{{ yuan(r.cost_cny) }}</b></td>
              <td class="time-cell">{{ fmtDateTime(r.completed_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="empty-box compact">
        <b>尚无带调用记录的检测任务</b>
        <p>当用户完成一次真实检测并产生模型调用后，这里会按 analysis_id 汇总单次检测成本。</p>
      </div>
    </section>
  </div>
</template>

<style scoped lang="scss">
.cost-page { animation: rise .35s ease both; }
.mb-14 { margin-bottom: 14px; }
.head-actions { display: flex; gap: 9px; align-items: center; }
.basis-banner { display: flex; align-items: flex-start; gap: 11px; padding: 13px 16px; border-radius: 14px; background: #f1f6f0; border: 1px solid #dbe8dc; margin-bottom: 16px; &.estimated { background: #fdf8ec; border-color: #eddfbf; } .basis-icon { flex-shrink: 0; width: 30px; height: 30px; border-radius: 9px; display: grid; place-items: center; background: rgba(55,122,91,.11); color: #3e7b60; font-size: 16px; margin-top: 1px; } &.estimated .basis-icon { background: #f4e6c9; color: #ad7a2c; } }
.basis-copy { flex: 1; min-width: 0; b { display: block; color: #35513f; font-size: 13px; font-weight: 650; margin-bottom: 3px; } span { color: #7f8576; font-size: 11.5px; line-height: 1.6; } }
.estimated .basis-copy b { color: #775724; }
.basis-tags { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 5px; max-width: 280px; span { padding: 3px 8px; border-radius: 20px; background: #e7f2ea; color: #327356; font-size: 10.5px; white-space: nowrap; &.warn { background: #f9ecd4; color: #9e6c21; } &.muted { background: #f1eee3; color: #8e8878; } } }
.kpi-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 14px; }
.kpi-card { min-width: 0; background: #fff; border: 1px solid #e6e0d2; border-radius: 15px; padding: 14px 15px 13px; box-shadow: 0 7px 18px rgba(22,43,32,.035); border-top: 2px solid #8aa893; &.tone-gold { border-top-color: #d2a04a; } &.tone-blue { border-top-color: #5d89a5; } &.tone-rose { border-top-color: #c37e66; } &.tone-plum { border-top-color: #93719c; } &.tone-ink { border-top-color: #4f7564; } }
.kpi-top { display: flex; align-items: center; justify-content: space-between; color: #898675; font-size: 11.5px; .kpi-ico { width: 25px; height: 25px; border-radius: 7px; display: grid; place-items: center; background: #f3f4ed; color: #7a9080; font-size: 13px; } }
.kpi-value { color: #1d3b2d; font-family: Georgia, 'Noto Serif SC', serif; font-size: 22px; font-weight: 700; line-height: 1.3; margin: 6px 0 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi-hint { color: #9d9786; font-size: 10.5px; line-height: 1.5; min-height: 31px; }
.usage-strip { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 19px; background: linear-gradient(100deg, #173b2c, #245640); border-radius: 14px; color: #dde9df; margin-bottom: 16px; box-shadow: 0 10px 22px rgba(16,42,29,.14); i { width: 1px; height: 27px; background: rgba(223,239,225,.14); flex-shrink: 0; } div { min-width: 0; } span { display: block; color: #9ebba9; font-size: 10.5px; margin-bottom: 4px; } b { display: inline; color: #fff8e7; font-family: Georgia, 'Noto Serif SC', serif; font-size: 18px; font-weight: 700; white-space: nowrap; } small { margin-left: 4px; color: #a8c0b0; font-size: 10.5px; } .slash { color: #7f9d8b; margin: 0 2px; } }
.cost-two-col { display: grid; grid-template-columns: 1.45fr 1fr; gap: 16px; margin-bottom: 16px; align-items: stretch; &.lower { grid-template-columns: 1fr 1fr; } }
.panel { background: #fff; border: 1px solid #e6e0d2; border-radius: 17px; padding: 19px 20px; box-shadow: 0 9px 22px rgba(22,43,32,.04); min-width: 0; }
.panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 13px; h2 { margin: 4px 0 0; color: #183428; font-size: 18px; font-weight: 650; } }
.hint { color: #989282; font-size: 11.5px; line-height: 1.6; text-align: right; }
.panel-desc { margin: 7px 0 0; color: #8d8979; font-size: 12px; line-height: 1.65; max-width: 800px; b { color: #536c5a; font-weight: 600; } }
.text-link { display: inline-flex; align-items: center; gap: 2px; color: #8f6727; font-size: 11.5px; white-space: nowrap; &:hover { color: #6b480e; } }
.budget-panel { display: flex; flex-direction: column; }
.budget-item { background: #faf9f4; border: 1px solid #eeeadd; border-radius: 12px; padding: 13px 14px; margin-bottom: 10px; }
.budget-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 10px; margin-bottom: 10px; }
.budget-name { display: block; color: #3f5949; font-size: 12.5px; font-weight: 650; }
.budget-head small { display: block; color: #a09a89; font-size: 10.5px; margin-top: 3px; }
.budget-num { white-space: nowrap; b { color: #1f3d2f; font-family: Georgia, 'Noto Serif SC', serif; font-size: 17px; } span { color: #9b9584; font-size: 11px; margin-left: 2px; } }
.budget-track { height: 8px; background: #eae8dd; border-radius: 6px; overflow: hidden; }
.budget-fill { height: 100%; border-radius: 6px; transition: width .5s ease; min-width: 0; }
.budget-foot { display: flex; justify-content: space-between; gap: 8px; margin-top: 8px; color: #979181; font-size: 10.5px; b { font-weight: 650; } }
.budget-note { display: flex; align-items: flex-start; gap: 6px; margin-top: auto; padding-top: 10px; border-top: 1px dashed #ebe5d8; color: #9c9481; font-size: 10.5px; line-height: 1.65; .el-icon { flex-shrink: 0; margin-top: 2px; } }
.data-table-wrap { overflow-x: auto; }
.data-table { width: 100%; border-collapse: collapse; th { text-align: left; padding: 9px 10px; background: #f8f7f1; color: #898676; font-size: 11px; font-weight: 600; white-space: nowrap; &:first-child { border-radius: 8px 0 0 8px; } &:last-child { border-radius: 0 8px 8px 0; } } td { padding: 11px 10px; border-bottom: 1px solid #f0ebdf; color: #58685c; font-size: 12px; vertical-align: middle; white-space: nowrap; b { color: #344d3e; font-weight: 600; } small { color: #9d9785; font-size: 10.5px; } } tbody tr:last-child td { border-bottom: 0; } tbody tr:hover td { background: #fbfaf5; } }
.agent-cell { font-size: 11.5px; }
.slash { color: #c4bda9; margin: 0 2px; }
.rose-text { color: #b36b51 !important; }
.rate-chip { display: inline-block; padding: 2px 7px; border-radius: 20px; background: #e8f3ec; color: #257554; font-size: 11px; font-weight: 600; &.low { background: #fbf0e6; color: #ab6a2d; } }
.empty-box { text-align: center; padding: 23px 10px 16px; b { display: block; color: #586b5d; font-size: 13px; margin: 8px 0 4px; } p { margin: 0 auto; max-width: 370px; color: #979282; font-size: 11.5px; line-height: 1.75; } &.compact { padding: 17px 10px; } }
.empty-mark { width: 36px; height: 36px; border: 1px dashed #d9cfba; border-radius: 11px; display: grid; place-items: center; margin: 0 auto; background: #fbf8ef; color: #b29a68; font-family: Georgia, serif; font-size: 16px; }
.model-donut-wrap { display: flex; align-items: center; gap: 4px; }
.donut-chart { position: relative; width: 52%; flex-shrink: 0; min-width: 190px; }
.donut-center { position: absolute; left: 33%; top: 47%; transform: translate(-50%, -50%); text-align: center; pointer-events: none; b { display: block; color: #243f30; font-family: Georgia, 'Noto Serif SC', serif; font-size: 15px; white-space: nowrap; } span { display: block; color: #9c9583; font-size: 10px; margin-top: 2px; } }
.model-mini-list { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 8px; }
.model-mini-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 7px 9px; background: #faf9f4; border: 1px solid #efebdf; border-radius: 8px; div { min-width: 0; } b { display: block; color: #3d5747; font-size: 11.5px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } span { display: block; color: #999482; font-size: 10px; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } .model-mini-num { text-align: right; flex-shrink: 0; } }
.pricing-panel { margin-bottom: 16px; }
.pricing-table { min-width: 980px; td { padding: 12px 10px; } }
.is-default-row td { background: #fffcf4; }
.model-key-cell { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 6px; b { color: #254536; font-size: 12.5px; } }
.model-key { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10.5px; color: #788474; background: #f4f3ec; padding: 1px 5px; border-radius: 4px; }
.default-badge { padding: 1px 6px; border-radius: 4px; background: #e7f2eb; color: #257654; font-size: 10px; font-weight: 600; white-space: nowrap; &.soft { background: #f1eee5; color: #7a7f6e; } }
.provider-name { display: block; color: #5c6c60; font-size: 12px; }
.model-name { display: block; color: #9c9686; font-size: 10.5px; margin-top: 2px; font-family: 'JetBrains Mono', Consolas, monospace; }
.modality-chip { display: inline-block; padding: 2px 7px; border-radius: 5px; background: #edf2ee; color: #4d7560; font-size: 11px; &.mod-vision { background: #eaf1f7; color: #497696; } &.mod-embedding { background: #f1edf5; color: #7a5a86; } }
.price-source { color: #697768; font-size: 11px; margin-right: 4px; }
.estimate-tag { display: inline-block; padding: 1px 6px; border-radius: 4px; background: #faf0dc; color: #9b6c22; font-size: 10px; white-space: nowrap; &.real { background: #e8f3ec; color: #2b7854; } }
.pricing-foot { display: flex; flex-direction: column; gap: 4px; margin-top: 11px; padding-top: 10px; border-top: 1px dashed #ebe5d8; color: #8e8876; font-size: 10.5px; line-height: 1.65; b { color: #627362; font-weight: 600; } }
.pricing-foot-hint { display: inline-flex; align-items: center; gap: 4px; color: #a09580; }
.recent-panel { margin-bottom: 10px; }
.task-id { font-family: 'JetBrains Mono', Consolas, monospace; color: #4a6654; font-size: 11px; background: #f3f4ed; padding: 2px 5px; border-radius: 4px; }
.time-cell { color: #8f8979 !important; font-size: 11px !important; }
@media (max-width: 1320px) {
  .kpi-grid { grid-template-columns: repeat(3, 1fr); }
  .usage-strip { flex-wrap: wrap; justify-content: flex-start; gap: 12px 18px; i { display: none; } }
}
@media (max-width: 1080px) {
  .cost-two-col, .cost-two-col.lower { grid-template-columns: 1fr; }
  .basis-banner { flex-wrap: wrap; }
  .basis-tags { max-width: none; justify-content: flex-start; padding-left: 41px; }
}
@media (max-width: 720px) {
  .kpi-grid { grid-template-columns: repeat(2, 1fr); }
  .model-donut-wrap { flex-direction: column; }
  .donut-chart { width: 100%; }
}
@keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
</style>
