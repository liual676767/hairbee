<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const MILESTONES = [7, 14, 21]

const days = computed(() => {
  const completed = demo.value?.care_plan.completed_days ?? 0
  const current = demo.value?.care_plan.current_day ?? 1
  return Array.from({ length: 21 }, (_, index) => {
    const day = index + 1
    return {
      day,
      state: day <= completed ? 'done' : day === current ? 'today' : 'todo',
      milestone: MILESTONES.includes(day)
    }
  })
})
</script>

<template>
  <HbPage title="打卡日历" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <HbModeBanner text="演示数据 · 日历状态来自演示快照，非真实打卡记录" />

      <!-- 图例：已打卡 / 今天 / 待完成 / 里程碑 -->
      <view class="cl-legend">
        <view class="cl-legend__item"><view class="cl-dot cl-dot--done" /><text class="cl-legend__text">已完成</text></view>
        <view class="cl-legend__item"><view class="cl-dot cl-dot--today" /><text class="cl-legend__text">今天</text></view>
        <view class="cl-legend__item"><view class="cl-dot cl-dot--todo" /><text class="cl-legend__text">待完成</text></view>
        <view class="cl-legend__item"><view class="cl-dot cl-dot--milestone" /><text class="cl-legend__text">阶段奖励</text></view>
      </view>

      <HbCard class="hb-mt-4">
        <view class="hb-between">
          <text class="cl-block-title">21 天养护日历</text>
          <HbTag variant="gold">演示数据</HbTag>
        </view>
        <view class="cl-grid">
          <view v-for="item in days" :key="item.day" class="cl-day" :class="[`cl-day--${item.state}`, { 'cl-day--milestone': item.milestone }]">
            <text v-if="item.milestone" class="cl-day__flag">{{ item.day }}</text>
            <text class="cl-day__num">{{ item.day }}</text>
            <text class="cl-day__label">{{ item.state === 'done' ? '已打卡' : item.state === 'today' ? '今天' : '待打卡' }}</text>
          </view>
        </view>
      </HbCard>

      <HbCard class="hb-mt-4" variant="warm">
        <view class="cl-summary">
          <view class="cl-summary__item">
            <text class="cl-summary__num">{{ demo.care_plan.streak_days }}</text>
            <text class="cl-summary__label">连续打卡</text>
          </view>
          <view class="cl-summary__item">
            <text class="cl-summary__num">{{ demo.care_plan.completed_days }}</text>
            <text class="cl-summary__label">累计完成</text>
          </view>
          <view class="cl-summary__item">
            <text class="cl-summary__num">{{ demo.care_plan.progress_percent }}%</text>
            <text class="cl-summary__label">整体进度</text>
          </view>
        </view>
        <text class="cl-stage">阶段奖励：第 7 天 +20、第 14 天 +40、第 21 天 +80 蜜豆（演示规则）。</text>
      </HbCard>

      <view class="cl-actions">
        <HbButton size="lg" @click="go(ROUTES.checkin)">去今日打卡</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.carePlan)">返回养护计划</HbButton>
        <HbButton variant="ghost" size="md" @click="goTab('report')">查看我的报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无打卡记录"
          desc="加入 21 天养护计划并完成每日打卡后，这里会展示真实打卡日历、连续打卡天数与里程碑。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>


.cl-legend {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 12px;
  padding: 0 2px;
}

.cl-legend__item {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 5px;
}

.cl-legend__text {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.cl-dot {
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.cl-dot--done {
  background: var(--hb-primary);
}

.cl-dot--today {
  background: var(--hb-accent);
}

.cl-dot--todo {
  background: var(--hb-neutral-soft);
  border: 1px solid var(--hb-line);
}

.cl-dot--milestone {
  background: var(--hb-gold-ink);
}

.cl-block-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.cl-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 5px;
  margin-top: 12px;
}

.cl-day {
  aspect-ratio: 1 / 1;
  border-radius: var(--hb-radius-sm);
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  background: var(--hb-neutral-soft);
}

.cl-day__num {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-text-2);
  line-height: 1.1;
}

.cl-day__label {
  font-size: 8px;
  color: var(--hb-text-3);
  line-height: 1.1;
  transform: scale(0.95);
}

.cl-day--done {
  background: var(--hb-primary-soft);
}

.cl-day--done .cl-day__num,
.cl-day--done .cl-day__label {
  color: var(--hb-primary-dark);
}

.cl-day--today {
  background: var(--hb-accent-soft);
  border: 1px solid var(--hb-accent);
}

.cl-day--today .cl-day__num {
  color: var(--hb-warning-ink);
}

/* 里程碑：金色左上角标 + 边框 */
.cl-day--milestone {
  border: 1px solid var(--hb-gold-ink);
}

.cl-day__flag {
  position: absolute;
  top: 2px;
  right: 3px;
  font-size: 7px;
  font-weight: 700;
  color: var(--hb-gold-ink);
  line-height: 1;
  transform: scale(0.95);
}

.cl-summary {
  display: flex;
  flex-direction: row;
  gap: 8px;
}

.cl-summary__item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.cl-summary__num {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.cl-summary__label {
  margin-top: 3px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
  text-align: center;
}

.cl-stage {
  display: block;
  margin-top: 12px;
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.cl-actions {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
