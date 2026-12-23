<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const days = computed(() => {
  const completed = demo.value?.care_plan.completed_days ?? 0
  const current = demo.value?.care_plan.current_day ?? 1
  return Array.from({ length: 21 }, (_, index) => {
    const day = index + 1
    return {
      day,
      state: day <= completed ? 'done' : day === current ? 'today' : 'todo'
    }
  })
})
</script>

<template>
  <HbPage title="打卡日历" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="hb-notice hb-notice--info">
        演示数据：以下日历为演示打卡状态，用于展示 21 天计划日历布局，非真实打卡记录。
      </view>

      <view class="cal-legend">
        <view class="hb-row hb-gap-2"><view class="cal-dot cal-dot--done" /><text class="hb-muted">已完成（演示）</text></view>
        <view class="hb-row hb-gap-2"><view class="cal-dot cal-dot--today" /><text class="hb-muted">今天</text></view>
        <view class="hb-row hb-gap-2"><view class="cal-dot cal-dot--todo" /><text class="hb-muted">待完成</text></view>
      </view>

      <HbCard class="hb-mt-4">
        <view class="hb-between">
          <text class="hb-card-title">21 天养护日历</text>
          <HbTag variant="gold">演示数据</HbTag>
        </view>
        <view class="cal-grid">
          <view v-for="item in days" :key="item.day" class="cal-day" :class="`cal-day--${item.state}`">
            <text class="cal-day__num">{{ item.day }}</text>
            <text class="cal-day__label">{{ item.state === 'done' ? '已打卡' : item.state === 'today' ? '今天' : '待打卡' }}</text>
          </view>
        </view>
      </HbCard>

      <HbCard class="hb-mt-4" variant="warm">
        <view class="cal-summary">
          <view class="cal-summary__item"><text class="cal-summary__num">{{ demo.care_plan.streak_days }}</text><text class="cal-summary__label">连续打卡（演示）</text></view>
          <view class="cal-summary__item"><text class="cal-summary__num">{{ demo.care_plan.completed_days }}</text><text class="cal-summary__label">累计完成（演示）</text></view>
          <view class="cal-summary__item"><text class="cal-summary__num">{{ demo.care_plan.progress_percent }}%</text><text class="cal-summary__label">整体进度</text></view>
        </view>
        <text class="hb-muted cal-stage">阶段奖励：第 7 天 +20、第 14 天 +40、第 21 天 +80 蜜豆（演示规则）。</text>
      </HbCard>

      <view class="cal-actions">
        <HbButton size="lg" @click="go(ROUTES.checkin)">去今日打卡</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.carePlan)">返回养护计划</HbButton>
        <HbButton variant="ghost" size="md" @click="goTab('report')">查看我的报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无打卡记录"
          desc="加入 21 天养护计划并完成每日打卡后，这里会展示真实打卡日历、连续打卡天数与中断记录。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.cal-legend {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 14px;
  padding: 0 2px;
}

.cal-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.cal-dot--done {
  background: var(--hb-primary);
}

.cal-dot--today {
  background: var(--hb-accent);
}

.cal-dot--todo {
  background: #efe4de;
}

.cal-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 6px;
  margin-top: 12px;
}

.cal-day {
  aspect-ratio: 1 / 1;
  border-radius: 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  background: #faf5f2;
}

.cal-day__num {
  font-size: 13px;
  font-weight: 600;
  color: var(--hb-text-2);
}

.cal-day__label {
  font-size: 8px;
  color: var(--hb-text-3);
}

.cal-day--done {
  background: rgba(239, 98, 125, 0.12);
}

.cal-day--done .cal-day__num,
.cal-day--done .cal-day__label {
  color: var(--hb-primary-dark);
}

.cal-day--today {
  background: rgba(243, 184, 75, 0.22);
  border: 1px solid rgba(243, 184, 75, 0.6);
}

.cal-day--today .cal-day__num {
  color: #8a5a00;
}

.cal-summary {
  display: flex;
  flex-direction: row;
  gap: 8px;
}

.cal-summary__item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.cal-summary__num {
  font-size: 21px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.cal-summary__label {
  margin-top: 3px;
  font-size: 11px;
  color: var(--hb-text-2);
  text-align: center;
}

.cal-stage {
  display: block;
  margin-top: 12px;
  line-height: 1.6;
}

.cal-actions {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
