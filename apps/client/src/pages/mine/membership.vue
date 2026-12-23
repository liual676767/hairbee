<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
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

function subscribe(plan: { name: string }) {
  uni.showModal({
    title: '支付渠道暂不可用',
    content: `「${plan.name}」的会员套餐价格、有效期与权益需由后台配置，并接入支付适配器后才能开通。当前不会创建订单或伪造支付成功。`,
    showCancel: false,
    confirmText: '我知道了'
  })
}
</script>

<template>
  <HbPage title="会员中心" :back="true">
    <view class="member-hero">
      <view class="hb-row hb-gap-2">
        <HbTag variant="gold">{{ appStore.isDemoMode ? '演示数据' : '会员体系' }}</HbTag>
        <text class="hb-muted">当前等级：{{ plans.find((p) => p.current)?.name || '普通用户' }}</text>
      </view>
      <text class="member-hero__title">把适合你的洗护，变成长期习惯</text>
      <text class="member-hero__desc">会员价格、权益与有效期由后台统一配置。支付功能使用独立支付适配器，未配置渠道时不可开通，也不会仅凭前端页面发放权益。</text>
    </view>

    <view class="plan-list">
      <HbCard v-for="plan in plans" :key="plan.code" padding="16px" :class="{ 'plan-card--current': plan.current }">
        <view class="hb-between">
          <view class="hb-row hb-gap-2">
            <text class="plan-name">{{ plan.name }}</text>
            <HbTag v-if="plan.current" variant="green">当前等级</HbTag>
          </view>
          <text class="plan-price">{{ plan.price }}</text>
        </view>
        <text class="plan-desc">{{ plan.desc }}</text>
        <view class="plan-features">
          <view v-for="feature in plan.features" :key="feature" class="plan-feature">
            <uni-icons type="checkmarkempty" size="14" color="#398F71" />
            <text class="plan-feature__text">{{ feature }}</text>
          </view>
        </view>
        <HbButton
          v-if="!plan.current"
          variant="primary"
          size="md"
          class="hb-mt-3"
          @click="subscribe(plan)"
        >
          开通 {{ plan.name }}（支付未接入）
        </HbButton>
        <HbButton v-else variant="soft" size="md" class="hb-mt-3" @click="go(appStore.isDemoMode ? ROUTES.coupons : ROUTES.profile)">
          {{ appStore.isDemoMode ? '查看演示优惠券' : '查看我的资料' }}
        </HbButton>
      </HbCard>
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      会员权益发放必须基于服务端支付回调校验与幂等处理；当前阶段仅展示会员体系说明，未开启真实支付。{{ appStore.isDemoMode ? '（演示模式）' : '' }}
    </view>

    <view class="member-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.coupons)">优惠券</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.points)">我的蜜豆</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.member-hero {
  border-radius: 22px;
  padding: 18px 16px;
  background: linear-gradient(150deg, #fff7e3 0%, #fdecc8 100%);
}

.member-hero__title {
  display: block;
  margin-top: 10px;
  font-size: 21px;
  line-height: 1.45;
  font-weight: 700;
  color: #5f3d00;
}

.member-hero__desc {
  display: block;
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.7;
  color: #7c5206;
}

.plan-list {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.plan-card--current {
  border: 1.5px solid var(--hb-primary);
}

.plan-name {
  font-size: 17px;
  font-weight: 700;
  color: var(--hb-text);
}

.plan-price {
  font-size: 13px;
  font-weight: 600;
  color: var(--hb-primary-dark);
  flex-shrink: 0;
}

.plan-desc {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--hb-text-3);
}

.plan-features {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.plan-feature {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.plan-feature__text {
  font-size: 13px;
  color: var(--hb-text-2);
}

.member-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
