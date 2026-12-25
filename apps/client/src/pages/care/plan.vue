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

/** 阶段奖励节点：与演示规则一致（第 7 天 +20 / 第 14 天 +40 / 第 21 天 +80） */
const milestones = [
  { day: 7, reward: 20, title: '建立习惯' },
  { day: 14, reward: 40, title: '记录体验' },
  { day: 21, reward: 80, title: '回顾调整' }
]

const stageTasks = [
  { day: '第 1-7 天', title: '第一阶段 · 建立日常护理习惯', desc: '按建议频率温和清洁，护发素只涂抹发中至发尾，记录头皮出油与发尾状态。' },
  { day: '第 8-14 天', title: '第二阶段 · 记录使用体验', desc: '记录洗后蓬松度、发尾顺滑度与头皮舒适度，观察是否需要调整清洁频率。' },
  { day: '第 15-21 天', title: '第三阶段 · 回顾与调整方案', desc: '回顾三周打卡记录，总结更适合自己的洗护方式，必要时重新检测。' }
]

const doneDays = computed(() => demo.value?.care_plan.completed_days ?? 0)
const progress = computed(() => demo.value?.care_plan.progress_percent ?? 0)

function milestoneState(day: number): 'done' | 'next' | 'todo' {
  if (doneDays.value >= day) return 'done'
  if (doneDays.value < day && doneDays.value >= day - 7) return 'next'
  return 'todo'
}
</script>

<template>
  <HbPage title="21 天养护计划" :back="true">
    <HbModeBanner text="演示数据 · 计划进度为演示快照" />
    <template v-if="appStore.isDemoMode && demo">
      <view class="pl-hero">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="pl-hero__day">第 {{ demo.care_plan.current_day }} / {{ demo.care_plan.total_days }} 天</text>
        </view>
        <text class="pl-hero__title">{{ demo.care_plan.title }}</text>
        <text class="pl-hero__sub">{{ demo.care_plan.subtitle }}</text>

        <!-- 横向进度条 + 里程碑标记 -->
        <view class="pl-track">
          <view class="pl-track__fill" :style="{ width: progress + '%' }" />
          <view
            v-for="node in milestones"
            :key="node.day"
            class="pl-track__node"
            :class="`pl-track__node--${milestoneState(node.day)}`"
            :style="{ left: `${(node.day / 21) * 100}%` }"
          >
            <view class="pl-track__dot" />
            <text class="pl-track__label">{{ node.day }} 天</text>
          </view>
        </view>

        <view class="pl-nodes">
          <view v-for="node in milestones" :key="node.day" class="pl-node" :class="`pl-node--${milestoneState(node.day)}`">
            <text class="pl-node__day">第 {{ node.day }} 天</text>
            <text class="pl-node__title">{{ node.title }}</text>
            <text class="pl-node__reward">+{{ node.reward }} 蜜豆</text>
            <text class="pl-node__state">{{ milestoneState(node.day) === 'done' ? '已解锁' : milestoneState(node.day) === 'next' ? '即将解锁' : '未达成' }}</text>
          </view>
        </view>

        <view class="pl-metrics">
          <view class="pl-metric">
            <text class="pl-metric__num">{{ demo.care_plan.streak_days }}</text>
            <text class="pl-metric__label">连续打卡</text>
          </view>
          <view class="pl-metric">
            <text class="pl-metric__num">{{ demo.care_plan.completed_days }}</text>
            <text class="pl-metric__label">累计完成</text>
          </view>
          <view class="pl-metric">
            <text class="pl-metric__num">{{ demo.care_plan.points_balance }}</text>
            <text class="pl-metric__label">蜜豆余额</text>
          </view>
        </view>
      </view>

      <!-- 今日任务 -->
      <HbCard class="hb-mt-4" variant="warm">
        <view class="hb-between">
          <text class="pl-block-title">今日任务</text>
          <HbTag variant="gold">+{{ demo.care_plan.today_task.points_reward }} 蜜豆</HbTag>
        </view>
        <text class="pl-task-title">{{ demo.care_plan.today_task.title }}</text>
        <text class="pl-task-desc">{{ demo.care_plan.today_task.description }}</text>
        <HbButton
          size="md"
          class="hb-mt-3"
          :variant="demo.care_plan.today_checked_in ? 'soft' : 'primary'"
          :disabled="demo.care_plan.today_checked_in"
          @click="go(ROUTES.checkin)"
        >
          {{ demo.care_plan.today_checked_in ? '今日已打卡（演示）' : '去打卡' }}
        </HbButton>
      </HbCard>

      <!-- 三个阶段 -->
      <view class="hb-mt-5">
        <text class="pl-block-title">三个阶段</text>
        <view class="pl-stages">
          <HbCard v-for="stage in stageTasks" :key="stage.day" padding="14px 16px">
            <view class="hb-row hb-gap-2">
              <HbTag variant="gray">{{ stage.day }}</HbTag>
              <text class="pl-stage-title">{{ stage.title }}</text>
            </view>
            <text class="pl-stage-desc">{{ stage.desc }}</text>
          </HbCard>
        </view>
      </view>

      <!-- 阶段奖励 -->
      <view class="hb-mt-5">
        <text class="pl-block-title">阶段奖励说明</text>
        <HbCard variant="honey" class="hb-mt-3" padding="14px 16px">
          <text class="pl-reward">{{ demo.care_plan.stage_rewards }}</text>
          <text class="pl-reward-note">同一用户同一天同一任务只能领取一次奖励；蜜豆默认不可提现，真实积分规则由后台配置。</text>
        </HbCard>
      </view>

      <view class="pl-actions">
        <HbButton variant="secondary" size="md" @click="go(ROUTES.calendar)">查看打卡日历</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.points)">我的蜜豆</HbButton>
        <HbButton variant="ghost" size="md" @click="goTab('report')">查看我的报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无养护计划"
          desc="完成真实发质检测并生成报告后，可根据报告生成 21 天养护计划。养护计划与积分系统尚未接入真实账户。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="pl-block-title">计划说明</text>
        <view class="pl-stages">
          <HbCard v-for="stage in stageTasks" :key="stage.day" variant="flat" padding="14px 16px">
            <text class="pl-stage-title">{{ stage.title }}</text>
            <text class="pl-stage-desc">{{ stage.desc }}</text>
          </HbCard>
        </view>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.pl-hero {
  border-radius: var(--hb-radius-lg);
  padding: 18px 16px;
  background: var(--hb-gradient-warm);
}

