<script setup lang="ts">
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

onShow(() => {
  ensureSessionForMode()
})

const demoCoupons = [
  { id: 'demo-c1', name: '新人洗护体验券', amount: '¥5', threshold: '满 50 元可用', scope: '演示商品通用', expire: '有效期至 2026-12-31', status: '可使用' },
  { id: 'demo-c2', name: '满减优惠券', amount: '¥10', threshold: '满 100 元可用', scope: '演示商品通用', expire: '有效期至 2026-12-31', status: '可使用' }
]

function useCoupon() {
  uni.showToast({ title: '演示优惠券不可真实核销', icon: 'none' })
}
</script>

<template>
  <HbPage title="优惠券" :back="true">
    <HbModeBanner text="演示数据 · 演示券不可真实核销，亦不会生成订单" />

    <template v-if="appStore.isDemoMode">
      <view class="cp-head">
        <text class="cp-head__count">可用演示券 {{ demoCoupons.length }} 张</text>
        <HbTag variant="gold">演示数据</HbTag>
      </view>

      <view class="cp-list">
        <view v-for="coupon in demoCoupons" :key="coupon.id" class="cp-card">
          <view class="cp-card__left">
            <text class="cp-card__amount">{{ coupon.amount }}</text>
            <text class="cp-card__threshold">{{ coupon.threshold }}</text>
          </view>
          <view class="cp-card__divider" />
          <view class="cp-card__right">
            <text class="cp-card__name">{{ coupon.name }}</text>
            <text class="cp-card__desc">{{ coupon.scope }} · {{ coupon.expire }}</text>
            <view class="cp-card__foot">
              <HbTag variant="gray">{{ coupon.status }}</HbTag>
              <text class="cp-card__use" @click="useCoupon">去使用 ›</text>
            </view>
          </view>
        </view>
      </view>

      <view class="hb-notice hb-notice--muted hb-mt-4">
        优惠券、订单与支付能力需在会员与商业化模块上线后启用；当前未接入支付渠道，不会生成真实订单。
      </view>

      <view class="hb-mt-4">
        <HbButton variant="ghost" size="md" @click="go(ROUTES.membership)">查看会员权益</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          :title="userStore.isLoggedIn ? '暂无可用优惠券' : '登录后查看优惠券'"
          :desc="userStore.isLoggedIn ? '优惠券与活动能力需接后端后启用，当前不会展示虚构券码。' : '优惠券与账号绑定保存。'"
          :action-text="userStore.isLoggedIn ? '查看会员中心' : '去登录'"
          @action="userStore.isLoggedIn ? go(ROUTES.membership) : go(ROUTES.login)"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.cp-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-top: 4px;
}

.cp-head__count {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.cp-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cp-card {
  display: flex;
  flex-direction: row;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  overflow: hidden;
  box-shadow: var(--hb-shadow-card);
}

.cp-card__left {
  width: 104px;
  background: var(--hb-gradient-warm);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 16px 6px;
  flex-shrink: 0;
}

.cp-card__amount {
  font-size: var(--hb-font-2xl);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.cp-card__threshold {
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
  text-align: center;
}

.cp-card__divider {
  width: 1px;
  border-left: 1px dashed var(--hb-line);
  margin: 10px 0;
}

.cp-card__right {
  flex: 1;
  padding: 14px;
  min-width: 0;
}

.cp-card__name {
  display: block;
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
}

.cp-card__desc {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  line-height: 1.5;
  color: var(--hb-text-2);
}

.cp-card__foot {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
}

.cp-card__use {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-primary-dark);
}
</style>
