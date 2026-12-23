<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import type { ComparePayload, ReportSummary } from '../types'
import { formatDateCN } from '../utils/format'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const loadingCompare = ref(false)
const error = ref('')
const compareError = ref('')
const reports = ref<ReportSummary[]>([])
const baseId = ref('')
const targetId = ref('')
const result = ref<ComparePayload | null>(null)

const hasEnough = computed(() => reports.value.length >= 2)

async function loadInitial() {
  loading.value = true
  error.value = ''
  try {
    const data = await ucApi.reports()
    reports.value = data.items
    if (data.items.length >= 2) {
      const qBase = typeof route.query.base === 'string' ? route.query.base : ''
      const qTarget = typeof route.query.target === 'string' ? route.query.target : ''
      const ids = new Set(data.items.map((r) => r.id))
      const validBase = ids.has(qBase) ? qBase : data.items[1].id
      const validTarget = ids.has(qTarget) ? qTarget : data.items[0].id
      baseId.value = validBase
      targetId.value = validTarget === validBase ? data.items[0].id === validBase ? data.items[1].id : data.items[0].id : validTarget
      await runCompare()
    }
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function runCompare() {
  compareError.value = ''
  if (!baseId.value || !targetId.value) {
    compareError.value = '请选择两份报告'
    return
  }
  if (baseId.value === targetId.value) {
    compareError.value = '基准报告与目标报告不能相同，请重新选择'
    return
  }
  loadingCompare.value = true
  try {
    result.value = await ucApi.compareReports(baseId.value, targetId.value)
  } catch (e) {
    compareError.value = errorText(e)
  } finally {
    loadingCompare.value = false
  }
}

function swap() {
  const tmp = baseId.value
  baseId.value = targetId.value
  targetId.value = tmp
  runCompare()
}

function deltaClass(delta: number): string {
  return delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat'
}

onMounted(loadInitial)
</script>

<template>
  <main class="page">
    <PageHeader title="历史报告对比" subtitle="把两份报告放在一起，看见真实变化" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error" :message="error" @retry="loadInitial" />

      <div v-else-if="!hasEnough" class="card empty" data-testid="compare-empty">
        <span class="empty-icon"><AppIcon name="compare" :size="26" /></span>
        <h3>至少需要两份报告才能对比</h3>
        <p>当前共有 {{ reports.length }} 份报告。完成新的发质分析后，就能把不同时间的报告放在一起比较变化。</p>
        <button type="button" class="btn btn-soft btn-sm" style="margin-top: 6px" @click="router.push('/reports')">
          <AppIcon name="report" :size="15" />查看我的报告
        </button>
      </div>

      <template v-else>
        <section class="card picker-card">
          <div class="field">
            <label for="compare-base">基准报告（较早）</label>
            <select id="compare-base" v-model="baseId" class="select" data-testid="compare-base">
              <option v-for="report in reports" :key="report.id" :value="report.id">
                {{ report.report_date }} · {{ report.title }}（{{ report.overall_score }} 分）
              </option>
            </select>
          </div>
          <div class="swap-row">
            <span class="swap-line" />
            <button type="button" class="swap-btn" aria-label="交换对比报告" data-testid="compare-swap" @click="swap">
              <AppIcon name="refresh" :size="16" />
            </button>
            <span class="swap-line" />
          </div>
          <div class="field">
            <label for="compare-target">目标报告（较新）</label>
            <select id="compare-target" v-model="targetId" class="select" data-testid="compare-target">
              <option v-for="report in reports" :key="report.id" :value="report.id">
                {{ report.report_date }} · {{ report.title }}（{{ report.overall_score }} 分）
              </option>
            </select>
          </div>
          <button type="button" class="btn btn-dark btn-block" style="margin-top: 14px" :disabled="loadingCompare" data-testid="compare-run" @click="runCompare">
            <AppIcon name="compare" :size="16" />{{ loadingCompare ? '正在对比…' : '开始对比' }}
          </button>
          <p v-if="compareError" class="form-error" role="alert" style="margin-top: 10px" data-testid="compare-error">{{ compareError }}</p>
        </section>

        <div v-if="loadingCompare && !result" style="margin-top: 14px"><LoadingBlock :rows="2" /></div>

        <template v-if="result">
          <section class="overall-card" data-testid="compare-overall">
            <div class="between" style="align-items: flex-start">
              <div>
                <div class="tiny muted">综合评分变化</div>
                <div class="overall-score-row">
                  <span class="score-old num">{{ result.overall.base }}</span>
                  <AppIcon name="chevron-right" :size="18" class="muted" />
                  <span class="score-new num">{{ result.overall.target }}</span>
                </div>
                <div class="row wrap" style="gap: 6px; margin-top: 6px">
                  <span class="delta-pill" :class="deltaClass(result.overall.delta)" data-testid="compare-delta">
                    <AppIcon :name="result.overall.delta > 0 ? 'arrow-up' : result.overall.delta < 0 ? 'arrow-down' : 'minus'" :size="13" />
                    {{ result.overall.delta > 0 ? '+' : '' }}{{ result.overall.delta }} 分
                  </span>
                  <span class="tag tag-muted">间隔 {{ result.days_between }} 天</span>
                </div>
              </div>
              <div class="result-stamp">
                <AppIcon name="sparkle" :size="20" />
                <span>{{ result.overall.direction_label }}</span>
              </div>
            </div>
            <p class="overall-summary">{{ result.overall.summary }}</p>
            <div class="date-compare">
              <span>{{ formatDateCN(result.base.report_date, false) }} · {{ result.base.title }}</span>
              <AppIcon name="chevron-right" :size="13" />
              <span>{{ formatDateCN(result.target.report_date, false) }} · {{ result.target.title }}</span>
            </div>
          </section>

          <section class="section">
            <div class="section-head"><h2>关键发现</h2></div>
            <div class="insight-list">
              <div v-for="(text, index) in result.insights" :key="index" class="insight-row">
                <span class="insight-dot">{{ index + 1 }}</span>
                <span>{{ text }}</span>
              </div>
            </div>
          </section>

          <section class="section">
            <div class="section-head"><h2>六项指标逐项对比</h2></div>
            <div class="stack-sm">
              <article v-for="metric in result.metrics" :key="metric.key" class="metric-compare" :data-testid="`compare-metric-${metric.key}`">
                <div class="between">
                  <span class="strong" style="font-size: 13.5px">{{ metric.label }}</span>
                  <span class="delta-pill small" :class="deltaClass(metric.delta)">
                    {{ metric.direction === 'stable' ? '持平' : `${metric.direction === 'improved' ? '提升' : '下降'} ${Math.abs(metric.delta)} 分` }}
                  </span>
                </div>
                <div class="metric-bars">
                  <div class="bar-line">
                    <span class="bar-tag">基准</span>
                    <div class="progress-track grow"><div class="progress-bar baseline" :style="{ width: `${metric.base}%` }" /></div>
                    <span class="num bar-val">{{ metric.base }}</span>
                  </div>
                  <div class="bar-line">
                    <span class="bar-tag target">目标</span>
                    <div class="progress-track grow"><div class="progress-bar" :style="{ width: `${metric.target}%` }" /></div>
                    <span class="num bar-val strong">{{ metric.target }}</span>
                  </div>
                </div>
              </article>
            </div>
          </section>

          <button type="button" class="btn btn-soft btn-block" style="margin-top: 16px" data-testid="compare-trends-btn" @click="router.push('/trends')">
            <AppIcon name="trend" :size="16" />查看完整发质趋势
          </button>
        </template>
      </template>
    </div>
  </main>
</template>

<style scoped>
.picker-card {
  padding: 16px;
}

.swap-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 8px 0;
}

.swap-line {
  flex: 1;
  height: 1px;
  background: var(--line);
}

.swap-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--line-strong);
  background: var(--surface-2);
  color: var(--primary-deep);
}

