<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import type { DemoRecommendation } from '@/types'

const appStore = useAppStore()
const userStore = useUserStore()
const favIds = ref<string[]>([])

onShow(() => {
  favIds.value = getStorage<string[]>(STORAGE_KEYS.demoFavorites, [])
  if (appStore.isDemoMode) appStore.loadDemoOverview().catch(() => null)
})

const demoItems = computed<DemoRecommendation[]>(() => {
  if (!appStore.isDemoMode || !appStore.demoOverview) return []
  return appStore.demoOverview.recommendations.filter((item) => favIds.value.includes(`demo-${item.rank}`))
})

function removeDemo(id: string) {
  favIds.value = favIds.value.filter((item) => item !== id)
  setStorage(STORAGE_KEYS.demoFavorites, favIds.value)
  uni.showToast({ title: '已取消演示收藏', icon: 'none' })
}

function openDetail(rank: number) {
  go(`${ROUTES.productDetail}?id=demo-${rank}`)
}
</script>

<template>
  <HbPage title="我的收藏" :back="true">
    <template v-if="appStore.isDemoMode">
      <view class="hb-notice hb-notice--info">
        演示数据：演示收藏保存在本机存储中，不写入正式收藏表。
      </view>

      <template v-if="demoItems.length">
        <view class="fav-list">
          <HbCard v-for="item in demoItems" :key="item.rank" padding="12px" class="hb-press">
            <view class="fav-row" @click="openDetail(item.rank)">
              <view class="fav-visual">
                <view class="fav-bottle"><view class="fav-bottle__cap" /><view class="fav-bottle__body">{{ item.brand.slice(-1) }}</view></view>
              </view>
              <view class="hb-flex-1">
                <view class="hb-row hb-gap-2">
                  <text class="fav-brand">{{ item.brand }}</text>
                  <HbTag variant="gold">演示商品</HbTag>
                </view>
                <text class="fav-name">{{ item.name }}</text>
                <view class="hb-row hb-gap-2">
                  <text class="fav-price">{{ formatPrice(item.price_cents) }}</text>
                  <text class="hb-muted">{{ item.spec }}</text>
                </view>
                <text class="fav-reason">{{ item.reason }}</text>
              </view>
            </view>
            <view class="fav-actions">
              <HbButton variant="soft" size="sm" :block="false" @click="openDetail(item.rank)">查看详情</HbButton>
              <HbButton variant="ghost" size="sm" :block="false" @click="removeDemo(`demo-${item.rank}`)">取消收藏</HbButton>
            </view>
          </HbCard>
        </view>
      </template>
      <HbCard v-else class="hb-mt-4">
        <HbEmpty
          title="还没有收藏演示商品"
          desc="在演示商品详情页点击“收藏”，即可在这里看到本机演示收藏。"
          action-text="去看看推荐"
          @action="go('/pages/recommend/index')"
        />
      </HbCard>
    </template>

    <template v-else>
      <HbCard v-if="userStore.isLoggedIn" class="hb-mt-3">
        <HbEmpty
          title="收藏功能即将接入"
          desc="真实收藏数据将在商品库与收藏接口上线后持久化到账号，支持跨设备同步。当前不会伪造收藏记录。"
          action-text="去推荐页"
          @action="go('/pages/recommend/index')"
        />
      </HbCard>
      <HbCard v-else class="hb-mt-3">
        <HbEmpty title="登录后查看收藏" desc="收藏与账号绑定保存。" action-text="去登录" @action="go(ROUTES.login)" />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.fav-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.fav-row {
  display: flex;
  flex-direction: row;
  gap: 12px;
}

.fav-visual {
  width: 78px;
  border-radius: 14px;
  background: linear-gradient(165deg, #fff6ef 0%, #ffeef0 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.fav-bottle {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.fav-bottle__cap {
  width: 20px;
  height: 8px;
  border-radius: 4px 4px 2px 2px;
  background: #c84262;
}

.fav-bottle__body {
  width: 40px;
  height: 58px;
  border-radius: 9px 9px 12px 12px;
  background: linear-gradient(180deg, #ef627d 0%, #f59b82 100%);
  color: #fff;
  font-size: 18px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.fav-brand {
  font-size: 11px;
  color: var(--hb-text-3);
}

.fav-name {
  display: block;
  margin: 2px 0 4px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.fav-price {
  font-size: 16px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}

.fav-reason {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.fav-actions {
  display: flex;
  flex-direction: row;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 10px;
}
</style>
