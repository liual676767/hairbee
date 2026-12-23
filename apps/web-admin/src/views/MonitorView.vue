<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  ArrowRight, CircleCheck, Clock, Connection, Cpu, DataAnalysis, Document, Loading,
  MagicStick, Monitor, Refresh, Timer, VideoPause, VideoPlay, View, WarningFilled
} from '@element-plus/icons-vue'
import { fetchMonitor, fetchMonitorTask } from '@/api/ops'
import { fmtDateTime, num, shortId, statusLabel } from '@/utils/format'

const loading = ref(false)
const refreshing = ref(false)
const error = ref('')
const data = ref<any>({})
const autoRefresh = ref(true)
let timer: number | undefined
let alive = true

const traceVisible = ref(false)
const traceLoading = ref(false)
const traceError = ref('')
const trace = ref<any>(null)
const activeTaskId = ref('')

const AGENT_META: Record<string, { short: string; icon: any; tone: string; ordinal: string }> = {
  OrchestratorAgent: { short: '总控调度', icon: Connection, tone: 'green', ordinal: '01' },
  VisionAgent: { short: '视觉特征识别', icon: View, tone: 'blue', ordinal: '02' },
  HairProfileAgent: { short: '发质画像分析', icon: DataAnalysis, tone: 'plum', ordinal: '03' },
  RecommendationAgent: { short: '养护方案推荐', icon: MagicStick, tone: 'gold', ordinal: '04' },
  ContentAgent: { short: '报告内容生成', icon: Document, tone: 'terra', ordinal: '05' },
}
function metaOf(key: string) {
  return AGENT_META[key] || { short: '专业智能体', icon: Cpu, tone: 'green', ordinal: '—' }
}

const summary = computed(() => data.value.summary || {})
const agents = computed<any[]>(() => data.value.agents || [])
const tasks = computed<any[]>(() => data.value.tasks || [])
const activeSteps = computed<any[]>(() => data.value.active_steps || [])
const pollMs = computed(() => Math.max(3000, Number(data.value.poll_interval_ms || 5000)))
const pollText = computed(() => `${(pollMs.value / 1000).toFixed(0)} 秒`)

const headerCards = computed(() => [
  { label: '已启用智能体', value: `${summary.value.agents_enabled ?? 0} / ${summary.value.agents_total ?? 0}`, unit: '位', hint: `运行中 ${summary.value.agents_running ?? 0} 位`, tone: 'green', icon: MagicStick },
  { label: '活跃分析任务', value: num(summary.value.active_tasks), unit: '个', hint: `执行中阶段 ${summary.value.running_agent_steps ?? 0} 个`, tone: 'blue', icon: Monitor },
  { label: '24h 模型调用', value: num(summary.value.calls_24h), unit: '次', hint: '来自 ai_calls 真实记录', tone: 'plum', icon: Cpu },
  { label: '24h Token 消耗', value: num(summary.value.tokens_24h), unit: 'tokens', hint: '实际用量上报累加', tone: 'ink', icon: Timer },
  { label: '24h AI 估算费用', value: `¥${Number(summary.value.cost_cny_24h || 0).toFixed(4)}`, unit: '', hint: '估算费用，非服务商账单', tone: 'gold', icon: DataAnalysis },
])

function statusText(a: any) {
  if (!a.enabled) return '已停用'
  return a.status === 'running' ? '运行中' : '空闲'
}
function statusClass(a: any) {
  if (!a.enabled) return 'is-off'
  return a.status === 'running' ? 'is-live' : 'is-idle'
}
function latencyText(v: any) {
  if (v === null || v === undefined) return '—'
  const n = Number(v)
  return n >= 1000 ? `${(n / 1000).toFixed(2)} s` : `${Math.round(n)} ms`
}
function rateText(v: any) {
  if (v === null || v === undefined) return '—'
  return `${Number(v).toFixed(1)}%`
}
function pretty(v: any) {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'string') {
    try { return JSON.stringify(JSON.parse(v), null, 2) } catch { return v }
  }
  try { return JSON.stringify(v, null, 2) } catch { return String(v) }
}
function summaryBadges(s: any) {
  const out: string[] = []
  if (s.model) out.push(`${s.provider || ''}${s.provider ? ' / ' : ''}${s.model}`)
  if (s.attempt) out.push(`第 ${s.attempt} 次尝试`)
  if (s.error_code) out.push(`错误码 ${s.error_code}`)
  return out
}

