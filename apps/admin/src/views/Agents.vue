<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { DataAnalysis, Refresh, Timer, Warning } from '@element-plus/icons-vue'
import { fetchAICallsApi, fetchAIStatsApi, fetchAIStatusApi } from '@/api/agents'
import type { AICall, AICalls, AIStats, AIStatus } from '@/api/agents'

const loading = ref(false)
const failed = ref(false)
const lastLoadedAt = ref<Date | null>(null)
const status = ref<AIStatus | null>(null)
const stats = ref<AIStats | null>(null)
const calls = ref<AICalls | null>(null)

const totals = computed(() => stats.value?.totals)

const statBlocks = computed(() => {
  const t = totals.value
  if (!t) return []
  return [
    { label: '模型调用', value: t.calls.toLocaleString('zh-CN'), unit: '次', note: `成功 ${t.success_calls} · 失败 ${t.error_calls}` },
    { label: '成功率', value: t.calls ? (t.success_rate * 100).toFixed(1) : '—', unit: t.calls ? '%' : '', note: '成功调用 / 全部调用' },
    { label: '平均响应', value: t.avg_latency_ms ? Math.round(t.avg_latency_ms).toLocaleString('zh-CN') : '—', unit: t.avg_latency_ms ? 'ms' : '', note: '实际发生调用的平均值' },
    { label: '已记录费用', value: `¥${Number(t.cost_cny || 0).toFixed(2)}`, unit: '', note: `${t.priced_calls} 次调用具备计价口径` }
  ]
})

const modeText: Record<string, string> = {
  ready: '就绪',
  configured: '已配置',
  unconfigured: '未配置',
  unconfigured_lexical_fallback: '未配置 · 词法降级',
  degraded: '降级'
}

const serviceLabel: Record<string, string> = { text: '文本模型', vision: '视觉理解模型', embedding: 'Embedding 模型' }

const statusText: Record<string, string> = {
  success: '成功',
  succeeded: '成功',
  ok: '成功',
  error: '失败',
  failed: '失败',
  unconfigured: '未配置',
  invalid_output: '输出无效',
  fallback: '已降级'
}

function callTone(value: string): string {
  if (['success', 'succeeded', 'ok'].includes(value)) return 'ok'
  if (['unconfigured', 'fallback'].includes(value)) return 'warn'
  return 'error'
}

function formatTime(value?: string | number | Date | null): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  }).format(date)
}

function displayCall(call: AICall) {
  return {
    ...call,
    statusLabel: statusText[call.status] || call.status,
    statusClass: callTone(call.status),
    createdLabel: formatTime(call.created_at),
    latencyLabel: call.latency_ms === null || call.latency_ms === undefined ? '—' : `${call.latency_ms} ms`,
    tokenLabel: call.total_tokens === null || call.total_tokens === undefined ? '—' : call.total_tokens.toLocaleString('zh-CN'),
    costLabel: call.cost_cny === null || call.cost_cny === undefined ? '—' : `¥${Number(call.cost_cny).toFixed(4)}`,
    modalityLabel: call.modality === 'vision' ? '视觉' : call.modality === 'embedding' ? '向量' : call.modality === 'text' ? '文本' : call.modality
  }
}

const displayCalls = computed(() => (calls.value?.items || []).map(displayCall))

