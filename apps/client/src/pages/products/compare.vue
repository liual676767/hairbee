<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import { ensureSessionForMode } from '@/utils/session'
import type { DemoRecommendation } from '@/types'

const appStore = useAppStore()
const selected = ref<string[]>(getStorage<string[]>(STORAGE_KEYS.compareIds, []))
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
  selected.value = getStorage<string[]>(STORAGE_KEYS.compareIds, [])
  if (appStore.isDemoMode && !selected.value.length) {
    // 演示模式默认预选两款演示商品，方便直接查看对比表
    selected.value = ['demo-1', 'demo-2']
    setStorage(STORAGE_KEYS.compareIds, selected.value)
  }
})

const selectedItems = computed<DemoRecommendation[]>(() => {
  if (!demo.value) return []
  return demo.value.recommendations.filter((item) => selected.value.includes(`demo-${item.rank}`))
})

function toggle(id: string) {
  if (selected.value.includes(id)) {
    if (selected.value.length <= 1) {
      uni.showToast({ title: '至少保留 1 款商品', icon: 'none' })
      return
    }
    selected.value = selected.value.filter((item) => item !== id)
  } else {
    if (selected.value.length >= 3) {
      uni.showToast({ title: '最多同时对比 3 款商品', icon: 'none' })
      return
    }
    selected.value = [...selected.value, id]
  }
  setStorage(STORAGE_KEYS.compareIds, selected.value)
}

const rows = computed(() => {
  const items = selectedItems.value
  return [
    { label: '价格', values: items.map((i) => formatPrice(i.price_cents)) },
    { label: '规格', values: items.map((i) => i.spec) },
    { label: '单位价格', values: items.map((i) => `每 100ml ${formatPrice(i.price_per_100ml_cents)}`) },
    { label: '匹配依据', values: items.map((i) => i.match_basis.join('、')) },
    { label: '演示匹配分', values: items.map((i) => `${i.match_label} ${i.match_score}`) },
    { label: '注意事项', values: items.map((i) => i.cautions) }
  ]
})
</script>

<template>
  <HbPage title="商品对比" :back="true">
    <HbModeBanner text="演示数据 · 最多对比 3 款，结论仅展示对比维度" />

    <template v-if="appStore.isDemoMode && demo">
      <view class="cmp-pick">
        <text class="cmp-pick__label">选择对比商品（{{ selectedItems.length }}/3）</text>
        <view class="cmp-pick__chips">
          <HbChip
            v-for="item in demo.recommendations"
            :key="item.rank"
            :label="`${item.brand} ${item.spec}`"
            size="sm"
            :active="selected.includes(`demo-${item.rank}`)"
            @click="toggle(`demo-${item.rank}`)"
          />
        </view>
      </view>

      <template v-if="selectedItems.length">
        <view class="cmp-table">
          <view class="cmp-table__head">
            <text class="cmp-table__corner">对比项</text>
            <view v-for="item in selectedItems" :key="item.rank" class="cmp-table__col">
              <text class="cmp-table__name">{{ item.name }}</text>
              <text class="cmp-table__brand">{{ item.brand }}</text>
            </view>
          </view>
          <view v-for="row in rows" :key="row.label" class="cmp-table__row">
            <text class="cmp-table__key">{{ row.label }}</text>
            <view v-for="(value, index) in row.values" :key="index" class="cmp-table__col">
              <text class="cmp-table__val">{{ value }}</text>
            </view>
          </view>
        </view>

        <view class="hb-notice hb-notice--muted hb-mt-4">
          对比并列展示演示字段，不生成「哪款更好」的结论；演示商品未接入真实成分表，因此没有成分对比行。
        </view>

        <view class="cmp-links">
          <HbButton size="lg" @click="goTab('recommend')">继续浏览演示商品</HbButton>
          <HbButton variant="ghost" size="md" @click="go(ROUTES.ingredients)">去成分百科</HbButton>
        </view>
      </template>

      <HbCard v-else class="hb-mt-3">
        <HbEmpty compact title="至少选择 1 款商品" desc="在上方芯片中勾选需要对比的演示商品。" action-text="全部选中" @action="selected = ['demo-1', 'demo-2', 'demo-3']" />
      </HbCard>
    </template>

    <HbCard v-else class="hb-mt-3">
      <HbEmpty
        title="真实商品对比尚未接入"
        desc="商品库接入后即可按成分、价格与匹配理由对比真实商品。"
        action-text="返回推荐页"
        @action="goTab('recommend')"
      />
    </HbCard>
  </HbPage>
</template>

<style lang="scss" scoped>
.cmp-pick {
  margin-top: 2px;
}

.cmp-pick__label {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.cmp-pick__chips {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.cmp-table {
  margin-top: 14px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 4px 12px 12px;
}

.cmp-table__head {
  display: flex;
  flex-direction: row;
  gap: 6px;
  padding: 10px 0 8px;
  border-bottom: 1px solid var(--hb-line);
}

.cmp-table__corner {
  width: 60px;
  flex-shrink: 0;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.cmp-table__col {
  flex: 1;
  min-width: 0;
}

.cmp-table__name {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.4;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  overflow: hidden;
}

.cmp-table__brand {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.cmp-table__row {
  display: flex;
  flex-direction: row;
  gap: 6px;
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
}

.cmp-table__row:last-child {
  border-bottom: none;
}

.cmp-table__key {
  width: 60px;
  flex-shrink: 0;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.cmp-table__val {
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.cmp-links {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
