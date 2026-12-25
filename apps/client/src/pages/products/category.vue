<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import HbProductCard from '@/components/HbProductCard.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import type { DemoRecommendation } from '@/types'

const appStore = useAppStore()
const categoryName = ref('全部商品')
const favorites = ref<string[]>([])
const compareIds = ref<string[]>([])

const categories = ['全部商品', '控油清洁', '保湿柔顺', '温和洗护', '去屑洗护', '蓬松丰盈', '烫染护理', '无香偏好', '平价精选']

const descriptions: Record<string, string> = {
  全部商品: '按洗护需求浏览演示商品；真实商品库接入后这里会展示经审核的在售商品。',
  控油清洁: '适合头皮偏油、发根容易贴伏的人群，重点关注温和而有效的清洁力。',
  保湿柔顺: '适合发丝干燥、毛躁打结的人群，重点关注发丝保湿与顺滑感。',
  温和洗护: '适合头皮容易不适或日常维稳护理，关注温和表活与简洁配方。',
  去屑洗护: '适合有头屑困扰的人群；如头屑持续或伴随明显不适，建议寻求专业帮助。',
  蓬松丰盈: '适合发根扁塌、细软发质，关注轻盈配方与发根支撑感。',
  烫染护理: '适合烫染后发丝干枯毛躁，关注发丝修护与色彩护理需求。',
  无香偏好: '适合明确偏好无香或对香精敏感的人群，推荐时会排除含香精产品。',
  平价精选: '适合预算有限的学生党与日常高频洗护人群。'
}

const categoryKeywords: Record<string, string[]> = {
  控油清洁: ['控油', '清洁'],
  保湿柔顺: ['保湿', '柔顺', '修护'],
  温和洗护: ['温和'],
  去屑洗护: ['去屑'],
  蓬松丰盈: ['蓬松', '扁塌', '贴伏'],
  烫染护理: ['烫染'],
  无香偏好: ['无香', '香精'],
  平价精选: ['平价', '预算']
}

const demo = computed(() => appStore.demoOverview)
const desc = computed(() => descriptions[categoryName.value] || '按洗护需求浏览商品。')

onLoad((query) => {
  if (query?.name) {
    const name = decodeURIComponent(String(query.name))
    categoryName.value = categories.includes(name) ? name : '全部商品'
  }
  favorites.value = getStorage<string[]>(STORAGE_KEYS.demoFavorites, [])
  compareIds.value = getStorage<string[]>(STORAGE_KEYS.compareIds, [])
  if (appStore.isDemoMode) appStore.loadDemoOverview().catch(() => null)
})

const items = computed<DemoRecommendation[]>(() => {
  if (!demo.value) return []
  const keywords = categoryKeywords[categoryName.value]
  if (!keywords) return demo.value.recommendations
  return demo.value.recommendations.filter((item) => {
    const text = [item.name, item.reason, ...item.match_basis].join(' ')
    return keywords.some((word) => text.includes(word))
  })
})

function switchCategory(name: string) {
  categoryName.value = name
}

function openDemoProduct(rank: number) {
  go(`${ROUTES.productDetail}?id=demo-${rank}`)
}

function toggleFavorite(rank: number) {
  const id = `demo-${rank}`
  favorites.value = favorites.value.includes(id)
    ? favorites.value.filter((row) => row !== id)
    : [...favorites.value, id]
  setStorage(STORAGE_KEYS.demoFavorites, favorites.value)
  uni.showToast({ title: favorites.value.includes(id) ? '已加入演示收藏' : '已取消演示收藏', icon: 'none' })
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
  <HbPage :title="categoryName" :back="true">
    <HbModeBanner text="演示数据 · 分类筛选作用在 3 条演示商品上" />

    <scroll-view class="cat-chips" scroll-x :show-scrollbar="false">
      <view class="cat-chips__inner">
        <HbChip
          v-for="name in categories"
          :key="name"
          :label="name"
          size="sm"
          :active="name === categoryName"
          @click="switchCategory(name)"
        />
      </view>
    </scroll-view>

    <view class="cat-desc">
      <text class="cat-desc__text">{{ desc }}</text>
    </view>

    <view class="cat-search">
      <HbButton variant="ghost" size="md" icon="search" @click="go(`${ROUTES.search}?keyword=${encodeURIComponent(categoryName)}`)">
        在「{{ categoryName }}」中搜索
      </HbButton>
    </view>

    <view class="hb-mt-4">
      <view class="hb-between">
        <text class="cat-title">{{ categoryName }}</text>
        <text class="cat-count">共 {{ items.length }} 款演示商品</text>
      </view>

      <template v-if="appStore.isDemoMode && demo && items.length">
        <view class="cat-list">
          <HbProductCard
            v-for="item in items"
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
            @click="openDemoProduct(item.rank)"
            @toggle-favorite="toggleFavorite(item.rank)"
            @compare="addCompare(item.rank)"
          />
        </view>
      </template>

      <HbCard v-else-if="appStore.isDemoMode && demo" class="hb-mt-3">
        <HbEmpty
          compact
          :title="`「${categoryName}」下没有演示商品`"
          desc="演示数据只有 3 款，未覆盖全部需求分类。接入真实商品库后这里会按分类返回结果。"
          action-text="查看全部演示商品"
          @action="switchCategory('全部商品')"
        />
      </HbCard>

      <HbCard v-else class="hb-mt-3">
        <HbEmpty
          :title="`「${categoryName}」暂无真实商品`"
          desc="真实商品库与分类筛选尚未接入，当前不会使用演示商品冒充真实在售商品。"
          action-text="返回推荐页"
          @action="goTab('recommend')"
        />
      </HbCard>
    </view>

    <view class="cat-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.ingredients)">成分百科</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.compare)">商品对比</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.favorites)">我的收藏</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.cat-chips {
  width: 100%;
  white-space: nowrap;
}

.cat-chips__inner {
  display: inline-flex;
  flex-direction: row;
  gap: 8px;
  padding: 2px 0 4px;
}

.cat-desc {
  margin-top: 12px;
  padding: 12px 14px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-primary-soft);
}

.cat-desc__text {
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.cat-search {
  margin-top: 12px;
}

.cat-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.cat-count {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.cat-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cat-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
