<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'

const appStore = useAppStore()
const keyword = ref('')
const searched = ref(false)
const history = ref<string[]>(getStorage<string[]>(STORAGE_KEYS.searchHistory, []))
const demo = computed(() => appStore.demoOverview)

const hotWords = ['控油', '温和清洁', '无香', '烫染护理', '平价', '去屑']

onLoad((query) => {
  if (query?.keyword) {
    keyword.value = decodeURIComponent(String(query.keyword))
  }
})

const results = computed(() => {
  if (!appStore.isDemoMode || !demo.value || !searched.value) return []
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return []
  return demo.value.recommendations.filter((item) => {
    const text = [item.brand, item.name, item.reason, ...item.match_basis, item.spec].join(' ').toLowerCase()
    return text.includes(kw) || (kw.includes('控油') && text.includes('控油')) || (kw.includes('温和') && text.includes('温和'))
  })
})

function saveHistory(kw: string) {
  const next = [kw, ...history.value.filter((item) => item !== kw)].slice(0, 8)
  history.value = next
  setStorage(STORAGE_KEYS.searchHistory, next)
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
  searched.value = true
  saveHistory(kw)
}

function openProduct(rank: number) {
  go(`${ROUTES.productDetail}?id=demo-${rank}`)
}
</script>

<template>
  <HbPage title="商品搜索" :back="true">
    <view class="search-row">
      <view class="search-input-wrap">
        <uni-icons type="search" size="18" color="#8D837C" />
        <input
          v-model="keyword"
          class="search-input"
          confirm-type="search"
          placeholder="搜索洗发水、品牌、需求或成分"
          maxlength="40"
          @confirm="runSearch()"
        />
        <uni-icons v-if="keyword" type="clear" size="18" color="#B9AEA7" @click="keyword = ''" />
      </view>
      <HbButton size="md" :block="false" @click="runSearch()">搜索</HbButton>
    </view>

    <view class="hb-mt-4">
      <text class="hb-label">热门搜索</text>
      <view class="word-chips">
        <view v-for="word in hotWords" :key="word" class="hb-chip" @click="runSearch(word)">{{ word }}</view>
      </view>
    </view>

    <view v-if="history.length" class="hb-mt-4">
      <view class="hb-between">
        <text class="hb-label">搜索历史</text>
        <text class="hb-link hb-press" @click="clearHistory">清空</text>
      </view>
      <view class="word-chips">
        <view v-for="word in history" :key="word" class="hb-chip" @click="runSearch(word)">{{ word }}</view>
      </view>
    </view>

    <view v-if="searched" class="hb-mt-5">
      <template v-if="appStore.isDemoMode">
        <view class="hb-between hb-mb-3">
          <text class="hb-card-title">搜索结果（{{ results.length }}）</text>
          <HbTag variant="gold">演示商品</HbTag>
        </view>
        <view v-if="results.length" class="result-list">
          <view v-for="item in results" :key="item.rank" class="result-item hb-press" @click="openProduct(item.rank)">
            <view class="hb-flex-1">
              <view class="hb-row hb-gap-2">
                <text class="result-brand">{{ item.brand }}</text>
                <HbTag variant="gold">演示商品</HbTag>
              </view>
              <text class="result-name">{{ item.name }}</text>
              <text class="result-reason">{{ item.reason }}</text>
            </view>
            <view class="result-price">
              <text class="result-price__num">{{ formatPrice(item.price_cents) }}</text>
              <text class="hb-muted">{{ item.spec }}</text>
            </view>
          </view>
        </view>
        <HbCard v-else>
          <HbEmpty compact title="演示商品中未找到匹配结果" desc="演示商品仅有 3 款，可尝试搜索“控油”“温和”“蓬松”或“保湿”。" action-text="查看全部演示商品" @action="go('/pages/recommend/index')" />
        </HbCard>
      </template>
      <template v-else>
        <HbCard>
          <HbEmpty
            title="商品搜索服务尚未接入"
            desc="真实商品库将在第二阶段接入，当前不会返回虚构商品或虚构价格。"
            action-text="查看成分查询"
            @action="go(ROUTES.ingredients)"
          />
        </HbCard>
      </template>
    </view>

    <view v-if="!searched" class="hb-notice hb-notice--muted hb-mt-5">
      {{ appStore.isDemoMode ? '演示模式：搜索仅在 3 款演示商品中进行，结果均标注“演示商品”。' : '正式模式：商品库接入前不会返回虚构商品。' }}
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.search-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.search-input-wrap {
  flex: 1;
  height: 42px;
  border-radius: 999px;
  background: #fff;
  padding: 0 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  box-shadow: var(--hb-shadow-card);
}

.search-input {
  flex: 1;
  height: 42px;
  font-size: 13px;
  color: var(--hb-text);
}

.word-chips {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 6px;
}

.result-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.result-item {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  background: #fff;
  border-radius: 16px;
  padding: 13px 14px;
  box-shadow: var(--hb-shadow-card);
}

.result-brand {
  font-size: 11px;
  color: var(--hb-text-3);
}

.result-name {
  display: block;
  margin-top: 2px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.result-reason {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.result-price {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  flex-shrink: 0;
}

.result-price__num {
  font-size: 16px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}
</style>