async function load(silent = false) {
  if (silent) refreshing.value = true
  else loading.value = true
  error.value = ''
  try {
    data.value = await fetchMonitor()
  } catch (e: any) {
    error.value = e?.message || '智能体监控数据加载失败'
    if (silent) ElMessage.error(error.value)
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

function schedule() {
  if (timer) window.clearTimeout(timer)
  if (!autoRefresh.value || !alive) return
  timer = window.setTimeout(async () => {
    if (!alive) return
    if (!traceVisible.value) await load(true)
    schedule()
  }, pollMs.value)
}
function toggleAuto() {
  autoRefresh.value = !autoRefresh.value
  if (autoRefresh.value) { schedule(); ElMessage.success(`已恢复自动刷新（每 ${pollText.value}）`) }
  else ElMessage.info('已暂停自动刷新')
}
watch(autoRefresh, (v) => { if (v) schedule(); else if (timer) window.clearTimeout(timer) })
watch(pollMs, () => { if (autoRefresh.value) schedule() })

onMounted(async () => { await load(); schedule() })
onBeforeUnmount(() => { alive = false; if (timer) window.clearTimeout(timer) })

async function openTrace(row: any) {
  activeTaskId.value = row.id
  traceVisible.value = true
  traceLoading.value = true
  traceError.value = ''
  trace.value = null
  try {
    trace.value = await fetchMonitorTask(row.id)
  } catch (e: any) {
    traceError.value = e?.message || '执行链路加载失败'
  } finally {
    traceLoading.value = false
  }
}
async function reloadTrace() {
  if (activeTaskId.value) {
    try {
      trace.value = await fetchMonitorTask(activeTaskId.value)
      traceError.value = ''
    } catch (e: any) { traceError.value = e?.message || '执行链路加载失败' }
  }
}
</script>

<template>
  <div class="page monitor-page">
    <header class="page-head">
      <div>
        <div class="eyebrow">LIVE AGENT OBSERVABILITY</div>
        <h1>智能体实时监控中心</h1>
        <p>实时掌握 5 个专业智能体的运行状态、模型调用、耗时、成功率、Token 与估算费用；点击任意分析任务查看脱敏后的完整执行链路。</p>
      </div>
      <div class="head-actions">
        <div class="live-status"><span class="live-dot" :class="{ paused: !autoRefresh }"></span>{{ autoRefresh ? `实时 · 每 ${pollText} 自动刷新` : '自动刷新已暂停' }}</div>
        <el-button plain @click="toggleAuto"><el-icon><component :is="autoRefresh ? VideoPause : VideoPlay" /></el-icon>{{ autoRefresh ? '暂停刷新' : '恢复刷新' }}</el-button>
        <el-button type="primary" class="btn-forest" :loading="loading || refreshing" @click="load(true)"><el-icon><Refresh /></el-icon>立即刷新</el-button>
      </div>
    </header>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="mb-14" />
    <div class="snapshot-bar">
      <span><el-icon><Clock /></el-icon>数据快照：<b>{{ data.generated_at ? fmtDateTime(data.generated_at) : '—' }}</b></span>
      <span class="sep"></span>
      <span>费用口径：<b>{{ summary.is_estimated ? '估算费用（非正式账单）' : '已记录费用' }}</b></span>
      <span class="sep"></span>
      <span>数据来源：ops_agent_configs · agent_runs · ai_calls · analyses</span>
      <span class="snapshot-right" v-if="refreshing"><el-icon class="is-loading"><Loading /></el-icon>同步中…</span>
    </div>

    <section class="m-head-grid">
      <div v-for="c in headerCards" :key="c.label" class="m-head-card" :class="`tone-${c.tone}`">
        <div class="m-head-label"><span>{{ c.label }}</span><el-icon><component :is="c.icon" /></el-icon></div>
        <div class="m-head-val"><b>{{ c.value }}</b><small v-if="c.unit">{{ c.unit }}</small></div>
        <div class="m-head-hint">{{ c.hint }}</div>
      </div>
    </section>

    <section class="agents-section" v-loading="loading">
      <div class="section-title-row">
        <div>
          <div class="eyebrow">FIVE SPECIALISTS</div>
          <h2>五个智能体 · 实时状态</h2>
        </div>
        <span class="hint-text">状态依据运行中步骤与启用配置实时计算，近 24 小时指标来自真实调用日志</span>
      </div>
      <div class="agent-grid">
        <article v-for="(a, i) in agents" :key="a.agent_key" class="agent-card" :class="[`tone-${metaOf(a.agent_key).tone}`, { disabled: !a.enabled }]">
          <div class="agent-top">
            <div class="agent-id">
              <div class="agent-icon"><el-icon><component :is="metaOf(a.agent_key).icon" /></el-icon></div>
              <div>
                <div class="agent-ord">{{ metaOf(a.agent_key).ordinal }} · {{ metaOf(a.agent_key).short }}</div>
                <h3>{{ a.display_name }}</h3>
              </div>
            </div>
            <span class="agent-state" :class="statusClass(a)"><i></i>{{ statusText(a) }}</span>
          </div>
          <p class="agent-desc" :title="a.description">{{ a.description || '专业智能体，负责发质检测链路的专属阶段。' }}</p>
          <div class="agent-model"><el-icon><Cpu /></el-icon><span>模型</span><code>{{ a.model_key || '未绑定' }}</code></div>
          <div class="agent-stats">
            <div><span>24h 调用</span><b>{{ num(a.calls_24h) }}</b></div>
            <div><span>24h 任务</span><b>{{ num(a.runs_24h) }}</b></div>
            <div><span>成功率</span><b>{{ rateText(a.success_rate_24h) }}</b></div>
            <div><span>平均耗时</span><b>{{ latencyText(a.avg_latency_ms_24h) }}</b></div>
          </div>
          <div class="agent-usage">
            <div><span>Token / 24h</span><b>{{ num(a.tokens_24h) }}</b></div>
            <div><span>费用 / 24h</span><b>¥{{ Number(a.cost_cny_24h || 0).toFixed(4) }}</b></div>
          </div>
          <div class="agent-foot">
            <span class="run-count" :class="{ hot: a.running_tasks > 0 }">运行中任务 <b>{{ a.running_tasks ?? 0 }}</b></span>
            <span v-if="a.last_run" class="last-run">最近运行 {{ fmtDateTime(a.last_run.started_at) }}</span>
            <span v-else class="last-run">暂无运行记录</span>
          </div>
        </article>
      </div>
    </section>

    <div class="monitor-two-col">
      <section class="m-panel active-panel">
        <div class="panel-head">
          <div><div class="eyebrow">NOW EXECUTING</div><h2>当前运行中的步骤</h2></div>
          <span class="count-tag" :class="{ hot: activeSteps.length > 0 }">{{ activeSteps.length }} 个</span>
        </div>
        <div v-if="activeSteps.length" class="live-step-list">
          <div v-for="s in activeSteps" :key="s.id" class="live-step">
            <span class="pulse-ring"></span>
            <div class="live-step-main">
              <b>{{ s.agent }} <small>{{ s.step }}</small></b>
              <span>任务 {{ shortId(s.analysis_id, 14) }} · 开始于 {{ fmtDateTime(s.started_at) }}</span>
            </div>
            <span class="pill-live">{{ statusLabel(s.status) }}</span>
          </div>
        </div>
        <div v-else class="quiet-state">
          <div class="quiet-orb"><el-icon><CircleCheck /></el-icon></div>
          <b>当前没有运行中的智能体步骤</b>
          <p>系统处于空闲监听状态。用户发起一次发质检测后，这里会实时显示正在执行的阶段；也可以从右侧历史任务查看完整执行链路。</p>
        </div>
        <div class="monitor-note"><el-icon><WarningFilled /></el-icon>状态为真实数据库快照，不模拟“运行中”动画；没有任务时如实显示空闲。</div>
      </section>

      <section class="m-panel">
        <div class="panel-head">
          <div><div class="eyebrow">AGENT ROSTER</div><h2>智能体分工与模型</h2></div>
          <router-link to="/agents" class="text-link">配置智能体 <el-icon><ArrowRight /></el-icon></router-link>
        </div>
        <div class="roster-list">
          <div v-for="a in agents" :key="a.agent_key" class="roster-row">
            <div class="roster-icon"><el-icon><component :is="metaOf(a.agent_key).icon" /></el-icon></div>
            <div class="roster-main">
              <b>{{ a.display_name }}</b>
              <span>{{ a.role || metaOf(a.agent_key).short }}</span>
            </div>
            <div class="roster-model">
              <span>绑定模型</span>
              <code>{{ a.model_key || '—' }}</code>
            </div>
            <span class="roster-dot" :class="statusClass(a)" :title="statusText(a)"></span>
          </div>
        </div>
      </section>
    </div>

    <section class="m-panel tasks-panel">
      <div class="panel-head">
        <div><div class="eyebrow">TASK TRACE EXPLORER</div><h2>分析任务与执行链路</h2></div>
        <span class="hint-text">最近 30 个检测任务 · 点击「查看链路」查看阶段输入/输出脱敏摘要</span>
      </div>
      <div v-if="tasks.length" class="task-table-wrap">
        <table class="task-table">
          <thead>
            <tr>
              <th>分析任务</th><th>用户</th><th>状态</th><th>智能体阶段</th><th>模型调用</th><th>Token</th><th>估算费用</th><th>创建时间</th><th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in tasks" :key="t.id">
              <td><code class="task-id" :title="t.id">{{ shortId(t.id, 14) }}</code></td>
              <td>{{ t.nickname || '—' }}</td>
              <td><span class="state-pill" :class="`state-${t.state}`"><i></i>{{ statusLabel(t.state) }}</span></td>
              <td><b>{{ t.run_count ?? 0 }}</b> <small>步</small></td>
              <td><b>{{ t.call_count ?? 0 }}</b> <small>次</small></td>
              <td>{{ num(t.tokens) }}</td>
              <td>¥{{ Number(t.cost_cny || 0).toFixed(4) }} <small class="est-mark">估算</small></td>
              <td class="time-cell">{{ fmtDateTime(t.created_at) }}</td>
              <td><el-button link type="primary" @click="openTrace(t)">查看链路 <el-icon><ArrowRight /></el-icon></el-button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else-if="!loading" class="quiet-state table-empty">
        <div class="quiet-orb"><el-icon><Connection /></el-icon></div>
        <b>还没有分析任务可以追踪</b>
        <p>当用户发起一次发质检测，智能体的每个执行阶段与模型调用都会自动记录在此，形成可审计的完整链路。</p>
      </div>
    </section>

    <el-drawer v-model="traceVisible" size="68%" :with-header="false" class="trace-drawer">
      <div class="trace-shell">
        <header class="trace-head">
          <div>
            <div class="eyebrow">FULL EXECUTION TRACE</div>
            <h2>分析任务执行链路</h2>
            <div class="trace-head-meta">
              <code>{{ trace?.task?.id || activeTaskId }}</code>
              <span v-if="trace?.task?.nickname">用户 {{ trace.task.nickname }}</span>
              <span v-if="trace?.task" class="state-pill" :class="`state-${trace.task.state}`"><i></i>{{ statusLabel(trace.task.state) }}</span>
              <span v-if="trace?.generated_at">快照 {{ fmtDateTime(trace.generated_at) }}</span>
            </div>
          </div>
          <div class="trace-head-actions">
            <el-button plain size="small" @click="reloadTrace"><el-icon><Refresh /></el-icon>刷新链路</el-button>
            <el-button plain size="small" @click="traceVisible = false">关闭</el-button>
          </div>
        </header>

        <div v-if="traceLoading" class="drawer-loading"><el-icon class="is-loading"><Loading /></el-icon>正在读取执行链路…</div>
        <el-alert v-else-if="traceError" :title="traceError" type="error" show-icon :closable="false" />
        <template v-else-if="trace">
          <div class="trace-summary-grid">
            <div><span>执行步骤</span><b>{{ trace.summary?.steps ?? 0 }}</b><small>智能体 {{ trace.summary?.agent_runs ?? 0 }} · 模型调用 {{ trace.summary?.ai_calls ?? 0 }}</small></div>
            <div><span>累计 Token</span><b>{{ num(trace.summary?.total_tokens) }}</b><small>来自模型用量上报</small></div>
            <div><span>累计估算费用</span><b>¥{{ Number(trace.summary?.total_cost_cny || 0).toFixed(4) }}</b><small>{{ trace.summary?.is_estimated ? '含估算口径 / 非账单' : '已记录费用' }}</small></div>
            <div><span>步骤累计耗时</span><b>{{ latencyText(trace.summary?.duration_ms) }}</b><small>各步骤 latency_ms 之和</small></div>
          </div>

          <div class="trace-meta-row">
            <div class="trace-meta-block">
              <span class="meta-label">问卷版本绑定</span>
              <div v-if="trace.questionnaire_links?.length" class="meta-chips">
                <span v-for="q in trace.questionnaire_links" :key="q.template_id + q.version_tag" class="meta-chip">版本 {{ q.version_tag }} <small>{{ fmtDateTime(q.created_at) }}</small></span>
              </div>
              <span v-else class="meta-empty">此任务无问卷版本记录</span>
            </div>
            <div class="trace-meta-block">
              <span class="meta-label">报告产物</span>
              <div v-if="trace.reports?.length" class="meta-chips">
                <span v-for="r in trace.reports" :key="r.id" class="meta-chip">v{{ r.version }} · {{ statusLabel(r.status) }} <small>{{ fmtDateTime(r.created_at) }}</small></span>
              </div>
              <span v-else class="meta-empty">尚未生成报告</span>
            </div>
          </div>

          <div class="redaction-note"><el-icon><WarningFilled /></el-icon>{{ trace.redaction_note || '阶段输入/输出摘要已脱敏，不展示敏感原文。' }}</div>

          <div v-if="trace.task?.error_code || trace.task?.error_message" class="task-error-box">
            <b>任务级错误 {{ trace.task.error_code || '' }}</b>
            <p>{{ trace.task.error_message || '—' }}</p>
          </div>

          <template v-if="trace.steps?.length">
            <div class="timeline">
              <div v-for="(s, i) in trace.steps" :key="`${s.kind}-${s.id}-${i}`" class="timeline-item">
                <div class="timeline-rail">
                  <span class="timeline-dot" :class="[s.kind, `st-${s.status}`]">{{ String(i + 1).padStart(2, '0') }}</span>
                  <i v-if="i < trace.steps.length - 1"></i>
                </div>
                <div class="trace-card" :class="s.kind">
                  <div class="trace-card-head">
                    <div class="trace-card-title">
                      <span class="kind-tag" :class="s.kind">{{ s.kind === 'agent_run' ? '智能体阶段' : '模型调用' }}</span>
                      <b>{{ s.step || '—' }}</b>
                      <span class="trace-agent">{{ s.agent || '—' }}</span>
                    </div>
                    <span class="step-status" :class="`st-${s.status}`">{{ statusLabel(s.status) }}</span>
                  </div>
                  <div class="trace-card-meta">
                    <span><el-icon><Timer /></el-icon>{{ latencyText(s.duration_ms) }}</span>
                    <span v-if="s.started_at"><el-icon><Clock /></el-icon>{{ fmtDateTime(s.started_at) }}</span>
                    <span v-else-if="s.timestamp"><el-icon><Clock /></el-icon>{{ fmtDateTime(s.timestamp) }}</span>
                    <span v-if="s.kind === 'ai_call' && s.tokens"><el-icon><Cpu /></el-icon>{{ num(s.tokens.total) }} tokens（输入 {{ num(s.tokens.prompt) }} / 输出 {{ num(s.tokens.completion) }}）</span>
                    <span v-if="s.kind === 'agent_run' && s.prompt_version">Prompt {{ s.prompt_version }}</span>
                    <span v-if="s.kind === 'agent_run' && s.attempt">第 {{ s.attempt }} 次尝试</span>
                    <span v-if="s.kind === 'ai_call' && s.cost_cny !== undefined">费用 ¥{{ Number(s.cost_cny || 0).toFixed(4) }} <small>{{ s.pricing_configured ? '' : '（估算）' }}</small></span>
                    <span v-for="b in summaryBadges(s).filter((x: string) => !x.startsWith('第 '))" :key="b">{{ b }}</span>
                  </div>
                  <div v-if="s.error_code || s.error_message" class="step-error"><b>{{ s.error_code || '执行错误' }}</b> {{ s.error_message || '' }}</div>
                  <details class="trace-detail" :open="s.kind === 'agent_run' && i < 2">
                    <summary>查看脱敏后的阶段输入与输出摘要</summary>
                    <div class="trace-io">
                      <div class="io-block">
                        <span class="io-label">输入摘要 INPUT</span>
                        <pre>{{ pretty(s.input_summary) }}</pre>
                      </div>
                      <div class="io-block output">
                        <span class="io-label">输出摘要 OUTPUT</span>
                        <pre>{{ pretty(s.output_summary) }}</pre>
                      </div>
                    </div>
                  </details>
                </div>
              </div>
            </div>
          </template>
          <div v-else class="quiet-state">
            <div class="quiet-orb"><el-icon><Connection /></el-icon></div>
            <b>该任务暂无执行步骤记录</b>
            <p>可能尚未开始执行，或当前环境未启用真实模型调用。此页面不会虚构步骤与 Token，待真实执行记录产生后即可查看完整链路。</p>
          </div>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped lang="scss">
.monitor-page { animation: rise .35s ease both; }
.mb-14 { margin-bottom: 14px; }
.head-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 9px; }
.live-status { display: inline-flex; align-items: center; gap: 7px; height: 30px; padding: 0 11px; border: 1px solid #e9dfca; border-radius: 30px; background: #fbf7ee; color: #8d6a2e; font-size: 11.5px; white-space: nowrap; }
.live-dot { width: 6px; height: 6px; border-radius: 50%; background: #2c8a63; box-shadow: 0 0 0 4px rgba(44,138,99,.13); animation: pulse 2s infinite; &.paused { background: #b9a67e; box-shadow: none; animation: none; } }
@keyframes pulse { 50% { box-shadow: 0 0 0 7px rgba(44,138,99,.04); } }
.snapshot-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 9px 12px; padding: 9px 15px; border: 1px solid #e9e4d6; border-radius: 11px; background: rgba(255,255,255,.68); color: #8b8675; font-size: 11px; margin-bottom: 14px; b { color: #5a665a; font-weight: 600; } .sep { width: 3px; height: 3px; border-radius: 50%; background: #c8c0ae; } }
.snapshot-right { margin-left: auto; display: inline-flex; gap: 4px; align-items: center; color: #7d8d7e; }
.m-head-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-bottom: 20px; }
.m-head-card { background: #fff; border: 1px solid #e6e0d2; border-radius: 14px; padding: 14px 15px; box-shadow: 0 7px 18px rgba(24,44,33,.035); border-top: 2px solid #b9cbbd; &.tone-green { border-top-color: #3c7b5d; } &.tone-blue { border-top-color: #57819d; } &.tone-gold { border-top-color: #d3a14a; } &.tone-plum { border-top-color: #8e6d98; } &.tone-ink { border-top-color: #425a4f; } }
.m-head-label { display: flex; align-items: center; justify-content: space-between; color: #8c8877; font-size: 11.5px; .el-icon { color: #b7b19e; font-size: 15px; } }
.m-head-val { margin: 7px 0 5px; b { font-family: Georgia, 'Noto Serif SC', serif; color: #1c3a2c; font-size: 24px; font-weight: 700; line-height: 1.15; font-variant-numeric: tabular-nums; } small { margin-left: 4px; color: #97917f; font-size: 11px; } }
.m-head-hint { color: #a09b89; font-size: 10.5px; }
.section-title-row { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; margin-bottom: 11px; h2 { margin: 4px 0 0; color: #163327; font-size: 19px; letter-spacing: .01em; } }
.hint-text { color: #9a9584; font-size: 11.5px; line-height: 1.6; }
.agents-section { margin-bottom: 18px; }
.agent-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; }
.agent-card { position: relative; overflow: hidden; display: flex; flex-direction: column; min-width: 0; background: #fff; border: 1px solid #e5dfd1; border-radius: 16px; padding: 15px 14px 12px; box-shadow: 0 9px 22px rgba(22,43,32,.045); transition: transform .2s ease, box-shadow .2s ease; &::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px; background: #94b5a0; } &.tone-blue::before { background: linear-gradient(90deg, #426f8e, #84a9c1); } &.tone-plum::before { background: linear-gradient(90deg, #785383, #b194ba); } &.tone-gold::before { background: linear-gradient(90deg, #ba7f22, #e5bc72); } &.tone-terra::before { background: linear-gradient(90deg, #b56b4c, #dba58e); } &.tone-green::before { background: linear-gradient(90deg, #2c6c51, #7eaa92); } &:hover { transform: translateY(-2px); box-shadow: 0 13px 25px rgba(22,43,32,.09); } &.disabled { opacity: .68; } }
.agent-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 6px; }
.agent-id { display: flex; gap: 8px; align-items: flex-start; min-width: 0; }
.agent-icon { width: 32px; height: 32px; flex-shrink: 0; border-radius: 10px; display: grid; place-items: center; font-size: 16px; background: #edf4ef; color: #3b7960; }
.tone-blue .agent-icon { background: #eaf1f6; color: #487999; } .tone-plum .agent-icon { background: #f2ecf4; color: #835a8e; } .tone-gold .agent-icon { background: #fbf1dd; color: #ae7720; } .tone-terra .agent-icon { background: #faeee8; color: #ad6345; }
.agent-ord { color: #a29b89; font-size: 10px; font-weight: 600; letter-spacing: .04em; margin: 1px 0 3px; white-space: nowrap; }
.agent-id h3 { margin: 0; font-size: 13.5px; color: #1d3c2d; font-weight: 700; line-height: 1.35; }
.agent-state { display: inline-flex; align-items: center; gap: 4px; padding: 3px 7px; border-radius: 20px; background: #f0f2ef; color: #7c8c80; font-size: 10.5px; font-weight: 600; white-space: nowrap; flex-shrink: 0; i { width: 5px; height: 5px; border-radius: 50%; background: currentColor; } &.is-live { background: #e6f4eb; color: #247b57; i { animation: beat 1.2s infinite; } } &.is-idle { background: #f2f2ed; color: #828476; } &.is-off { background: #f8ece7; color: #a9715d; } }
@keyframes beat { 50% { opacity: .25; } }
.agent-desc { margin: 10px 0 9px; min-height: 33px; color: #898676; font-size: 11px; line-height: 1.55; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.agent-model { display: flex; align-items: center; gap: 5px; padding: 5px 7px; background: #faf9f4; border: 1px solid #efecdf; border-radius: 7px; color: #9b9584; font-size: 10.5px; .el-icon { font-size: 12px; color: #a5a391; } code { color: #56685c; margin-left: auto; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } }
.agent-stats { display: grid; grid-template-columns: 1fr 1fr; gap: 9px 10px; padding: 11px 0 10px; div { min-width: 0; } span { display: block; color: #9b9585; font-size: 10.5px; margin-bottom: 3px; } b { display: block; color: #314b3d; font-family: Georgia, 'Noto Serif SC', serif; font-size: 16px; font-weight: 700; white-space: nowrap; } }
.agent-usage { display: flex; justify-content: space-between; gap: 8px; border-top: 1px dashed #eae5d7; padding-top: 9px; margin-bottom: 10px; div { min-width: 0; } span { display: block; color: #a19b8b; font-size: 10px; margin-bottom: 2px; } b { color: #5f6e61; font-size: 11.5px; font-weight: 600; white-space: nowrap; } }
.agent-foot { margin-top: auto; display: flex; justify-content: space-between; align-items: center; gap: 5px; font-size: 10.5px; color: #999584; .run-count { padding: 3px 6px; background: #f5f3ec; border-radius: 5px; white-space: nowrap; b { color: #667466; margin-left: 2px; } &.hot { background: #e7f4ec; color: #257b57; b { color: #1d6d4c; } } } .last-run { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } }
.monitor-two-col { display: grid; grid-template-columns: 1.1fr 1fr; gap: 18px; margin-bottom: 18px; align-items: stretch; }
.m-panel { background: #fff; border: 1px solid #e5dfd1; border-radius: 17px; padding: 20px 21px; box-shadow: 0 9px 22px rgba(22,43,32,.04); min-width: 0; }
.panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 14px; h2 { margin: 4px 0 0; color: #183428; font-size: 18px; font-weight: 650; } }
.count-tag { display: inline-flex; align-items: center; padding: 3px 10px; border-radius: 20px; background: #eff1ed; color: #7d877b; font-size: 11.5px; white-space: nowrap; &.hot { background: #e7f4ec; color: #217752; } }
.live-step-list { display: grid; gap: 8px; }
.live-step { display: flex; align-items: center; gap: 10px; padding: 10px 11px; border-radius: 11px; background: #f7faf6; border: 1px solid #e2eee5; }
.pulse-ring { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; background: #348e68; box-shadow: 0 0 0 4px rgba(52,142,104,.14); animation: ring 1.5s infinite; }
@keyframes ring { 50% { box-shadow: 0 0 0 7px rgba(52,142,104,.03); } }
.live-step-main { flex: 1; min-width: 0; b { display: block; color: #2c4b3b; font-size: 12px; small { color: #7b8d80; font-weight: 400; margin-left: 4px; } } span { display: block; color: #979b8d; font-size: 10.5px; margin-top: 3px; } }
.pill-live { padding: 3px 8px; border-radius: 20px; background: #e4f3ea; color: #237453; font-size: 10.5px; white-space: nowrap; }
.quiet-state { text-align: center; padding: 22px 16px 18px; b { display: block; color: #516356; font-size: 13px; margin: 9px 0 5px; } p { margin: 0 auto; max-width: 460px; color: #989282; font-size: 11.5px; line-height: 1.75; } &.table-empty { padding: 30px 16px 34px; } }
.quiet-orb { width: 44px; height: 44px; border-radius: 14px; background: #f5f6ef; border: 1px solid #e8ebde; display: grid; place-items: center; margin: 0 auto; color: #78a48a; font-size: 21px; }
.monitor-note { display: flex; align-items: flex-start; gap: 6px; margin-top: 14px; padding-top: 11px; border-top: 1px dashed #ebe5d7; color: #9c9481; font-size: 11px; line-height: 1.6; .el-icon { margin-top: 2px; flex-shrink: 0; } }
.text-link { display: inline-flex; align-items: center; gap: 3px; color: #8e6525; font-size: 11.5px; white-space: nowrap; &:hover { color: #694510; } }
.roster-list { display: flex; flex-direction: column; }
.roster-row { display: flex; align-items: center; gap: 9px; padding: 8px 0; border-bottom: 1px dashed #ede8da; &:last-child { border-bottom: 0; } }
.roster-icon { width: 27px; height: 27px; border-radius: 8px; display: grid; place-items: center; background: #f1f4ee; color: #4a7c62; font-size: 13px; flex-shrink: 0; }
.roster-main { flex: 1; min-width: 0; b { display: block; color: #3a5244; font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } span { display: block; color: #9d9887; font-size: 10.5px; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } }
.roster-model { min-width: 0; text-align: right; span { display: block; color: #a8a18f; font-size: 9.5px; margin-bottom: 2px; } code { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10px; color: #5a6c5f; } }
.roster-dot { width: 7px; height: 7px; border-radius: 50%; background: #c5c9bc; flex-shrink: 0; margin-left: 2px; &.is-live { background: #2e8a63; box-shadow: 0 0 0 3px rgba(46,138,99,.13); } &.is-idle { background: #9aa794; } &.is-off { background: #c08d7a; } }
.tasks-panel { margin-bottom: 10px; }
.task-table-wrap { overflow-x: auto; }
.task-table { width: 100%; border-collapse: collapse; min-width: 880px; th { text-align: left; padding: 9px 10px; background: #f8f7f1; color: #888575; font-size: 11px; font-weight: 600; white-space: nowrap; &:first-child { border-radius: 8px 0 0 8px; } &:last-child { border-radius: 0 8px 8px 0; } } td { padding: 11px 10px; border-bottom: 1px solid #f0ebdf; color: #58685c; font-size: 12px; white-space: nowrap; b { color: #344d3e; font-weight: 600; } small { color: #9e9988; font-size: 10.5px; } } tbody tr:last-child td { border-bottom: 0; } tbody tr:hover td { background: #fbfaf5; } }
.task-id { font-family: 'JetBrains Mono', Consolas, monospace; color: #4a6654; font-size: 11px; background: #f3f4ed; padding: 2px 5px; border-radius: 4px; }
.state-pill { display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px; border-radius: 20px; border: 1px solid transparent; font-size: 11px; font-weight: 500; white-space: nowrap; i { width: 5px; height: 5px; border-radius: 50%; background: currentColor; } &.state-done, &.state-success, &.state-approved { background: #e9f4ed; color: #217350; border-color: #d4eadb; } &.state-failed, &.state-rejected { background: #fbf0e9; color: #a3573a; border-color: #f0ded2; } &.state-queued, &.state-running, &.state-processing { background: #eaf2f7; color: #3f7091; border-color: #dbe8f0; } &.state-unknown { background: #f1f1ed; color: #828677; } }
.est-mark { margin-left: 4px; padding: 1px 4px; border-radius: 3px; background: #faf2e2; color: #a2793f !important; font-size: 9.5px !important; }
.time-cell { color: #8e8979 !important; font-size: 11px !important; }
.drawer-loading { padding: 70px 0; text-align: center; color: #8c8b7c; font-size: 13px; .el-icon { margin-right: 5px; vertical-align: -2px; } }
:global(.trace-drawer .el-drawer__body) { padding: 0; background: #fbfaf6; }
.trace-shell { padding: 26px 28px 40px; }
.trace-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding-bottom: 15px; border-bottom: 1px solid #e9e4d6; margin-bottom: 15px; h2 { margin: 4px 0 7px; color: #163327; font-size: 21px; } }
.trace-head-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; color: #979181; font-size: 11.5px; code { font-family: 'JetBrains Mono', Consolas, monospace; font-size: 11px; color: #5a6f60; background: #f1f2eb; padding: 2px 5px; border-radius: 4px; } }
.trace-head-actions { display: flex; gap: 6px; flex-shrink: 0; }
.trace-summary-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 13px; div { background: #fff; border: 1px solid #e8e2d5; border-radius: 11px; padding: 11px 12px; min-width: 0; } span { display: block; color: #918b7a; font-size: 11px; margin-bottom: 5px; } b { display: block; font-family: Georgia, 'Noto Serif SC', serif; color: #1f3f2f; font-size: 21px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } small { display: block; color: #a19b8a; font-size: 10px; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } }
.trace-meta-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 11px; }
.trace-meta-block { background: #fff; border: 1px solid #e8e2d5; border-radius: 10px; padding: 10px 12px; min-width: 0; }
.meta-label { display: block; color: #9e9785; font-size: 10.5px; margin-bottom: 6px; letter-spacing: .04em; }
.meta-chips { display: flex; flex-wrap: wrap; gap: 5px; }
.meta-chip { display: inline-flex; align-items: center; gap: 5px; padding: 2px 7px; border-radius: 5px; background: #f5f3ec; color: #586658; font-size: 11px; small { color: #9d9787; font-size: 9.5px; } }
.meta-empty { color: #a09b8b; font-size: 11px; }
.redaction-note { display: flex; align-items: flex-start; gap: 6px; background: #faf5e9; border: 1px solid #eee4cf; border-radius: 9px; padding: 9px 11px; margin-bottom: 15px; color: #8c7958; font-size: 11.5px; line-height: 1.65; .el-icon { flex-shrink: 0; margin-top: 2px; color: #b68a45; } }
.task-error-box { background: #fbede5; border: 1px solid #f0dcd0; border-radius: 9px; padding: 10px 12px; margin-bottom: 14px; b { display: block; color: #9d5337; font-size: 11.5px; } p { margin: 4px 0 0; color: #a06c55; font-size: 11.5px; line-height: 1.6; word-break: break-word; } }
.timeline { margin-top: 4px; }
.timeline-item { display: flex; gap: 11px; }
.timeline-rail { width: 29px; flex-shrink: 0; display: flex; flex-direction: column; align-items: center; i { width: 1px; flex: 1; background: #d9d2c1; margin: 3px 0; min-height: 15px; } }
.timeline-dot { width: 27px; height: 27px; border-radius: 50%; display: grid; place-items: center; font-family: Georgia, serif; font-size: 10px; font-weight: 700; color: #fff; background: #7f9587; flex-shrink: 0; box-shadow: 0 0 0 3px #f0eee4; &.ai_call { background: #b78a44; } &.st-failed { background: #b86549; } &.st-running, &.st-queued { background: #4d85a9; } }
.trace-card { flex: 1; min-width: 0; background: #fff; border: 1px solid #e5dfd2; border-left: 3px solid #789985; border-radius: 11px; padding: 12px 14px; margin-bottom: 11px; &.ai_call { border-left-color: #d3a250; } }
.trace-card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 9px; margin-bottom: 7px; }
.trace-card-title { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-width: 0; b { color: #294738; font-size: 13px; font-weight: 650; } }
.kind-tag { padding: 2px 6px; border-radius: 4px; background: #e9f2ed; color: #39735a; font-size: 10px; font-weight: 600; white-space: nowrap; &.ai_call { background: #faf0da; color: #9d6e20; } }
.trace-agent { color: #7f8d81; font-size: 11px; font-family: 'JetBrains Mono', Consolas, monospace; }
.step-status { flex-shrink: 0; padding: 2px 8px; border-radius: 20px; font-size: 10.5px; background: #eef2ed; color: #5f7968; &.st-failed { background: #fbebe2; color: #aa583b; } &.st-success, &.st-done, &.st-completed { background: #e6f4eb; color: #267957; } &.st-running { background: #e9f2f8; color: #3d7195; } }
.trace-card-meta { display: flex; flex-wrap: wrap; gap: 6px 12px; color: #928c7c; font-size: 11px; span { display: inline-flex; align-items: center; gap: 4px; } .el-icon { color: #b0aa98; font-size: 12px; } small { color: #a89470; font-size: 10px; } }
.step-error { margin-top: 8px; padding: 7px 9px; background: #fbf0e9; border-radius: 7px; color: #9f6a55; font-size: 11px; line-height: 1.6; b { color: #9c4f35; margin-right: 4px; } }
.trace-detail { margin-top: 9px; border-top: 1px dashed #ece6d7; padding-top: 8px; summary { cursor: pointer; color: #7b816f; font-size: 11px; font-weight: 500; list-style-position: inside; &:hover { color: #47715d; } } }
.trace-io { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 8px; }
.io-block { min-width: 0; .io-label { display: block; color: #8a9284; font-size: 9.5px; font-weight: 700; letter-spacing: .06em; margin-bottom: 4px; } pre { margin: 0; padding: 9px 10px; max-height: 240px; overflow: auto; background: #f8f8f3; border: 1px solid #eae8dc; border-radius: 7px; color: #4e6155; font-family: 'JetBrains Mono', Consolas, monospace; font-size: 10.5px; line-height: 1.65; white-space: pre-wrap; word-break: break-word; } &.output pre { background: #fbf8ef; border-color: #eee5d1; } }
@media (max-width: 1400px) {
  .m-head-grid { grid-template-columns: repeat(3, 1fr); }
  .agent-grid { grid-template-columns: repeat(3, 1fr); }
}
@media (max-width: 1100px) {
  .monitor-two-col { grid-template-columns: 1fr; }
  .m-head-grid { grid-template-columns: repeat(2, 1fr); }
  .agent-grid { grid-template-columns: repeat(2, 1fr); }
  .trace-summary-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 760px) {
  .agent-grid { grid-template-columns: 1fr; }
  .trace-io { grid-template-columns: 1fr; }
  .trace-meta-row { grid-template-columns: 1fr; }
  .trace-head { flex-direction: column; }
}
@keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
</style>
