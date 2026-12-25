<script setup lang="ts">
/**
 * 发质趋势
 *
 * 设计依据 PAGE_AUDIT.md §2.14（「趋势为 3 点折线描述，无坐标轴」）：
 *  - 用 HbTrendLine 画真实的新旧对比；
 *  - 数据只来自演示快照的 2 条报告（当前值与页面内声明的演示历史值）——
 *    只有 2 个数据点时明确说明「数据点不足，趋势仅供参考」；
 *  - 无数据的维度不补齐。
 */
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbTrendLine from '@/components/HbTrendLine.vue'
import { useAppStore } from '@/stores/app'
import { goTab } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

/**
 * 演示历史值：页面内显式声明的固定值（对应 2026-11-28 的演示报告）。
 * 不随机、不插值；当前值来自后端演示快照。
 */
const DEMO_PREV: Record<string, number> = { oiliness: 66, dryness: 60, frizz: 50, flatness: 58, dye_care: 42 }
const DEMO_PREV_DATE = '11.28'
const DEMO_CURRENT_DATE = '12.20'

const series = computed(() => {
  if (!demo.value) return []
  return demo.value.report.features.map((f) => {
    const prev = DEMO_PREV[f.key]
    const hasPrev = typeof prev === 'number'
    const hasCur = typeof f.score === 'number' && f.score !== null
    return {
      key: f.key,
      label: f.label,
      current: hasCur ? (f.score as number) : null,
      prev: hasPrev ? prev : null,
      delta: hasCur && hasPrev ? (f.score as number) - prev : null,
      points:
        hasCur && hasPrev
          ? [
              { label: DEMO_PREV_DATE, value: prev },
              { label: DEMO_CURRENT_DATE, value: f.score as number }
            ]
          : []
    }
  })
})

const scored = computed(() => series.value.filter((s) => s.points.length > 0))

/** 综合展示值：仅取有前后两点的维度求均值，不补齐 */
const overall = computed(() => {
  if (!scored.value.length) return null
  const cur = scored.value.map((s) => s.current as number)
  const prev = scored.value.map((s) => s.prev as number)
  const avg = (list: number[]) => Math.round((list.reduce((a, b) => a + b, 0) / list.length) * 10) / 10
  return {
    points: [
      { label: DEMO_PREV_DATE, value: avg(prev) },
      { label: DEMO_CURRENT_DATE, value: avg(cur) }
    ],
    delta: Math.round((avg(cur) - avg(prev)) * 10) / 10
  }
})

const dataPointCount = computed(() => (scored.value.length ? 2 : 0))
</script>

<template>
  <HbPage title="发质趋势" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="trend-head">
        <HbTag variant="gold">演示数据</HbTag>
        <text class="trend-head__text">两次演示记录：{{ DEMO_PREV_DATE }} → {{ DEMO_CURRENT_DATE }}</text>
      </view>

      <!-- 数据点不足的显式说明 -->
      <view class="insufficient">
        <uni-icons type="info" size="14" color="#7C5206" />
        <text class="insufficient__text">
          当前只有 {{ dataPointCount }} 个数据点（两次演示记录），趋势线仅用于说明图表结构，不足以判断发质变化。真实趋势需要至少 3 次检测。
        </text>
      </view>

      <!-- 综合趋势 -->
      <HbCard v-if="overall" class="hb-mt-4">
        <view class="hb-between">
          <text class="hb-card-title">综合相对值</text>
          <HbTag :variant="overall.delta === 0 ? 'gray' : 'brand'">
            {{ overall.delta === 0 ? '持平' : overall.delta > 0 ? `+${overall.delta}` : `${overall.delta}` }}
          </HbTag>
        </view>
        <view class="chart-wrap">
          <HbTrendLine :points="overall.points" :height="140" tone="brand" unit="" />
        </view>
        <text class="hb-muted chart-note">综合相对值为本次可比较维度的均值，未补齐「暂无数据」的维度。</text>
      </HbCard>

      <!-- 各维度 -->
      <view class="hb-mt-5">
        <view class="hb-between">
          <text class="hb-card-title">各维度变化</text>
          <text class="dim-count">{{ scored.length }} / {{ series.length }} 项可比</text>
        </view>
        <view class="dims">
          <HbCard v-for="item in series" :key="item.key" padding="14px 16px">
            <view class="hb-between">
              <text class="dim-label">{{ item.label }}</text>
              <view class="hb-row hb-gap-2">
                <HbTag v-if="item.delta !== null" :variant="item.delta === 0 ? 'gray' : 'brand'">
                  {{ item.delta === 0 ? '持平' : item.delta > 0 ? `+${item.delta}` : `${item.delta}` }}
                </HbTag>
                <text class="dim-value">{{ item.current === null ? '暂无数据' : item.current }}</text>
              </view>
            </view>

            <view v-if="item.points.length" class="chart-wrap chart-wrap--small">
              <HbTrendLine :points="item.points" :height="112" tone="gold" :show-value="false" />
            </view>
            <text v-else class="dim-nodata">该维度缺少前一次记录或当前值，不做趋势推断。</text>
          </HbCard>
        </view>
      </view>

      <view class="trend-note">
        <text class="trend-note__text">
          相对特征值仅用于展示问卷与可观察特征的变化，不是医学准确率或疗效概率。不同问卷版本或分析模式下的结果不会直接混在一起比较。
        </text>
      </view>

      <view class="trend-actions">
        <HbButton variant="secondary" size="md" @click="goTab('report')">返回报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无趋势记录"
          desc="完成两次及以上真实检测后，这里会按时间展示发质特征变化，并提示不同问卷版本的可比性差异。"
          action-text="了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <view class="trend-note hb-mt-4">
        <text class="trend-note__text">
          评分变化仅代表问卷与可观察特征的相对变化，不得宣传为治疗效果；不同问卷版本或分析模式不会直接混在一起比较。
        </text>
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.trend-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.trend-head__text {
  font-size: 11px;
  color: var(--hb-text-2);
}

.insufficient {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 6px;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
}

.insufficient__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.65;
  color: var(--hb-warning-ink);
}

.chart-wrap {
  margin-top: 12px;
}

.chart-wrap--small {
  margin-top: 8px;
}

.chart-note {
  display: block;
  margin-top: 10px;
  line-height: 1.6;
}

.dim-count {
  font-size: 11px;
  color: var(--hb-text-3);
}

.dims {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.dim-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.dim-value {
  min-width: 40px;
  text-align: right;
  font-size: 14px;
  font-weight: 700;
  color: var(--hb-text);
  font-variant-numeric: tabular-nums;
}

.dim-nodata {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  line-height: 1.55;
  color: var(--hb-text-3);
}

.trend-note {
  margin-top: 18px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.trend-note__text {
  font-size: 11px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.trend-actions {
  margin-top: 18px;
}
</style>
