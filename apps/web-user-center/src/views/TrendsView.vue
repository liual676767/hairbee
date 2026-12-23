<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import type { TrendPayload } from '../types'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const metric = ref('overall')
const data = ref<TrendPayload | null>(null)

const W = 330
const H = 176
const PAD_X = 22
const PAD_Y = 26

const chart = computed(() => {
  const points = data.value?.points || []
  if (points.length === 0) return null
  const values = points.map((p) => p.value)
  const minValue = Math.min(...values)
  const maxValue = Math.max(...values)
  const span = Math.max(10, maxValue - minValue)
  const low = Math.max(0, minValue - span * 0.35)
  const high = Math.min(100, maxValue + span * 0.25)
  const range = Math.max(1, high - low)
  const stepX = points.length > 1 ? (W - PAD_X * 2) / (points.length - 1) : 0
  const coords = points.map((p, index) => {
    const x = points.length > 1 ? PAD_X + index * stepX : W / 2
    const y = H - PAD_Y - ((p.value - low) / range) * (H - PAD_Y * 2)
    return { ...p, x, y, shortDate: p.date.slice(5) }
  })
  const line = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ')
  const area = `${line} L ${coords[coords.length - 1].x.toFixed(1)} ${H - PAD_Y} L ${coords[0].x.toFixed(1)} ${H - PAD_Y} Z`
  return { coords, line, area, low, high }
})

