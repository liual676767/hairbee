<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const demoTransactions = [
  { title: '每日打卡奖励', desc: '演示数据 · 第 4 天温和清洁打卡', amount: 5, time: '2026-12-20 20:35', type: 'income' },
  { title: '连续 7 天阶段奖励', desc: '演示数据 · 阶段奖励示例', amount: 20, time: '2026-12-20 20:35', type: 'income' },
  { title: '新手体验奖励', desc: '演示数据 · 首次完成演示档案', amount: 95, time: '2026-12-19 10:02', type: 'income' }
]

const rules = [
  '完成每日打卡获得 5 蜜豆（演示规则）',
  '连续完成 7 天额外获得 20 蜜豆',
  '连续完成 14 天额外获得 40 蜜豆',
  '连续完成 21 天额外获得 80 蜜豆',
  '同一用户同一天同一任务只能领取一次奖励',
  '蜜豆默认不可提现，真实兑换权益需由后台配置'
]
</script>

<template>
  <HbPage title="我的蜜豆" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="points-hero">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="hb-muted">演示账户 · {{ userStore.user?.user_no || 'HXDEMO0001' }}</text>
        </view>
        <text class="points-hero__num">{{ demo.care_plan.points_balance }}</text>
        <text class="points-hero__label">当前蜜豆余额（演示）</text>
        <view class="points-hero__actions">
          <HbButton variant="gold" size="md" :block="false" @click="go(ROUTES.checkin)">去打卡赚蜜豆</HbButton>
        </view>
      </view>

      <view class="hb-mt-5">
        <text class="hb-card-title">积分流水（演示数据）</text>
        <HbCard class="hb-mt-3" padding="4px 16px">
          <view v-for="item in demoTransactions" :key="item.title" class="tx-row">
            <view class="hb-flex-1">
              <text class="tx-title">{{ item.title }}</text>
              <text class="tx-desc">{{ item.desc }}</text>
              <text class="tx-time">{{ item.time }}</text>
            </view>
            <text class="tx-amount">+{{ item.amount }}</text>
          </view>
        </HbCard>
      </view>

      <view class="hb-mt-5">
        <text class="hb-card-title">蜜豆规则（演示规则，可由后台调整）</text>
        <HbCard class="hb-mt-3" padding="14px 16px">
          <view v-for="(rule, index) in rules" :key="index" class="rule-row">
            <view class="rule-dot" />
            <text class="rule-text">{{ rule }}</text>
          </view>
        </HbCard>
      </view>

      <view class="hb-notice hb-notice--muted hb-mt-4">
        真实蜜豆账户、积分流水表与唯一约束防重复发放将在第四阶段接入；当前展示为演示数值。
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          :title="userStore.isLoggedIn ? '蜜豆账户尚未接入' : '登录后查看蜜豆'"
          :desc="userStore.isLoggedIn ? '积分账户与流水将在第四阶段配合养护打卡上线，当前不会展示虚构余额。' : '登录后同步养护打卡与蜜豆记录。'"
          :action-text="userStore.isLoggedIn ? '去了解养护计划' : '去登录'"
          @action="userStore.isLoggedIn ? go(ROUTES.carePlan) : go(ROUTES.login)"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">蜜豆规则说明</text>
        <view v-for="(rule, index) in rules" :key="index" class="rule-row">
          <view class="rule-dot" />
          <text class="rule-text">{{ rule }}</text>
        </view>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.points-hero {
  border-radius: 22px;
  padding: 18px 16px;
  background: linear-gradient(150deg, #fff7e3 0%, #fdecc8 100%);
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.points-hero__num {
  margin-top: 12px;
  font-size: 46px;
  font-weight: 700;
  color: #7a4e00;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.points-hero__label {
  margin-top: 4px;
  font-size: 12px;
  color: #8a6a2c;
}

.points-hero__actions {
  margin-top: 14px;
}

.tx-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 13px 0;
  border-bottom: 1px solid var(--hb-line);
}

.tx-row:last-child {
  border-bottom: none;
}

.tx-title {
  display: block;
  font-size: 14px;
  font-weight: 500;
  color: var(--hb-text);
}

.tx-desc {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-2);
}

.tx-time {
  display: block;
  margin-top: 2px;
  font-size: 10px;
  color: var(--hb-text-3);
}

.tx-amount {
  font-size: 19px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  flex-shrink: 0;
}

.rule-row {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 5px 0;
}

.rule-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--hb-accent);
  margin-top: 7px;
  flex-shrink: 0;
}

.rule-text {
  flex: 1;
  font-size: 13px;
  line-height: 1.6;
  color: var(--hb-text-2);
}
</style>