.pl-hero__day {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.pl-hero__title {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-2xl);
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.3;
}

.pl-hero__sub {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

/* ---------- 进度条 + 里程碑 ---------- */
.pl-track {
  position: relative;
  margin-top: 26px;
  height: 8px;
  border-radius: var(--hb-radius-pill);
  background: rgba(255, 255, 255, 0.8);
}

.pl-track__fill {
  height: 100%;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
}

.pl-track__node {
  position: absolute;
  top: -5px;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  align-items: center;
}

.pl-track__dot {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--hb-surface);
  border: 2px solid var(--hb-line);
}

.pl-track__node--done .pl-track__dot {
  background: var(--hb-primary);
  border-color: var(--hb-primary);
}

.pl-track__node--next .pl-track__dot {
  background: var(--hb-surface);
  border-color: var(--hb-primary);
}

.pl-track__label {
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
  white-space: nowrap;
}

.pl-track__node--done .pl-track__label {
  color: var(--hb-primary-dark);
  font-weight: 600;
}

/* 三个节点卡片 */
.pl-nodes {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 30px;
}

.pl-node {
  flex: 1;
  min-width: 0;
  padding: 9px 8px;
  border-radius: var(--hb-radius-md);
  background: rgba(255, 255, 255, 0.72);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.pl-node__day {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.pl-node__title {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-text);
}

.pl-node__reward {
  font-size: var(--hb-font-xs);
  color: var(--hb-gold-ink);
  font-weight: 600;
}

.pl-node__state {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.pl-node--done .pl-node__state {
  color: var(--hb-success);
  font-weight: 600;
}

.pl-node--next {
  background: var(--hb-surface);
  border: 1px solid var(--hb-primary);
}

.pl-node--next .pl-node__state {
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.pl-metrics {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 14px;
}

.pl-metric {
  flex: 1;
  padding: 9px 4px;
  border-radius: var(--hb-radius-md);
  background: rgba(255, 255, 255, 0.72);
  display: flex;
  flex-direction: column;
  align-items: center;
}

.pl-metric__num {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.pl-metric__label {
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.pl-block-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.pl-task-title {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-md);
  font-weight: 600;
  color: var(--hb-text);
}

.pl-task-desc {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.pl-stages {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pl-stage-title {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-text);
  flex: 1;
  min-width: 0;
}

.pl-stage-desc {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-xs);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.pl-reward {
  display: block;
  font-size: var(--hb-font-sm);
  line-height: 1.7;
  color: var(--hb-warning-ink);
  font-weight: 500;
}

.pl-reward-note {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-warning-ink);
}

.pl-actions {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
