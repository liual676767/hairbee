<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbProductCard from '@/components/HbProductCard.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import type { DemoRecommendation } from '@/types'

const appStore = useAppStore()
const userStore = useUserStore()
const favIds = ref<string[]>([])
const compareIds = ref<string[]>([])

onShow(() => {
  favIds.value = getStorage<string[]>(STORAGE_KEYS.demoFavorites, [])
  compareIds.value = getStorage<string[]>(STORAGE_KEYS.compareIds, [])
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

function addCompare(rank: number) {
  const id = `demo-${rank}`
  if (compareIds.value.includes(id)) {
    go(ROUTES.compare)
    return
  }
  if (compareIds.value.length >= 3) {
    uni.showToast({ title: '最多同时对比 3 款商品', icon: 'none' })
    return
  }
  compareIds.value = [...compareIds.value, id]
  setStorage(STORAGE_KEYS.compareIds, compareIds.value)
  uni.showToast({ title: '已加入对比', icon: 'none' })
}
</script>

<template>
  <HbPage title="我的收藏" :back="true">
    <template v-if="appStore.isDemoMode">
      <HbModeBanner text="演示数据 · 收藏只保存在本机，不写入正式收藏表" />

      <template v-if="demoItems.length">
        <view class="fav-head">
          <text class="fav-head__count">共 {{ demoItems.length }} 款演示收藏</text>
          <text class="fav-head__link" @click="go(ROUTES.compare)">去对比（{{ compareIds.length }}/3）›</text>
        </view>
        <view class="fav-list">
          <HbProductCard
            v-for="item in demoItems"
            :key="item.rank"
            :product="{
              id: `demo-${item.rank}`,
              name: item.name,
              brand: item.brand,
              price: item.price_cents / 100,
              capacity: item.spec,
              palette: item.rank === 1 ? 'blush' : item.rank === 2 ? 'sage' : 'honey'
            }"
            :fit-score="item.match_score"
            :fit-reason="item.reason"
            fit-caption="演示匹配分 · 规则推导"
            :favorite="true"
            :effects="item.match_basis.slice(0, 2)"
            layout="list"
            @click="openDetail(item.rank)"
            @toggle-favorite="removeDemo(`demo-${item.rank}`)"
            @compare="addCompare(item.rank)"
          />
        </view>
      </template>
      <HbCard v-else class="hb-mt-4">
        <HbEmpty
          title="还没有收藏演示商品"
          desc="在演示商品详情页或推荐页点击收藏，即可在这里看到本机演示收藏。"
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
      <view class="hb-mt-4">
        <HbButton variant="ghost" size="md" @click="go(ROUTES.compare)">商品对比</HbButton>
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>


.fav-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 12px;
}

.fav-head__count {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.fav-head__link {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.fav-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
