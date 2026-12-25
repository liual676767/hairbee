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
  { title: '每日打卡奖励', desc: '演示数据 · 第 4 天温和清洁打卡', amount: 5, time: '2026-12-20 20:35' },
  { title: '连续 7 天阶段奖励', desc: '演示数据 · 阶段奖励示例', amount: 20, time: '2026-12-20 20:35' },
  { title: '新手体验奖励', desc: '演示数据 · 首次完成演示档案', amount: 95, time: '2026-12-19 10:02' }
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
    <HbModeBanner text="演示数据 · 蜜豆余额与流水均为演示内容" />

    <template v-if="appStore.isDemoMode && demo">
      <view class="pt-hero">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="pt-hero__no">{{ userStore.user?.user_no || 'HXDEMO0001' }}</text>
        </view>
        <text class="pt-hero__num">{{ demo.care_plan.points_balance }}</text>
        <text class="pt-hero__label">当前蜜豆余额（演示）</text>
        <view class="pt-hero__actions">
          <HbButton variant="gold" size="md" :block="false" @click="go(ROUTES.checkin)">去打卡赚蜜豆</HbButton>
        </view>
      </view>

      <view class="hb-mt-5">
        <view class="hb-between">
          <text class="pt-title">积分流水</text>
          <HbTag variant="gold">演示数据</HbTag>
        </view>
        <view class="pt-rows">
          <view v-for="item in demoTransactions" :key="item.title" class="pt-row">
            <view class="pt-row__main">
              <text class="pt-row__title">{{ item.title }}</text>
              <text class="pt-row__desc">{{ item.desc }}</text>
              <text class="pt-row__time">{{ item.time }}</text>
            </view>
            <text class="pt-row__amount">+{{ item.amount }}</text>
          </view>
        </view>
      </view>

      <view class="hb-mt-5">
        <text class="pt-title">蜜豆规则</text>
        <view class="pt-rules">
          <view v-for="(rule, index) in rules" :key="index" class="pt-rule">
            <text class="pt-rule__num">{{ String(index + 1).padStart(2, '0') }}</text>
            <text class="pt-rule__text">{{ rule }}</text>
          </view>
        </view>
        <text class="pt-rule-note">真实蜜豆账户、积分流水表与唯一约束防重复发放需接入后端后启用；当前展示为演示数值。</text>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          :title="userStore.isLoggedIn ? '蜜豆账户尚未接入' : '登录后查看蜜豆'"
          :desc="userStore.isLoggedIn ? '积分账户与流水需随养护打卡一并接入后端，当前不会展示虚构余额。' : '登录后同步养护打卡与蜜豆记录。'"
          :action-text="userStore.isLoggedIn ? '去了解养护计划' : '去登录'"
          @action="userStore.isLoggedIn ? go(ROUTES.carePlan) : go(ROUTES.login)"
        />
      </HbCard>
      <view class="hb-mt-4">
        <text class="pt-title">蜜豆规则说明</text>
        <view class="pt-rules">
          <view v-for="(rule, index) in rules" :key="index" class="pt-rule">
            <text class="pt-rule__num">{{ String(index + 1).padStart(2, '0') }}</text>
            <text class="pt-rule__text">{{ rule }}</text>
          </view>
        </view>
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.pt-hero {
  border-radius: var(--hb-radius-lg);
  padding: 18px 16px;
  background: var(--hb-gradient-honey);
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.pt-hero__no {
  font-size: var(--hb-font-xs);
  color: var(--hb-warning-ink);
}

.pt-hero__num {
  margin-top: 12px;
  font-size: 46px;
  font-weight: 700;
  color: var(--hb-warning-ink);
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.pt-hero__label {
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  color: var(--hb-warning-ink);
}

.pt-hero__actions {
  margin-top: 14px;
}

.pt-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.pt-rows {
  margin-top: 10px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 2px 14px;
}

.pt-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid var(--hb-line);
}

.pt-row:last-child {
  border-bottom: none;
}

.pt-row__main {
  flex: 1;
  min-width: 0;
}

.pt-row__title {
  display: block;
  font-size: var(--hb-font-base);
  font-weight: 500;
  color: var(--hb-text);
}

.pt-row__desc {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.pt-row__time {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.pt-row__amount {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-primary-dark);
  flex-shrink: 0;
}

.pt-rules {
  margin-top: 10px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 4px 14px;
}

.pt-rule {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid var(--hb-line);
}

.pt-rule:last-child {
  border-bottom: none;
}

.pt-rule__num {
  font-size: var(--hb-font-xs);
  font-weight: 700;
  color: var(--hb-gold-ink);
  line-height: 19px;
  flex-shrink: 0;
}

.pt-rule__text {
  flex: 1;
  font-size: var(--hb-font-sm);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.pt-rule-note {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-3);
}
</style>
