<script setup lang="ts">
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

onShow(() => {
  ensureSessionForMode()
})

const demoCoupons = [
  { id: 'demo-c1', name: '新人洗护体验券', amount: '¥5', threshold: '满 50 元可用', scope: '演示商品通用（演示券）', expire: '有效期至 2026-12-31（演示）', status: '可使用' },
  { id: 'demo-c2', name: '满减优惠券', amount: '¥10', threshold: '满 100 元可用', scope: '演示商品通用（演示券）', expire: '有效期至 2026-12-31（演示）', status: '可使用' }
]

function useCoupon() {
  uni.showModal({
    title: '演示优惠券不可真实核销',
    content: '优惠券、订单与支付能力将在会员与商业化模块上线后启用；当前未接入支付渠道，不会生成真实订单。',
    showCancel: false,
    confirmText: '我知道了'
  })
}
</script>

<template>
  <HbPage title="优惠券" :back="true">
    <template v-if="appStore.isDemoMode">
      <view class="hb-notice hb-notice--info">
        演示数据：以下优惠券为演示内容，不可真实核销。
      </view>
      <view class="coupon-list">
        <view v-for="coupon in demoCoupons" :key="coupon.id" class="coupon">
          <view class="coupon__left">
            <text class="coupon__amount">{{ coupon.amount }}</text>
            <text class="coupon__threshold">{{ coupon.threshold }}</text>
          </view>
          <view class="coupon__divider" />
          <view class="coupon__right">
            <view class="hb-row hb-gap-2">
              <text class="coupon__name">{{ coupon.name }}</text>
              <HbTag variant="gold">演示</HbTag>
            </view>
            <text class="coupon__desc">{{ coupon.scope }}</text>
            <text class="coupon__desc">{{ coupon.expire }}</text>
            <HbButton variant="soft" size="sm" :block="false" class="coupon__btn" @click="useCoupon">去使用</HbButton>
          </view>
        </view>
      </view>
      <HbButton variant="ghost" size="md" class="hb-mt-4" @click="go(ROUTES.membership)">查看会员权益</HbButton>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          :title="userStore.isLoggedIn ? '暂无可用优惠券' : '登录后查看优惠券'"
          :desc="userStore.isLoggedIn ? '优惠券与活动能力将在会员与商业化模块上线后接入，当前不会展示虚构券码。' : '优惠券与账号绑定保存。'"
          :action-text="userStore.isLoggedIn ? '查看会员中心' : '去登录'"
          @action="userStore.isLoggedIn ? go(ROUTES.membership) : go(ROUTES.login)"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.coupon-list {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.coupon {
  display: flex;
  flex-direction: row;
  background: #fff;
  border-radius: 18px;
  overflow: hidden;
  box-shadow: var(--hb-shadow-card);
  position: relative;
}

.coupon__left {
  width: 104px;
  background: linear-gradient(160deg, #ffe9ec 0%, #ffd9cb 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 16px 6px;
  flex-shrink: 0;
}

.coupon__amount {
  font-size: 28px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.coupon__threshold {
  margin-top: 4px;
  font-size: 11px;
  color: #8a5a52;
  text-align: center;
}

.coupon__divider {
  width: 1px;
  border-left: 1px dashed #eadcd5;
  margin: 10px 0;
}

.coupon__right {
  flex: 1;
  padding: 14px;
  min-width: 0;
}

.coupon__name {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.coupon__desc {
  display: block;
  margin-top: 4px;
  font-size: 11px;
  color: var(--hb-text-2);
  line-height: 1.5;
}

.coupon__btn {
  margin-top: 10px;
}
</style>
