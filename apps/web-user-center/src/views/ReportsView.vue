<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import type { ReportSummary } from '../types'
import { formatDateCN, scoreTone } from '../utils/format'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const items = ref<ReportSummary[]>([])

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await ucApi.reports()
    items.value = data.items
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function openDetail(id: string) {
  router.push(`/reports/${id}`)
}

function openCompare() {
  router.push({ path: '/compare', query: items.value.length >= 2 ? { target: items.value[0].id, base: items.value[1].id } : {} })
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="我的报告" :subtitle="`共 ${items.length} 份发质分析报告`">
      <template #right>
        <button type="button" class="btn btn-soft btn-sm" data-testid="reports-compare-btn" @click="openCompare">
          <AppIcon name="compare" :size="15" />对比
        </button>
      </template>
    </PageHeader>

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error" :message="error" @retry="load" />
      <div v-else-if="items.length === 0" class="card empty" data-testid="reports-empty">
        <span class="empty-icon"><AppIcon name="report" :size="26" /></span>
        <h3>还没有发质报告</h3>
        <p>完成一次发质分析后，报告会自动归档到这里，你可以随时回看、对比历史变化与发质趋势。</p>
      </div>
      <div v-else class="stack">
        <article
          v-for="(report, index) in items"
          :key="report.id"
          class="report-card"
          :class="{ latest: index === 0 }"
          :data-testid="`report-card-${report.id}`"
        >
          <div class="between" style="align-items: flex-start">
            <div class="grow">
              <div class="row wrap" style="gap: 6px">
                <span v-if="index === 0" class="tag tag-primary">最新报告</span>
                <span class="tag tag-muted">{{ formatDateCN(report.report_date) }}</span>
              </div>
              <h3 class="report-title">{{ report.title }}</h3>
            </div>
            <div class="score-ring" :class="scoreTone(report.overall_score)">
              <span class="score-num num">{{ report.overall_score }}</span>
              <span class="score-label">综合分</span>
            </div>
          </div>

          <p class="report-summary">{{ report.summary }}</p>

          <div class="metric-bars">
            <div v-for="metric in report.metric_items" :key="metric.key" class="metric-bar">
              <div class="between tiny">
                <span class="muted">{{ metric.label }}</span>
                <span class="num strong">{{ metric.value }}</span>
              </div>
              <div class="progress-track" style="height: 5px; margin-top: 4px">
                <div class="progress-bar" :style="{ width: `${metric.value}%` }" />
              </div>
            </div>
          </div>

          <div class="row" style="margin-top: 14px; gap: 8px">
            <button type="button" class="btn btn-primary btn-sm grow" :data-testid="`report-detail-btn-${report.id}`" @click="openDetail(report.id)">
              查看完整报告 <AppIcon name="chevron-right" :size="14" />
            </button>
            <button
              v-if="index < items.length - 1"
              type="button"
              class="btn btn-soft btn-sm"
              :data-testid="`report-compare-with-latest-${report.id}`"
              @click="router.push({ path: '/compare', query: { base: report.id, target: items[0].id } })"
            >
              <AppIcon name="compare" :size="14" />对比最新
            </button>
          </div>
        </article>
      </div>
      <p v-if="!loading && !error && items.length" class="form-hint center" style="margin-top: 14px">
        报告数据来自你的历史发质分析记录，所有分数与指标均实时读取数据库。
      </p>
    </div>
  </main>
</template>

<style scoped>
.report-card {
  padding: 16px;
  border-radius: 24px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.report-card.latest {
  background:
    radial-gradient(circle at 98% 0%, rgba(241, 187, 99, 0.2), transparent 44%),
    var(--surface);
  border-color: rgba(222, 175, 103, 0.34);
  box-shadow: var(--shadow-md);
}

.report-title {
  margin-top: 6px;
  font-size: 17px;
  font-weight: 700;
  line-height: 1.35;
}

.score-ring {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 60px;
  height: 60px;
  flex-shrink: 0;
  border-radius: 50%;
  border: 3px solid #e3b467;
  background: #fdf5e7;
  color: #96601d;
}

.score-ring.good {
  border-color: #86aa82;
  background: #edf5eb;
  color: #4c7757;
}

.score-ring.low {
  border-color: #df9a8c;
  background: #fcf0ed;
  color: #b45748;
}

.score-num {
  font-size: 21px;
  font-weight: 700;
  line-height: 1;
}

.score-label {
  margin-top: 2px;
  font-size: 9.5px;
  opacity: 0.78;
}

.report-summary {
  margin-top: 10px;
  font-size: 12.5px;
  line-height: 1.72;
  color: var(--ink-2);
}

.metric-bars {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px 12px;
  margin-top: 13px;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
}
</style>