async function load() {
  loading.value = true
  failed.value = false
  try {
    const [nextStatus, nextStats, nextCalls] = await Promise.all([
      fetchAIStatusApi(),
      fetchAIStatsApi(),
      fetchAICallsApi(100)
    ])
    status.value = nextStatus
    stats.value = nextStats
    calls.value = nextCalls
    lastLoadedAt.value = new Date()
  } catch (e) {
    failed.value = true
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="agents-page" v-loading="loading">
    <header class="monitor-head">
      <div>
        <p class="eyebrow">AGENT OBSERVATORY · LIVE TELEMETRY</p>
        <h2 class="display-title">智能体监控中心</h2>
        <p class="page-subtitle">查看模型通道就绪状态、每一条真实调用与降级记录。未发生的调用不会显示为零以外的数值。</p>
      </div>
      <div class="head-actions">
        <span v-if="lastLoadedAt" class="refreshed">最近读取 {{ formatTime(lastLoadedAt) }}</span>
        <el-button :icon="Refresh" :loading="loading" @click="load">刷新遥测</el-button>
      </div>
    </header>

    <div v-if="failed" class="load-error">
      <el-icon><Warning /></el-icon>
      <div>
        <strong>暂时无法读取遥测</strong>
        <span>请确认分析网关与接口服务已启动，再刷新重试。</span>
      </div>
    </div>

    <template v-else-if="status && totals">
      <section class="readiness" :class="{ 'is-ready': status.ready, 'is-degraded': !status.ready }">
        <div class="readiness__signal">
          <span class="signal-dot"><i></i></span>
          <div>
            <p class="readiness__eyebrow">ANALYSIS ENGINE</p>
            <h3>{{ status.ready ? '分析引擎已就绪' : '分析引擎尚未就绪' }}</h3>
          </div>
        </div>
        <div class="readiness__body">
          <p v-if="!status.ready">
            当前缺少
            <strong>{{ status.missing_services.map((item) => serviceLabel[item] || item).join('、') || '必要配置' }}</strong>。
            系统会如实返回未配置或降级状态，不会伪造分析结果。
          </p>
          <p v-else>文本、视觉与 Embedding 通道均已配置，可按真实调用记录持续观察运行质量。</p>
          <div class="readiness__facts">
            <span>数据库 <b>{{ status.infrastructure.database === 'ok' ? '正常' : status.infrastructure.database }}</b></span>
            <span>缓存 <b>{{ status.infrastructure.cache === 'ok' ? '正常' : status.infrastructure.cache }}</b></span>
            <span>缺失通道 <b>{{ status.missing_services.length }}</b></span>
          </div>
        </div>
      </section>

      <div class="monitor-grid">
        <main class="monitor-main">
          <section class="stat-ledger" aria-label="调用概览">
            <article v-for="(item, index) in statBlocks" :key="item.label" class="stat-block" :class="{ 'is-feature': index === 0 }">
              <p>{{ item.label }}</p>
              <div class="stat-value"><strong>{{ item.value }}</strong><small>{{ item.unit }}</small></div>
              <span>{{ item.note }}</span>
            </article>
          </section>

          <section class="page-card calls-card">
            <div class="block-head">
              <div>
                <p class="eyebrow">CALL LEDGER</p>
                <h3>模型调用明细</h3>
              </div>
              <span class="count-pill">{{ calls?.count ?? 0 }} 条记录</span>
            </div>

            <div v-if="displayCalls.length" class="calls-table" role="table" aria-label="模型调用明细">
              <div class="calls-row calls-row--head" role="row">
                <span>时间 / 智能体</span><span>通道与模型</span><span>状态</span><span>耗时</span><span>Tokens</span><span>费用</span>
              </div>
              <div v-for="row in displayCalls" :key="row.id" class="calls-row" role="row">
                <span class="cell-main"><b>{{ row.agent }}</b><small>{{ row.createdLabel }}</small></span>
                <span class="cell-main"><b>{{ row.modalityLabel }} · {{ row.provider }}</b><small>{{ row.model }}</small></span>
                <span><i class="status-chip" :class="row.statusClass">{{ row.statusLabel }}</i><small v-if="row.error_code" class="cell-error">{{ row.error_code }}</small></span>
                <span>{{ row.latencyLabel }}</span>
                <span>{{ row.tokenLabel }}</span>
                <span>{{ row.costLabel }}</span>
              </div>
            </div>
            <div v-else class="call-empty">
<span class="empty-mark"><el-icon><DataAnalysis /></el-icon></span>
              <strong>尚无模型调用记录</strong>
              <p>这里不会填入演示数值。完成并配置模型通道后发起一次分析，真实调用、Token 与耗时将自动出现。</p>
            </div>
          </section>
        </main>

        <aside class="monitor-side">
          <section class="page-card channels-card">
            <div class="block-head">
              <div>
                <p class="eyebrow">MODEL CHANNELS</p>
                <h3>模型通道</h3>
              </div>
              <el-icon class="head-glyph"><Timer /></el-icon>
            </div>
            <div class="channel-list">
              <article v-for="provider in status.providers" :key="provider.modality" class="channel-row">
                <div class="channel-head">
                  <span class="channel-icon">{{ provider.modality === 'text' ? 'T' : provider.modality === 'vision' ? 'V' : 'E' }}</span>
                  <div>
                    <h4>{{ provider.label }}</h4>
                    <p>{{ provider.modality }} · {{ provider.model }}</p>
                  </div>
                  <i class="status-chip" :class="provider.configured ? 'ok' : 'warn'">{{ provider.configured ? '已配置' : '未配置' }}</i>
                </div>
                <div class="channel-foot">
                  <span>运行模式</span>
                  <b>{{ modeText[status.modes[provider.modality]] || status.modes[provider.modality] || '未知' }}</b>
                </div>
              </article>
            </div>
          </section>

          <section class="provider-note">
            <p class="eyebrow">OPERATING PRINCIPLE</p>
            <blockquote>“真实、可追溯，<br />比看起来跑得很顺更重要。”</blockquote>
            <p>监控中心只读展示服务端遥测。文本、视觉与向量通道独立配置、独立降级，不互相替代。</p>
          </section>
        </aside>
      </div>

      <footer class="monitor-foot">
        <span>数据源：/api/v1/ai/status · /api/v1/ai/stats · /api/v1/ai/calls</span>
        <span>只读遥测 · 自动脱敏 · 不展示模拟数据</span>
      </footer>
    </template>
  </div>
</template>

<style scoped lang="scss">
.agents-page { display: flex; flex-direction: column; gap: 18px; min-height: 100%; }
.monitor-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; flex-wrap: wrap; padding: 4px 2px 6px; }
.eyebrow { margin: 0 0 8px; font-size: 10px; font-weight: 700; letter-spacing: .18em; color: var(--hb-primary-dark); }
.display-title { margin: 0; font-family: Georgia, 'Songti SC', 'SimSun', serif; font-size: 32px; font-weight: 600; letter-spacing: .02em; color: var(--hb-text); line-height: 1.2; }
.page-subtitle { margin: 8px 0 0; max-width: 620px; font-size: 12px; line-height: 1.7; color: var(--hb-text-3); }
.head-actions { display: flex; align-items: center; gap: 12px; }
.refreshed { font-size: 11px; color: var(--hb-text-3); white-space: nowrap; }
.load-error { display: flex; align-items: center; gap: 12px; padding: 20px 22px; border-radius: 16px; background: #FFF0EF; color: #9A333D; border: 1px solid #F7D5D4; }
.load-error strong, .load-error span { display: block; }
.load-error span { font-size: 12px; margin-top: 3px; opacity: .8; }
.readiness { display: flex; gap: 20px; align-items: stretch; padding: 20px 22px; border-radius: 20px; background: #2F2725; color: #FFF9F5; box-shadow: 0 16px 34px -24px rgba(41,36,33,.42); }
.readiness.is-ready { background: #2E4037; }
.readiness.is-degraded { background: #332B2B; }
.readiness__signal { min-width: 210px; display: flex; align-items: center; gap: 13px; padding-right: 20px; border-right: 1px solid rgba(255,255,255,.14); }
.signal-dot { display: grid; place-items: center; width: 38px; height: 38px; border-radius: 50%; border: 1px solid rgba(243,184,75,.35); background: rgba(243,184,75,.1); flex: 0 0 auto; }
.signal-dot i { width: 9px; height: 9px; border-radius: 50%; background: #F3B84B; box-shadow: 0 0 0 4px rgba(243,184,75,.16); }
.is-ready .signal-dot { border-color: rgba(160,211,180,.4); background: rgba(160,211,180,.1); }
.is-ready .signal-dot i { background: #A0D3B4; box-shadow: 0 0 0 4px rgba(160,211,180,.16); }
.readiness__eyebrow { margin: 0 0 4px; font-size: 9px; letter-spacing: .2em; color: #D3B8AE; }
.readiness h3 { margin: 0; font-size: 17px; font-weight: 600; letter-spacing: .01em; }
.readiness__body { min-width: 0; flex: 1; display: flex; flex-direction: column; justify-content: space-between; gap: 10px; }
.readiness__body p { margin: 0; max-width: 650px; font-size: 12px; line-height: 1.7; color: rgba(255,249,245,.72); }
.readiness__body strong { color: #F7C8A8; font-weight: 600; }
.readiness__facts { display: flex; flex-wrap: wrap; gap: 18px; font-size: 11px; color: rgba(255,249,245,.52); }
.readiness__facts b { margin-left: 4px; color: #FFF9F5; font-weight: 600; }
.monitor-grid { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(280px, 1fr); gap: 18px; align-items: start; }
.monitor-main, .monitor-side { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
.stat-ledger { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1px; background: var(--hb-line); border: 1px solid var(--hb-line); border-radius: 20px; overflow: hidden; box-shadow: 0 8px 28px -24px rgba(72,42,37,.28); }
.stat-block { padding: 18px 20px 17px; background: #FFFCFA; min-width: 0; }
.stat-block.is-feature { background: #C84262; color: #FFF9F5; }
.stat-block p { margin: 0 0 10px; font-size: 11px; color: var(--hb-text-3); letter-spacing: .04em; }
.stat-block.is-feature p { color: rgba(255,249,245,.74); }
.stat-value { display: flex; align-items: baseline; gap: 5px; }
.stat-value strong { font-family: Georgia, 'Times New Roman', serif; font-size: 36px; font-weight: 500; line-height: 1.1; letter-spacing: -.02em; font-variant-numeric: tabular-nums; color: var(--hb-text); }
.stat-block.is-feature .stat-value strong { font-size: 42px; color: #FFF9F5; }
.stat-value small { font-size: 11px; color: var(--hb-text-3); }
.stat-block.is-feature .stat-value small { color: rgba(255,249,245,.72); }
.stat-block > span { display: block; margin-top: 8px; font-size: 10px; line-height: 1.5; color: var(--hb-text-3); }
.stat-block.is-feature > span { color: rgba(255,249,245,.64); }
.calls-card { padding: 22px 22px 16px; }
.block-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 12px; }
.block-head .eyebrow { margin-bottom: 5px; }
.block-head h3 { margin: 0; font-family: Georgia, 'Songti SC', 'SimSun', serif; font-size: 20px; font-weight: 600; color: var(--hb-text); }
.head-glyph { color: #C7A29A; font-size: 23px; margin-top: 6px; }
.count-pill { font-size: 10px; color: var(--hb-text-2); padding: 5px 9px; border-radius: 6px; background: #FBF3EE; white-space: nowrap; }
.calls-table { display: flex; flex-direction: column; }
.calls-row { display: grid; grid-template-columns: minmax(130px, 1.15fr) minmax(130px, 1.25fr) 80px 64px 62px 70px; align-items: center; gap: 10px; padding: 13px 2px; border-top: 1px solid #F3EAE4; font-size: 11px; color: var(--hb-text-2); }
.calls-row > span { min-width: 0; }
.calls-row--head { padding: 9px 2px; border-top: 0; border-bottom: 1px solid var(--hb-line); background: transparent; font-size: 10px; letter-spacing: .04em; color: var(--hb-text-3); }
.cell-main { display: flex; flex-direction: column; gap: 3px; }
.cell-main b { font-size: 11px; font-weight: 600; color: var(--hb-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cell-main small { font-size: 10px; color: var(--hb-text-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.status-chip { display: inline-block; font-style: normal; font-size: 10px; font-weight: 500; line-height: 1.5; padding: 2px 7px; border-radius: 5px; white-space: nowrap; }
.status-chip.ok { color: #28694F; background: #EAF4EE; }
.status-chip.warn { color: #8A5C16; background: #FCF1DA; }
.status-chip.error { color: #A53644; background: #FCECEF; }
.cell-error { display: block; margin-top: 3px; font-size: 9px; color: #A53644; }
.call-empty { padding: 38px 16px 32px; text-align: center; border-top: 1px solid #F3EAE4; }
.empty-mark { display: inline-grid; place-items: center; width: 42px; height: 42px; border-radius: 50%; background: #FBF2EC; color: #BD8A7C; font-size: 20px; margin-bottom: 12px; }
.call-empty strong { display: block; font-family: Georgia, 'Songti SC', 'SimSun', serif; font-size: 17px; font-weight: 600; color: var(--hb-text); }
.call-empty p { max-width: 320px; margin: 7px auto 0; font-size: 11px; line-height: 1.7; color: var(--hb-text-3); }
.channels-card { padding: 22px 20px 6px; }
.channel-list { display: flex; flex-direction: column; }
.channel-row { padding: 15px 0 13px; border-top: 1px solid #F3EAE4; }
.channel-head { display: flex; align-items: center; gap: 9px; }
.channel-icon { display: inline-grid; place-items: center; width: 30px; height: 30px; border-radius: 9px; background: #FBF1EA; color: #B06B58; font-family: Georgia, serif; font-size: 12px; font-weight: 600; flex: 0 0 auto; }
.channel-head > div { min-width: 0; flex: 1; }
.channel-head h4 { margin: 0; font-size: 12px; font-weight: 600; color: var(--hb-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.channel-head p { margin: 3px 0 0; font-size: 9px; color: var(--hb-text-3); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.channel-foot { display: flex; justify-content: space-between; align-items: center; margin: 10px 0 0 39px; font-size: 10px; color: var(--hb-text-3); }
.channel-foot b { font-weight: 500; color: var(--hb-text-2); }
.provider-note { padding: 22px 22px 21px; border-radius: 20px; background: #FCF1EA; border: 1px solid #F8E1D6; }
.provider-note blockquote { margin: 12px 0 11px; font-family: Georgia, 'Songti SC', 'SimSun', serif; font-size: 20px; font-weight: 500; line-height: 1.55; letter-spacing: .01em; color: #6A4039; }
.provider-note > p:last-child { margin: 0; font-size: 11px; line-height: 1.75; color: #8C6F66; }
.monitor-foot { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; padding: 3px 2px 0; font-size: 10px; color: #AA9B94; letter-spacing: .02em; }
@media (max-width: 1120px) { .monitor-grid { grid-template-columns: minmax(0, 1fr); } .monitor-side { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); align-items: stretch; } }
@media (max-width: 760px) { .display-title { font-size: 27px; } .readiness { flex-direction: column; gap: 14px; padding: 18px; } .readiness__signal { border-right: 0; padding-right: 0; min-width: 0; padding-bottom: 13px; border-bottom: 1px solid rgba(255,255,255,.14); } .monitor-side { display: flex; } .calls-card { padding: 18px 15px 10px; overflow: hidden; } .calls-row { grid-template-columns: minmax(100px, 1.2fr) minmax(100px, 1.1fr) 66px; gap: 8px; } .calls-row > span:nth-child(4), .calls-row > span:nth-child(5), .calls-row > span:nth-child(6) { display: none; } .stat-block { padding: 16px 15px; } .stat-value strong { font-size: 29px; } .stat-block.is-feature .stat-value strong { font-size: 32px; } .stat-ledger { border-radius: 16px; } .channel-head h4 { font-size: 11px; } .refreshed { display: none; } }
</style>