.overall-card {
  margin-top: 14px;
  padding: 17px 16px;
  border-radius: 24px;
  background:
    radial-gradient(circle at 96% 0%, rgba(242, 187, 99, 0.3), transparent 46%),
    linear-gradient(150deg, #3e2b21, #57392a);
  color: #fff5e4;
  box-shadow: var(--shadow-md);
}

.overall-card .muted,
.overall-card .tiny.muted {
  color: rgba(255, 236, 210, 0.62);
}

.overall-card .tag-muted {
  background: rgba(255, 243, 225, 0.14);
  color: #ffead0;
}

.overall-score-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-top: 6px;
}

.score-old {
  font-size: 26px;
  font-weight: 600;
  color: rgba(255, 236, 208, 0.68);
}

.score-new {
  font-size: 40px;
  font-weight: 700;
  line-height: 1;
  color: #ffe1a6;
}

.delta-pill {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: rgba(255, 255, 255, 0.14);
  color: #ffeed8;
}

.delta-pill.up { background: #e8f3e5; color: #3e7450; }
.delta-pill.down { background: #fbe8e4; color: #b34f42; }
.delta-pill.flat { background: #f1ebe3; color: #7c6b5d; }

.result-stamp {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 9px 10px;
  border-radius: 16px;
  background: rgba(255, 240, 214, 0.12);
  border: 1px solid rgba(255, 226, 178, 0.24);
  font-size: 11px;
  color: #ffe2ae;
}

.overall-summary {
  margin-top: 12px;
  font-size: 13px;
  line-height: 1.65;
  color: rgba(255, 241, 222, 0.88);
}

.date-compare {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 12px;
  padding-top: 11px;
  border-top: 1px dashed rgba(255, 231, 195, 0.22);
  font-size: 11px;
  color: rgba(255, 235, 208, 0.7);
}

.insight-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.insight-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 11px 12px;
  border-radius: 15px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ink-2);
}

.insight-dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--primary-soft);
  color: var(--primary-deep);
  font-size: 11px;
  font-weight: 700;
}

.metric-compare {
  padding: 13px 14px;
  border-radius: 18px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
}

.metric-bars {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 10px;
}

.bar-line {
  display: flex;
  align-items: center;
  gap: 8px;
}

.bar-tag {
  width: 30px;
  font-size: 10.5px;
  color: var(--muted);
  flex-shrink: 0;
}

.bar-tag.target {
  color: var(--primary-deep);
  font-weight: 600;
}

.bar-val {
  width: 26px;
  text-align: right;
  font-size: 12px;
  color: var(--ink-2);
  flex-shrink: 0;
}

.progress-bar.baseline {
  background: #ddcfbe;
}
</style>
