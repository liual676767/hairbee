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

const stageTasks = [
  { day: '第 1-7 天', title: '第一阶段 · 建立日常护理习惯', desc: '按建议频率温和清洁，护发素只涂抹发中至发尾，记录头皮出油与发尾状态。' },
  { day: '第 8-14 天', title: '第二阶段 · 记录使用体验', desc: '记录洗后蓬松度、发尾顺滑度与头皮舒适度，观察是否需要调整清洁频率。' },
  { day: '第 15-21 天', title: '第三阶段 · 回顾与调整方案', desc: '回顾三周打卡记录，总结更适合自己的洗护方式，必要时重新检测。' }
]
</script>

<template>
  <HbPage title="21 天养护计划" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="plan-hero">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="hb-muted">第 {{ demo.care_plan.current_day }} / {{ demo.care_plan.total_days }} 天</text>
        </view>
        <text class="plan-hero__title">{{ demo.care_plan.title }}</text>
        <text class="plan-hero__sub">{{ demo.care_plan.subtitle }}</text>
        <view class="plan-progress">
          <view class="plan-progress__fill" :style="{ width: demo.care_plan.progress_percent + '%' }" />
        </view>
        <view class="plan-metrics">
          <view class="plan-metric"><text class="plan-metric__num">{{ demo.care_plan.streak_days }}</text><text class="plan-metric__label">连续打卡</text></view>
          <view class="plan-metric"><text class="plan-metric__num">{{ demo.care_plan.completed_days }}</text><text class="plan-metric__label">累计完成</text></view>
          <view class="plan-metric"><text class="plan-metric__num">{{ demo.care_plan.points_balance }}</text><text class="plan-metric__label">蜜豆余额</text></view>
        </view>
      </view>

      <HbCard class="hb-mt-4" variant="warm">
        <view class="hb-between">
          <text class="hb-card-title">今日任务</text>
          <HbTag variant="gold">+{{ demo.care_plan.today_task.points_reward }} 蜜豆</HbTag>
        </view>
        <text class="plan-task-title">{{ demo.care_plan.today_task.title }}</text>
        <text class="hb-body plan-task-desc">{{ demo.care_plan.today_task.description }}</text>
        <HbButton size="md" class="hb-mt-3" @click="go(ROUTES.checkin)">去打卡</HbButton>
      </HbCard>

      <view class="hb-mt-5">
        <text class="hb-card-title">三个阶段</text>
        <view class="stage-list">
          <HbCard v-for="stage in stageTasks" :key="stage.day" padding="14px 16px">
            <view class="hb-row hb-gap-2">
              <HbTag variant="gray">{{ stage.day }}</HbTag>
              <text class="stage-title">{{ stage.title }}</text>
            </view>
            <text class="stage-desc">{{ stage.desc }}</text>
          </HbCard>
        </view>
      </view>

      <view class="hb-mt-5">
        <text class="hb-card-title">阶段奖励说明（演示规则）</text>
        <HbCard variant="honey" class="hb-mt-3" padding="14px 16px">
          <text class="plan-reward">{{ demo.care_plan.stage_rewards }}</text>
          <text class="plan-reward-note">同一用户同一天同一任务只能领取一次奖励；蜜豆默认不可提现，真实积分规则由后台配置。</text>
        </HbCard>
      </view>

      <view class="plan-actions">
        <HbButton variant="secondary" size="md" @click="go(ROUTES.calendar)">查看打卡日历</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.points)">我的蜜豆</HbButton>
        <HbButton variant="ghost" size="md" @click="goTab('report')">查看我的报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无养护计划"
          desc="完成真实发质检测并生成报告后，可根据报告生成 21 天养护计划。养护计划与积分系统将在第四阶段接入。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">计划说明</text>
        <view class="stage-list">
          <HbCard v-for="stage in stageTasks" :key="stage.day" variant="flat" padding="14px 16px">
            <text class="stage-title">{{ stage.title }}</text>
            <text class="stage-desc">{{ stage.desc }}</text>
          </HbCard>
        </view>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.plan-hero {
  border-radius: 22px;
  padding: 18px 16px;
  background: linear-gradient(150deg, #fff1f3 0%, #ffe9e0 55%, #fff4e3 100%);
}

.plan-hero__title {
  display: block;
  margin-top: 10px;
  font-size: 24px;
  font-weight: 700;
  color: var(--hb-text);
}

.plan-hero__sub {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--hb-text-2);
}

.plan-progress {
  margin-top: 16px;
  height: 8px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.75);
  overflow: hidden;
}

.plan-progress__fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #f7a6b4 0%, #ef627d 100%);
}

.plan-metrics {
  display: flex;
  flex-direction: row;
  margin-top: 14px;
  gap: 8px;
}

.plan-metric {
  flex: 1;
  background: rgba(255, 255, 255, 0.7);
  border-radius: 12px;
  padding: 9px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.plan-metric__num {
  font-size: 20px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.plan-metric__label {
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.plan-task-title {
  display: block;
  margin-top: 10px;
  font-size: 17px;
  font-weight: 600;
  color: var(--hb-text);
}

.plan-task-desc {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.stage-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.stage-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.stage-desc {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.plan-reward {
  display: block;
  font-size: 13px;
  line-height: 1.7;
  color: #5f3d00;
  font-weight: 500;
}

.plan-reward-note {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  line-height: 1.6;
  color: #8a6a2c;
}

.plan-actions {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
