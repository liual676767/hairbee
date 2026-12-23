<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { goTab } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const series = computed(() => {
  if (!demo.value) return []
  const prev: Record<string, number | null> = { oiliness: 66, dryness: 60, frizz: 50, flatness: 58, dye_care: 42 }
  return demo.value.report.features.map((f) => ({
    ...f,
    prev: prev[f.key] ?? null,
    delta: f.score !== null && prev[f.key] !== undefined && prev[f.key] !== null ? f.score - (prev[f.key] as number) : null
  }))
})
</script>

<template>
  <HbPage title="发质趋势" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="hb-notice hb-notice--info">
        演示数据：以下为 2026-11-28 与 2026-12-20 两次演示记录的展示值，仅用于说明趋势页面结构，不代表真实发质变化或护理效果。
      </view>

      <view class="trend-legend">
        <view class="hb-row hb-gap-2"><view class="dot dot--prev" /><text class="hb-muted">演示历史值</text></view>
        <view class="hb-row hb-gap-2"><view class="dot dot--cur" /><text class="hb-muted">演示当前值</text></view>
      </view>

      <HbCard class="hb-mt-3">
        <view v-for="item in series" :key="item.key" class="trend-row">
          <view class="hb-between">
            <text class="trend-label">{{ item.label }}</text>
            <view class="hb-row hb-gap-2">
              <HbTag v-if="item.delta !== null" :variant="item.delta === 0 ? 'gray' : 'brand'">
                {{ item.delta === 0 ? '持平' : item.delta > 0 ? `+${item.delta}` : `${item.delta}` }}
              </HbTag>
              <text class="trend-value">{{ item.score === null ? '暂无数据' : item.score }}</text>
            </view>
          </view>
          <view v-if="item.score !== null" class="trend-bars">
            <view class="trend-bar-row">
              <view class="trend-bar trend-bar--prev" :style="{ width: (item.prev || 0) + '%' }" />
            </view>
            <view class="trend-bar-row">
              <view class="trend-bar trend-bar--cur" :style="{ width: item.score + '%' }" />
            </view>
          </view>
          <view v-else class="trend-nodata">该维度暂无可比数据，不会自动补齐评分</view>
        </view>
        <text class="hb-muted trend-note">相对特征评分仅用于展示问卷与可观察特征的变化，不是医学准确率或疗效概率。</text>
      </HbCard>

      <view class="trend-actions">
        <HbButton variant="secondary" size="md" @click="goTab('report')">返回报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无趋势记录"
          desc="完成两次及以上真实检测后，这里会按时间展示发质特征变化，并提示不同问卷版本的可比性差异。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <view class="hb-notice hb-notice--muted hb-mt-4">
        评分变化仅代表问卷与可观察特征的相对变化，不得宣传为治疗效果；不同问卷版本或分析模式不会直接混在一起比较。
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.trend-legend {
  display: flex;
  flex-direction: row;
  gap: 16px;
  margin-top: 14px;
  padding: 0 2px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot--prev {
  background: #f3c98f;
}

.dot--cur {
  background: var(--hb-primary);
}

.trend-row {
  padding: 12px 0;
  border-bottom: 1px solid var(--hb-line);
}

.trend-row:first-child {
  padding-top: 0;
}

.trend-row:last-of-type {
  border-bottom: none;
}

.trend-label {
  font-size: 14px;
  font-weight: 500;
  color: var(--hb-text);
}

.trend-value {
  font-size: 14px;
  font-weight: 700;
  color: var(--hb-text);
  min-width: 42px;
  text-align: right;
}

.trend-bars {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.trend-bar-row {
  height: 7px;
  border-radius: 999px;
  background: #f7efea;
  overflow: hidden;
}

.trend-bar {
  height: 100%;
  border-radius: 999px;
}

.trend-bar--prev {
  background: #f3c98f;
}

.trend-bar--cur {
  background: linear-gradient(90deg, #f7a6b4 0%, #ef627d 100%);
}

.trend-nodata {
  margin-top: 6px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.trend-note {
  display: block;
  margin-top: 12px;
  line-height: 1.6;
}

.trend-actions {
  margin-top: 18px;
}
</style>
