<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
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
    const preset = ['demo-1', 'demo-2']
    selected.value = preset
    setStorage(STORAGE_KEYS.compareIds, preset)
  }
})

const selectedItems = computed<DemoRecommendation[]>(() => {
  if (!demo.value) return []
  return demo.value.recommendations.filter((r) => selected.value.includes(`demo-${r.rank}`))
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
    if (!selected.value.length) {
      // 若已有正式选择数据被清空，按演示商品编号补入
    }
    selected.value = [...selected.value, id]
  }
  setStorage(STORAGE_KEYS.compareIds, selected.value)
}

const rows = computed(() => {
  const items = selectedItems.value
  return [
    { label: '价格', values: items.map((i) => formatPrice(i.price_cents)) },
    { label: '容量', values: items.map((i) => i.spec) },
    { label: '单位价格', values: items.map((i) => `每 100ml ${formatPrice(i.price_per_100ml_cents)}`) },
    { label: '核心特点', values: items.map((i) => i.reason) },
    { label: '适用发质 / 需求', values: items.map((i) => i.match_basis.join('、')) },
    { label: '主要成分', values: items.map(() => '演示商品未接入真实成分表') },
    { label: '注意事项', values: items.map((i) => i.cautions) },
    { label: '个人需求匹配情况', values: items.map((i) => `${i.match_label} ${i.match_score}（演示）`) }
  ]
})
</script>

<template>
  <HbPage title="商品对比" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="hb-notice hb-notice--info">
        演示数据：最多同时对比 3 款演示商品，对比结论仅用于展示界面与对比维度。
      </view>

      <view class="pick-row">
        <view
          v-for="item in demo.recommendations"
          :key="item.rank"
          class="pick-chip"
          :class="{ 'pick-chip--on': selected.includes(`demo-${item.rank}`) }"
          @click="toggle(`demo-${item.rank}`)"
        >
          <text class="pick-chip__text">{{ item.brand }} · {{ item.spec }}</text>
          <uni-icons v-if="selected.includes(`demo-${item.rank}`)" type="checkmarkempty" size="14" color="#C84262" />
        </view>
      </view>

      <view v-if="selectedItems.length" class="compare-wrap hb-mt-4">
        <scroll-view scroll-x class="compare-scroll">
          <view class="compare-table" :style="{ width: Math.max(100, 22 + selectedItems.length * 32) + '%' }">
            <view class="compare-row compare-row--head">
              <text class="compare-cell compare-cell--label">对比维度</text>
              <view v-for="item in selectedItems" :key="item.rank" class="compare-cell compare-head">
                <text class="compare-head__brand">{{ item.brand }}</text>
                <text class="compare-head__name">{{ item.name }}</text>
                <HbTag variant="gold" class="compare-head__tag">演示商品</HbTag>
              </view>
            </view>
            <view v-for="row in rows" :key="row.label" class="compare-row">
              <text class="compare-cell compare-cell--label">{{ row.label }}</text>
              <text v-for="(value, index) in row.values" :key="index" class="compare-cell">{{ value }}</text>
            </view>
          </view>
        </scroll-view>
      </view>
      <HbCard v-else class="hb-mt-4">
        <HbEmpty compact title="请选择要对比的演示商品" desc="点击上方商品加入对比，最多选择 3 款。" />
      </HbCard>

      <view class="compare-actions">
        <HbButton variant="secondary" size="md" @click="goTab('recommend')">返回推荐页</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.favorites)">我的收藏</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无可对比的真实商品"
          desc="真实商品库将在第二阶段接入。接入后可从商品详情页加入对比，最多同时对比 3 款。"
          action-text="查看成分查询"
          @action="go(ROUTES.ingredients)"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">对比维度</text>
        <text class="hb-body compare-desc">价格、容量、单位价格、核心特点、适用发质、主要成分、注意事项、个人需求匹配情况。佣金、广告费用与合作金额不会进入自然推荐排序。</text>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.pick-row {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.pick-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 8px 12px;
  border-radius: 999px;
  background: #fff;
  border: 1px solid var(--hb-line);
  font-size: 12px;
  color: var(--hb-text-2);
}

.pick-chip--on {
  border-color: var(--hb-primary);
  background: rgba(239, 98, 125, 0.08);
  color: var(--hb-primary-dark);
  font-weight: 500;
}

.compare-wrap {
  border-radius: 18px;
  overflow: hidden;
  box-shadow: var(--hb-shadow-card);
}

.compare-scroll {
  width: 100%;
}

.compare-table {
  background: #fff;
  min-width: 100%;
}

.compare-row {
  display: flex;
  flex-direction: row;
  border-bottom: 1px solid var(--hb-line);
}

.compare-row:last-child {
  border-bottom: none;
}

.compare-row--head {
  background: #fff4f1;
}

.compare-cell {
  flex: 1;
  min-width: 118px;
  padding: 10px 8px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
  word-break: break-word;
}

.compare-cell--label {
  flex: 0 0 86px;
  min-width: 86px;
  font-weight: 600;
  color: var(--hb-text);
  background: #fbf7f4;
}

.compare-head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}

.compare-head__brand {
  font-size: 11px;
  color: var(--hb-text-3);
}

.compare-head__name {
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.4;
}

.compare-head__tag {
  margin-top: 3px;
}

.compare-desc {
  display: block;
  margin-top: 8px;
  font-size: 13px;
}

.compare-actions {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
