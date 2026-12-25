<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()

onShow(() => {
  ensureSessionForMode()
})

const level = computed(() => userStore.user?.membership_level || 'normal')

const plans = computed(() => [
  {
    code: 'normal',
    name: '普通用户',
    price: '免费',
    desc: '注册即可使用基础能力',
    features: ['基础发质分析', '基础洗护建议', '商品推荐（基本范围）', '基础报告', '养护打卡'],
    current: level.value === 'normal'
  },
  {
    code: 'honey_member',
    name: '小蜜会员',
    price: '价格待后台配置',
    desc: '更深入的分析与养护体验',
    features: ['更多历史趋势分析', '个性化养护方案', '扩展商品对比', '深度成分解析', '更多 AI 顾问额度'],
    current: level.value === 'honey_member'
  },
  {
    code: 'annual_member',
    name: '年度会员',
    price: '价格待后台配置',
    desc: '全年陪伴式洗护管理',
    features: ['包含小蜜会员全部权益', '全年会员有效期', '年度发质回顾', '优先体验新功能'],
    current: level.value === 'annual_member'
  }
])

function explainUnavailable(plan: { name: string }) {
  uni.showToast({ title: `「${plan.name}」需后台配置价格并接入支付`, icon: 'none' })
}
</script>

<template>
  <HbPage title="会员中心" :back="true">
    <HbModeBanner text="演示数据 · 会员体系为演示，支付未接入" />

    <view class="mb-hero">
      <view class="hb-row hb-gap-2">
        <HbTag variant="gold">未接入支付</HbTag>
        <text class="mb-hero__level">当前等级：{{ plans.find((p) => p.current)?.name || '普通用户' }}</text>
      </view>
      <text class="mb-hero__title">把适合你的洗护，变成长期习惯</text>
      <text class="mb-hero__desc">
        会员价格、权益与有效期由后台统一配置。支付使用独立支付适配器，未配置渠道时不可开通，也不会仅凭前端页面发放权益。
      </text>
    </view>

    <view class="mb-plans">
      <view v-for="plan in plans" :key="plan.code" class="mb-plan" :class="{ 'mb-plan--current': plan.current }">
        <view class="mb-plan__head">
          <view class="hb-row hb-gap-2">
            <text class="mb-plan__name">{{ plan.name }}</text>
            <HbTag v-if="plan.current" variant="green">当前等级</HbTag>
          </view>
          <text class="mb-plan__price">{{ plan.price }}</text>
        </view>
        <text class="mb-plan__desc">{{ plan.desc }}</text>
        <view class="mb-plan__features">
          <view v-for="feature in plan.features" :key="feature" class="mb-plan__feature">
            <uni-icons type="checkmarkempty" size="13" color="#398F71" />
            <text class="mb-plan__feature-text">{{ feature }}</text>
          </view>
        </view>
        <HbButton
          v-if="!plan.current"
          variant="secondary"
          size="md"
          icon="locked"
          class="hb-mt-3"
          :disabled="true"
          :block="true"
          @click="explainUnavailable(plan)"
        >
          {{ plan.name }} · 支付未接入
        </HbButton>
        <HbButton
          v-else
          variant="soft"
          size="md"
          class="hb-mt-3"
          @click="go(appStore.isDemoMode ? ROUTES.coupons : ROUTES.profile)"
        >
          {{ appStore.isDemoMode ? '查看演示优惠券' : '查看我的资料' }}
        </HbButton>
      </view>
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      会员权益发放必须基于服务端支付回调校验与幂等处理；当前阶段仅展示会员体系说明，未开启真实支付，因此开通按钮为禁用态并注明「支付未接入」。
    </view>

    <view class="mb-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.coupons)">优惠券</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.points)">我的蜜豆</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.mb-hero {
  border-radius: var(--hb-radius-lg);
  padding: 18px 16px;
  background: var(--hb-gradient-honey);
}

.mb-hero__level {
  font-size: var(--hb-font-xs);
  color: var(--hb-warning-ink);
}

.mb-hero__title {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-xl);
  line-height: 1.4;
  font-weight: 700;
  color: var(--hb-warning-ink);
}

.mb-hero__desc {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-xs);
  line-height: 1.7;
  color: var(--hb-warning-ink);
}

.mb-plans {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mb-plan {
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 16px;
  border: 1px solid transparent;
}

.mb-plan--current {
  border-color: var(--hb-primary);
}

.mb-plan__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.mb-plan__name {
  font-size: var(--hb-font-lg);
  font-weight: 700;
  color: var(--hb-text);
}

.mb-plan__price {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-primary-dark);
  flex-shrink: 0;
}

.mb-plan__desc {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.mb-plan__features {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.mb-plan__feature {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.mb-plan__feature-text {
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
}

.mb-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