const deltaTone = computed(() => {
  const d = data.value?.delta || 0
  return d > 0 ? 'up' : d < 0 ? 'down' : 'flat'
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.trends(metric.value)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function pick(next: string) {
  if (metric.value === next) return
  metric.value = next
  await load()
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="发质趋势分析" subtitle="基于历史报告，实时计算每项指标走势" />

    <div class="body-pad">
      <LoadingBlock v-if="loading && !data" :rows="3" />
      <ErrorBlock v-else-if="error && !data" :message="error" @retry="load" />
      <template v-else-if="data">
        <div class="metric-scroll">
          <button
            v-for="item in data.available_metrics"
            :key="item.key"
            type="button"
            class="metric-chip"
            :class="{ active: metric === item.key }"
            :data-testid="`trend-metric-${item.key}`"
            @click="pick(item.key)"
          >
            {{ item.label }}
          </button>
        </div>

        <div v-if="data.points.length === 0" class="card empty" data-testid="trend-empty">
          <span class="empty-icon"><AppIcon name="trend" :size="26" /></span>
          <h3>{{ data.metric_label }}暂无趋势数据</h3>
          <p>完成发质分析并生成报告后，这里会自动按时间计算 {{ data.metric_label }} 的变化趋势、平均值与最佳表现。</p>
          <button type="button" class="btn btn-soft btn-sm" style="margin-top: 6px" @click="router.push('/reports')">查看我的报告</button>
        </div>

        <template v-else>
          <section class="trend-hero">
            <div class="between" style="align-items: flex-start">
              <div>
                <div class="tiny" style="color: rgba(255, 238, 212, 0.68)">{{ data.metric_label }} · 累计变化</div>
                <div class="delta-line">
                  <span class="delta-big num" data-testid="trend-delta">{{ data.delta > 0 ? '+' : '' }}{{ data.delta }}</span>
                  <span class="delta-unit">分</span>
                  <span class="delta-tag" :class="deltaTone">
                    <AppIcon :name="data.delta > 0 ? 'arrow-up' : data.delta < 0 ? 'arrow-down' : 'minus'" :size="13" />{{ data.direction_label }}
                  </span>
                </div>
                <div class="tiny" style="color: rgba(255, 238, 212, 0.68); margin-top: 5px">
                  {{ data.first?.value }} 分（{{ data.first?.date }}） → {{ data.latest?.value }} 分（{{ data.latest?.date }}）
                </div>
              </div>
              <span class="report-count"><strong class="num">{{ data.report_count }}</strong> 份报告</span>
            </div>
          </section>

          <section class="card chart-card">
            <div class="between" style="margin-bottom: 8px">
              <h2 style="font-size: 14px; font-weight: 700">{{ data.metric_label }}走势</h2>
              <span class="tiny muted">分数越高越好</span>
            </div>
            <svg v-if="chart" class="trend-svg" :viewBox="`0 0 ${W} ${H}`" role="img" :aria-label="`${data.metric_label}趋势图`" data-testid="trend-chart">
              <defs>
                <linearGradient id="trendArea" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#e2a449" stop-opacity="0.34" />
                  <stop offset="100%" stop-color="#e2a449" stop-opacity="0.02" />
                </linearGradient>
              </defs>
              <line v-for="line in [0.25, 0.5, 0.75]" :key="line" :x1="PAD_X" :x2="W - PAD_X" :y1="PAD_Y + (H - PAD_Y * 2) * line" :y2="PAD_Y + (H - PAD_Y * 2) * line" stroke="rgba(104,73,48,.1)" stroke-dasharray="3 4" />
              <path :d="chart.area" fill="url(#trendArea)" />
              <path :d="chart.line" fill="none" stroke="#c8862c" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
              <g v-for="(point, index) in chart.coords" :key="point.report_id">
                <circle :cx="point.x" :cy="point.y" r="5" fill="#fffdf9" stroke="#c8862c" stroke-width="2.4" />
                <text v-if="index === 0 || index === chart.coords.length - 1 || chart.coords.length <= 5" :x="point.x" :y="point.y - 11" text-anchor="middle" class="chart-value">{{ point.value }}</text>
                <text :x="point.x" :y="H - 8" text-anchor="middle" class="chart-date">{{ point.shortDate }}</text>
              </g>
            </svg>
          </section>

          <section class="stat-row">
            <div class="mini-stat">
              <span class="mini-label">平均值</span>
              <span class="mini-num num">{{ data.average }}</span>
            </div>
            <div class="mini-stat">
              <span class="mini-label">最佳表现</span>
              <span class="mini-num num good">{{ data.best?.value }}</span>
              <span class="tiny muted">{{ data.best?.date }}</span>
            </div>
            <div class="mini-stat">
              <span class="mini-label">相对较低</span>
              <span class="mini-num num low">{{ data.worst?.value }}</span>
              <span class="tiny muted">{{ data.worst?.date }}</span>
            </div>
          </section>

          <section class="section">
            <div class="section-head"><h2>历次记录</h2><span class="tiny muted">按日期升序</span></div>
            <div class="list-card">
              <button
                v-for="point in data.points"
                :key="point.report_id"
                type="button"
                class="list-row"
                @click="router.push(`/reports/${point.report_id}`)"
              >
                <span class="icon-tile" style="width: 34px; height: 34px; border-radius: 11px"><AppIcon name="report" :size="17" /></span>
                <span class="grow">
                  <span class="row-title">{{ point.date }}</span>
                  <span class="row-sub" style="display: block">综合评分 {{ point.overall_score }} 分</span>
                </span>
                <span class="strong num">{{ point.value }} 分</span>
                <AppIcon name="chevron-right" :size="15" class="muted" />
              </button>
            </div>
          </section>
          <p v-if="error" class="form-error" style="margin-top: 12px">{{ error }}</p>
        </template>
      </template>
    </div>
  </main>
</template>

<style scoped>
.metric-scroll {
  display: flex;
  gap: 7px;
  overflow-x: auto;
  padding: 2px 2px 10px;
  scrollbar-width: none;
}

.metric-scroll::-webkit-scrollbar {
  display: none;
}

.metric-chip {
  flex-shrink: 0;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  border-radius: 999px;
  padding: 7px 13px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-2);
  transition: all 0.15s ease;
}

.metric-chip.active {
  border-color: transparent;
  background: #3b2a21;
  color: #fff7ea;
  box-shadow: 0 5px 12px rgba(59, 42, 33, 0.2);
}

.trend-hero {
  padding: 17px 16px;
  border-radius: 24px;
  background:
    radial-gradient(circle at 92% 8%, rgba(244, 188, 99, 0.42), transparent 42%),
    linear-gradient(148deg, #3d2a21, #583929);
  color: #fff3e1;
  box-shadow: var(--shadow-md);
}

.delta-line {
  display: flex;
  align-items: baseline;
  gap: 5px;
  margin-top: 3px;
}

.delta-big {
  font-size: 40px;
  font-weight: 700;
  line-height: 1.1;
  color: #ffe1a6;
}

.delta-unit {
  font-size: 13px;
  color: rgba(255, 236, 210, 0.7);
}

.delta-tag {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin-left: 4px;
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 600;
  background: rgba(255, 244, 226, 0.14);
  color: #ffebd0;
}

.delta-tag.up { background: rgba(180, 222, 176, 0.22); color: #d6f0d0; }
.delta-tag.down { background: rgba(244, 164, 149, 0.22); color: #ffd2c8; }

.report-count {
  flex-shrink: 0;
  padding: 6px 10px;
  border-radius: 12px;
  font-size: 11px;
  background: rgba(255, 242, 222, 0.12);
  color: rgba(255, 238, 214, 0.82);
  border: 1px solid rgba(255, 229, 189, 0.18);
}

.report-count strong {
  font-size: 15px;
  color: #ffe1a6;
}

.chart-card {
  margin-top: 14px;
  padding: 15px 12px 8px;
}

.trend-svg {
  width: 100%;
  height: auto;
  overflow: visible;
}

.chart-value {
  font-size: 10.5px;
  font-weight: 700;
  fill: #91601e;
}

.chart-date {
  font-size: 9.5px;
  fill: #9b897b;
}

.stat-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-top: 12px;
}

.mini-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 12px 6px;
  border-radius: 17px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
}

.mini-label {
  font-size: 11px;
  color: var(--muted);
}

.mini-num {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.2;
}

.mini-num.good { color: #4f835d; }
.mini-num.low { color: #be6656; }
</style>
