<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import HbSearchBar from '@/components/HbSearchBar.vue'
import HbProductCard from '@/components/HbProductCard.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import type { DemoRecommendation } from '@/types'

const appStore = useAppStore()
const keyword = ref('')
const submitted = ref('')
const history = ref<string[]>(getStorage<string[]>(STORAGE_KEYS.searchHistory, []))
const favorites = ref<string[]>([])
const compareIds = ref<string[]>([])
const demo = computed(() => appStore.demoOverview)

const hotWords = ['控油', '温和', '无香', '烫染', '平价', '保湿']

onLoad((query) => {
  if (query?.keyword) keyword.value = decodeURIComponent(String(query.keyword))
})

onShow(() => {
  favorites.value = getStorage<string[]>(STORAGE_KEYS.demoFavorites, [])
  compareIds.value = getStorage<string[]>(STORAGE_KEYS.compareIds, [])
  if (appStore.isDemoMode) appStore.loadDemoOverview().catch(() => null)
})

const results = computed<DemoRecommendation[]>(() => {
  const kw = submitted.value.trim().toLowerCase()
  if (!kw || !demo.value) return []
  return demo.value.recommendations.filter((item) => {
    const text = [item.brand, item.name, item.reason, item.spec, ...item.match_basis].join(' ').toLowerCase()
    return text.includes(kw)
  })
})

function saveHistory(kw: string) {
  history.value = [kw, ...history.value.filter((item) => item !== kw)].slice(0, 8)
  setStorage(STORAGE_KEYS.searchHistory, history.value)
}

function clearHistory() {
  history.value = []
  setStorage(STORAGE_KEYS.searchHistory, [])
}

function runSearch(word?: string) {
  if (word !== undefined) keyword.value = word
  const kw = keyword.value.trim()
  if (!kw) {
    uni.showToast({ title: '请输入要搜索的商品或成分关键词', icon: 'none' })
    return
  }
  submitted.value = kw
  saveHistory(kw)
}

function openProduct(rank: number) {
  go(`${ROUTES.productDetail}?id=demo-${rank}`)
}

function toggleFavorite(rank: number) {
  const id = `demo-${rank}`
  favorites.value = favorites.value.includes(id) ? favorites.value.filter((row) => row !== id) : [...favorites.value, id]
  setStorage(STORAGE_KEYS.demoFavorites, favorites.value)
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
  <HbPage title="商品搜索" :back="true">
    <HbModeBanner text="演示数据 · 搜索仅在这 3 条演示商品中进行" />

    <view class="se-bar">
      <view class="se-bar__field">
        <HbSearchBar v-model="keyword" placeholder="搜索品牌、需求或规格" show-action action-text="搜索" @search="runSearch" />
      </view>
    </view>

    <view class="se-block">
      <text class="se-label">热门搜索</text>
      <view class="se-chips">
        <HbChip v-for="word in hotWords" :key="word" :label="word" size="sm" @click="runSearch(word)" />
      </view>
    </view>

    <view v-if="history.length" class="se-block">
      <view class="hb-between">
        <text class="se-label">搜索历史</text>
        <text class="se-clear" @click="clearHistory">清空</text>
      </view>
      <view class="se-chips">
        <HbChip v-for="word in history" :key="word" :label="word" size="sm" @click="runSearch(word)" />
      </view>
    </view>

    <view v-if="submitted" class="se-block">
      <view class="hb-between">
        <text class="se-label">搜索结果</text>
        <HbTag v-if="appStore.isDemoMode" variant="gold">演示数据</HbTag>
      </view>
      <text class="se-summary">「{{ submitted }}」共匹配 {{ results.length }} 款演示商品</text>

      <view v-if="results.length" class="se-list">
        <HbProductCard
          v-for="item in results"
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
          :favorite="favorites.includes(`demo-${item.rank}`)"
          :effects="item.match_basis.slice(0, 2)"
          layout="list"
          @click="openProduct(item.rank)"
          @toggle-favorite="toggleFavorite(item.rank)"
          @compare="addCompare(item.rank)"
        />
      </view>

      <HbCard v-else class="hb-mt-3">
        <HbEmpty
          compact
          title="演示商品中没有匹配结果"
          desc="演示商品只有 3 款，可尝试搜索「控油」「温和」「蓬松」「保湿」或品牌名。"
          action-text="查看全部演示商品"
          @action="go('/pages/recommend/index')"
        />
      </HbCard>
    </view>

    <view v-if="!submitted" class="hb-notice hb-notice--muted hb-mt-4">
      {{ appStore.isDemoMode ? '演示模式：搜索只在 3 条演示商品中进行，结果均标注「演示数据」。' : '正式模式：商品库接入前不会返回虚构商品。' }}
    </view>

    <view class="se-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.ingredients)">去成分百科搜索</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.se-bar {
  margin-top: 2px;
}

.se-block {
  margin-top: 16px;
}

.se-label {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-text-2);
}

.se-clear {
  font-size: var(--hb-font-xs);
  color: var(--hb-primary-dark);
}

.se-chips {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.se-summary {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.se-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.se-links {
  margin-top: 18px;
}
</style>
