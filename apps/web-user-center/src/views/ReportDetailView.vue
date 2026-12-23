<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import type { ReportDetail, ReportSummary } from '../types'
import { formatDateCN, scoreTone } from '../utils/format'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const error = ref('')
const report = ref<ReportDetail | null>(null)
const previous = ref<ReportSummary | null>(null)

const tone = computed(() => (report.value ? scoreTone(report.value.overall_score) : 'mid'))
const toneColor = computed(() => (tone.value === 'good' ? '#6f956b' : tone.value === 'low' ? '#cd7a69' : '#d4932f'))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const id = String(route.params.id)
    const [detail, list] = await Promise.all([ucApi.report(id), ucApi.reports()])
    report.value = detail.report
    const ordered = [...list.items].sort((a, b) => b.report_date.localeCompare(a.report_date))
    const index = ordered.findIndex((item) => item.id === id)
    previous.value = index >= 0 && index + 1 < ordered.length ? ordered[index + 1] : null
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function goCompare() {
  if (!report.value) return
  if (previous.value) {
    router.push({ path: '/compare', query: { base: previous.value.id, target: report.value.id } })
  } else {
    router.push('/compare')
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="报告详情" :subtitle="report ? formatDateCN(report.report_date) : '正在读取报告…'" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="4" />
      <ErrorBlock v-else-if="error || !report" :message="error || '报告不存在'" @retry="load" />
      <template v-else>
        <section class="score-hero">
          <div class="between" style="align-items: flex-start">
            <div class="grow">
              <div class="row wrap" style="gap: 6px">
                <span class="tag tag-primary">发质分析报告</span>
                <span class="tag tag-muted">{{ formatDateCN(report.report_date) }}</span>
              </div>
              <h1 class="detail-title display-title">{{ report.title }}</h1>
              <p class="hero-summary">{{ report.summary }}</p>
            </div>
            <div
              class="score-dial"
              :style="{ background: `conic-gradient(${toneColor} ${report.overall_score * 3.6}deg, rgba(104,73,48,.1) 0deg)` }"
            >
              <div class="score-dial-inner">
                <span class="dial-num num" data-testid="report-score">{{ report.overall_score }}</span>
                <span class="dial-label">综合评分</span>
              </div>
            </div>
          </div>
        </section>

        <section class="card" style="margin-top: 14px">
          <div class="between" style="margin-bottom: 12px">
            <h2 class="block-title" style="margin: 0">六项发质指标</h2>
            <span class="tiny muted">满分 100 分</span>
          </div>
          <div class="stack-sm" style="gap: 13px">
            <div v-for="metric in report.metric_items" :key="metric.key" :data-testid="`report-metric-${metric.key}`">
              <div class="between" style="margin-bottom: 5px">
                <span class="row" style="gap: 6px">
                  <span class="dot" />
                  <span class="strong" style="font-size: 13px">{{ metric.label }}</span>
                </span>
                <span class="num strong">{{ metric.value }} <span class="tiny muted">分</span></span>
              </div>
              <div class="progress-track">
                <div class="progress-bar" :style="{ width: `${metric.value}%`, background: metric.value >= 75 ? 'linear-gradient(90deg,#a9c6a0,#6f956b)' : metric.value >= 60 ? 'linear-gradient(90deg,#f0bb58,#d4872b)' : 'linear-gradient(90deg,#e8a090,#cb6d5d)' }" />
              </div>
            </div>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>护理建议</h2><span class="tiny muted">共 {{ report.recommendations.length }} 条</span></div>
          <div class="stack-sm">
            <article v-for="(item, index) in report.recommendations" :key="index" class="advice-card">
              <span class="advice-no num">{{ String(index + 1).padStart(2, '0') }}</span>
              <div class="grow">
                <h3>{{ item.title }}</h3>
                <p>{{ item.content }}</p>
              </div>
            </article>
          </div>
        </section>

        <div class="detail-actions">
          <button type="button" class="btn btn-soft" data-testid="report-trend-btn" @click="router.push('/trends')">
            <AppIcon name="trend" :size="16" />发质趋势
          </button>
          <button type="button" class="btn btn-dark grow" data-testid="report-compare-btn" @click="goCompare">
            <AppIcon name="compare" :size="16" />{{ previous ? '与上一份报告对比' : '历史报告对比' }}
          </button>
        </div>
        <p class="form-hint center" style="margin-top: 12px">
          本报告仅用于日常护理参考，不能替代皮肤科医生的专业诊断。
        </p>
      </template>
    </div>
  </main>
</template>

<style scoped>
.score-hero {
  padding: 18px 16px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 98% 0%, rgba(243, 189, 102, 0.26), transparent 46%),
    var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-md);
}

.detail-title {
  margin-top: 8px;
  font-size: 21px;
  font-weight: 700;
  line-height: 1.35;
}

.hero-summary {
  margin-top: 9px;
  font-size: 12.5px;
  line-height: 1.72;
  color: var(--ink-2);
}

.score-dial {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 84px;
  height: 84px;
  flex-shrink: 0;
  border-radius: 50%;
  padding: 6px;
}

.score-dial-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: var(--surface);
}

.dial-num {
  font-size: 27px;
  font-weight: 700;
  line-height: 1;
  color: var(--ink);
}

.dial-label {
  margin-top: 3px;
  font-size: 9.5px;
  color: var(--muted);
}

.block-title {
  font-size: 14.5px;
  font-weight: 700;
}

.advice-card {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 13px 14px;
  border-radius: 18px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
}

.advice-no {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: 11px;
  background: var(--primary-soft);
  color: var(--primary-deep);
  font-size: 12px;
  font-weight: 700;
}

.advice-card h3 {
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.4;
}

.advice-card p {
  margin-top: 3px;
  font-size: 12.5px;
  line-height: 1.68;
  color: var(--ink-2);
}

.detail-actions {
  display: flex;
  gap: 10px;
  margin-top: 20px;
}
</style>
