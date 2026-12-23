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

const rows = computed(() => [
  { label: '头皮状态倾向', a: '头皮偏油倾向（演示）', b: '头皮偏油倾向（演示）' },
  { label: '发丝特点', a: '发尾偏干、容易扁塌（演示）', b: '发尾偏干（演示）' },
  { label: '自述出油频率', a: '12 至 24 小时（演示）', b: '1 至 2 天（演示）' },
  { label: '自述毛躁情况', a: '发尾存在一定毛躁（演示）', b: '发尾毛躁较明显（演示）' },
  { label: '日常护理习惯', a: '染发后加强发尾保湿（演示）', b: '未规律使用护发素（演示）' },
  { label: '当前洗护需求', a: '温和清洁、发尾保湿（演示）', b: '发尾保湿、烫染护理（演示）' },
  { label: '使用商品反馈', a: '暂无真实使用反馈', b: '暂无真实使用反馈' }
])
</script>

<template>
  <HbPage title="报告对比" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="hb-notice hb-notice--info">
        演示数据：对比两份演示报告，用于展示对比维度与可比性提示，评分与文字不代表真实检测变化。
      </view>

      <view class="compare-pick">
        <view class="pick-card">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="pick-card__title">演示报告 A</text>
          <text class="pick-card__date">2026-12-20 · 问卷 v1.0</text>
        </view>
        <view class="pick-vs">VS</view>
        <view class="pick-card">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="pick-card__title">演示报告 B</text>
          <text class="pick-card__date">2026-11-28 · 问卷 v0.9</text>
        </view>
      </view>

      <view class="hb-notice hb-mt-3">
        可比性提示：两份演示报告的问卷版本不同，部分维度仅作界面展示，不进行比较结论判断；评分变化不代表护理效果。
      </view>

      <view class="compare-table hb-mt-4">
        <view class="compare-row compare-row--head">
          <text class="compare-cell compare-cell--label">对比维度</text>
          <text class="compare-cell">演示报告 A</text>
          <text class="compare-cell">演示报告 B</text>
        </view>
        <view v-for="row in rows" :key="row.label" class="compare-row">
          <text class="compare-cell compare-cell--label">{{ row.label }}</text>
          <text class="compare-cell">{{ row.a }}</text>
          <text class="compare-cell">{{ row.b }}</text>
        </view>
      </view>

      <view class="compare-actions">
        <HbButton size="lg" @click="goTab('report')">返回我的报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无报告可对比"
          desc="至少需要两份真实发质报告才能进行对比；报告生成能力将在第二阶段接入。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">对比维度</text>
        <text class="hb-body compare-desc">头皮状态倾向、发丝特点、自述出油频率、自述毛躁情况、日常护理习惯、当前洗护需求、使用商品反馈。不同问卷版本或分析模式会先判断可比性并提示差异。</text>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.compare-pick {
  display: flex;
  flex-direction: row;
  align-items: stretch;
  gap: 8px;
  margin-top: 14px;
}

.pick-card {
  flex: 1;
  background: #fff;
  border-radius: 16px;
  padding: 12px;
  box-shadow: var(--hb-shadow-card);
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

.pick-card__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.pick-card__date {
  font-size: 11px;
  color: var(--hb-text-3);
}

.pick-vs {
  align-self: center;
  font-size: 11px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  background: rgba(239, 98, 125, 0.1);
  border-radius: 999px;
  padding: 5px 8px;
}

.compare-table {
  background: #fff;
  border-radius: 18px;
  overflow: hidden;
  box-shadow: var(--hb-shadow-card);
}

.compare-row {
  display: flex;
  flex-direction: row;
  border-bottom: 1px solid var(--hb-line);
}

.compare-row:last-child {
  border-bottom: none;
}

.compare-row--head {
  background: #fff4f1;
}

.compare-cell {
  flex: 1;
  padding: 10px 8px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--hb-text-2);
  word-break: break-word;
}

.compare-cell--label {
  flex: 0 0 84px;
  font-weight: 600;
  color: var(--hb-text);
  background: #fbf7f4;
}

.compare-row--head .compare-cell {
  font-weight: 600;
  color: var(--hb-text);
}

.compare-actions {
  margin-top: 20px;
}

.compare-desc {
  display: block;
  margin-top: 8px;
  font-size: 13px;
}
</style>
