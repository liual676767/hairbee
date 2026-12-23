<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import type { DemoRecommendation } from '@/types'

const appStore = useAppStore()
const productId = ref('')
const demo = computed(() => appStore.demoOverview)
const favorites = ref<string[]>(getStorage<string[]>(STORAGE_KEYS.demoFavorites, []))
const compareIds = ref<string[]>(getStorage<string[]>(STORAGE_KEYS.compareIds, []))

onLoad((query) => {
  productId.value = query?.id ? decodeURIComponent(String(query.id)) : ''
})

onShow(() => {
  if (appStore.isDemoMode) appStore.loadDemoOverview().catch(() => null)
})

const item = computed<DemoRecommendation | null>(() => {
  if (!demo.value || !productId.value.startsWith('demo-')) return null
  const rank = Number(productId.value.replace('demo-', ''))
  return demo.value.recommendations.find((r) => r.rank === rank) || null
})

const isFavorite = computed(() => favorites.value.includes(productId.value))
const inCompare = computed(() => compareIds.value.includes(productId.value))

const similar = computed(() => {
  if (!demo.value || !item.value) return []
  return demo.value.recommendations.filter((r) => r.rank !== item.value!.rank)
})

function toggleFavorite() {
  if (!item.value) return
  if (favorites.value.includes(productId.value)) {
    favorites.value = favorites.value.filter((id) => id !== productId.value)
    setStorage(STORAGE_KEYS.demoFavorites, favorites.value)
    uni.showToast({ title: '已取消演示收藏', icon: 'none' })
  } else {
    favorites.value = [...favorites.value, productId.value]
    setStorage(STORAGE_KEYS.demoFavorites, favorites.value)
    uni.showToast({ title: '已加入演示收藏（保存在本机）', icon: 'none' })
  }
}

function addCompare() {
  if (!item.value) return
  if (compareIds.value.includes(productId.value)) {
    go(ROUTES.compare)
    return
  }
  if (compareIds.value.length >= 3) {
    uni.showToast({ title: '最多同时对比 3 款商品', icon: 'none' })
    return
  }
  compareIds.value = [...compareIds.value, productId.value]
  setStorage(STORAGE_KEYS.compareIds, compareIds.value)
  uni.showToast({ title: '已加入对比', icon: 'none' })
}

function buy() {
  uni.showModal({
    title: '购买渠道暂未接入',
    content: '当前未配置微信小店商品组件、合规电商联盟或授权商品链接，不会伪造下单成功、支付成功或真实销量。',
    showCancel: false,
    confirmText: '我知道了'
  })
}

function openSimilar(target: DemoRecommendation) {
  go(`${ROUTES.productDetail}?id=demo-${target.rank}`, true)
}
</script>

<template>
  <HbPage :title="item ? '商品详情' : '商品详情'" :back="true">
    <template v-if="item && appStore.isDemoMode">
      <view class="detail-visual">
        <view class="detail-bottle">
          <view class="detail-bottle__cap" />
          <view class="detail-bottle__body">
            <text class="detail-bottle__brand">{{ item.brand }}</text>
            <text class="detail-bottle__letter">{{ item.brand.slice(-1) }}</text>
          </view>
        </view>
        <view class="detail-badges">
          <HbTag variant="gold">演示商品</HbTag>
          <HbTag variant="gray">{{ item.spec }}</HbTag>
        </view>
        <view class="detail-fav hb-press" @click="toggleFavorite">
          <uni-icons :type="isFavorite ? 'heart-filled' : 'heart'" size="21" :color="isFavorite ? '#EF627D' : '#716963'" />
        </view>
        <text class="detail-visual__note">演示商品无真实商品图片与功效数据</text>
      </view>

      <view class="detail-head">
        <text class="detail-brand">{{ item.brand }} · 演示商品</text>
        <text class="detail-name">{{ item.name }}</text>
        <view class="detail-price-row">
          <text class="detail-price">{{ formatPrice(item.price_cents) }}</text>
          <text class="hb-muted">{{ item.spec }} · 每 100ml 约 {{ formatPrice(item.price_per_100ml_cents) }}</text>
        </view>
        <text class="hb-muted detail-updated">数据说明：演示数据，非真实价格与库存，更新时间 2026-12-20 20:31</text>
      </view>

      <HbCard class="hb-mt-4">
        <view class="hb-between">
          <text class="hb-card-title">个性化匹配说明</text>
          <HbTag variant="gold">{{ item.match_label }} {{ item.match_score }}</HbTag>
        </view>
        <text class="detail-reason">{{ item.reason }}</text>
        <view class="detail-basis">
          <HbTag v-for="basis in item.match_basis" :key="basis" variant="green">{{ basis }}</HbTag>
        </view>
        <text class="hb-muted detail-match-note">匹配分仅用于演示排序展示，不是医学准确率或使用效果保证。</text>
      </HbCard>

      <HbCard class="hb-mt-4">
        <text class="hb-card-title">产品特点与适用需求</text>
        <view v-for="basis in item.match_basis" :key="basis" class="detail-point">
          <view class="detail-point__dot" />
          <text class="detail-point__text">演示适配方向：{{ basis }}</text>
        </view>
        <view class="hb-divider" />
        <text class="detail-subtitle">完整成分表</text>
        <text class="hb-body detail-body">演示商品未接入真实成分表，无法展示完整成分与主要成分解析；第二阶段接入真实商品库后将展示经审核的成分信息。</text>
        <HbButton variant="soft" size="md" class="hb-mt-3" @click="go(ROUTES.ingredients)">先查成分科普</HbButton>
      </HbCard>

      <HbCard class="hb-mt-4">
        <text class="hb-card-title">使用注意事项</text>
        <text class="hb-body detail-body">{{ item.cautions }}</text>
        <view class="hb-notice hb-mt-3">
          使用任何洗护产品前请留意自身耐受情况；如出现持续不适，请停止使用并寻求专业帮助。本页信息不构成医疗建议。
        </view>
      </HbCard>

      <view class="hb-mt-5">
        <text class="hb-card-title">相似商品</text>
        <view class="similar-list">
          <view v-for="sim in similar" :key="sim.rank" class="similar-item hb-press" @click="openSimilar(sim)">
            <view class="similar-item__visual"><text class="similar-item__letter">{{ sim.brand.slice(-1) }}</text></view>
            <text class="similar-item__brand">{{ sim.brand }}</text>
            <text class="similar-item__name">{{ sim.name }}</text>
            <text class="similar-item__price">{{ formatPrice(sim.price_cents) }}</text>
          </view>
        </view>
      </view>

      <view class="detail-actions">
        <view class="detail-action-icon hb-press" @click="toggleFavorite">
          <uni-icons :type="isFavorite ? 'heart-filled' : 'heart'" size="21" :color="isFavorite ? '#EF627D' : '#716963'" />
          <text class="detail-action-icon__label">{{ isFavorite ? '已收藏' : '收藏' }}</text>
        </view>
        <HbButton variant="secondary" size="md" :block="false" class="detail-action-btn" @click="addCompare">
          {{ inCompare ? '查看对比' : '加入对比' }}
        </HbButton>
        <HbButton size="md" :block="false" class="detail-action-btn" @click="buy">前往购买</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          :title="appStore.isDemoMode ? '未找到该演示商品' : '真实商品详情尚未接入'"
          :desc="appStore.isDemoMode ? '演示商品编号无效，请从推荐页重新进入。' : '真实商品库将在第二阶段接入，当前不会展示虚构商品、价格或评价。'"
          action-text="去推荐页"
          @action="go('/pages/recommend/index')"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.detail-visual {
  position: relative;
  height: 260px;
  border-radius: 22px;
  background: linear-gradient(160deg, #fff2ec 0%, #ffe5e8 55%, #fff1dd 100%);
  display: flex;
  align-items: center;
  justify-content: center;
}

.detail-bottle {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.detail-bottle__cap {
  width: 56px;
  height: 24px;
  border-radius: 8px 8px 4px 4px;
  background: #b53552;
}

.detail-bottle__body {
  width: 122px;
  height: 152px;
  border-radius: 24px 24px 28px 28px;
  background: linear-gradient(180deg, #ef627d 0%, #f59b82 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  box-shadow: 0 14px 28px rgba(200, 66, 98, 0.22);
}

.detail-bottle__brand {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.85);
  letter-spacing: 1px;
}

.detail-bottle__letter {
  margin-top: 4px;
  font-size: 42px;
  font-weight: 700;
  color: #fff;
}

.detail-badges {
  position: absolute;
  top: 14px;
  left: 14px;
  display: flex;
  flex-direction: row;
  gap: 6px;
}

.detail-fav {
  position: absolute;
  top: 12px;
  right: 12px;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.9);
  display: flex;
  align-items: center;
  justify-content: center;
}

.detail-visual__note {
  position: absolute;
  bottom: 12px;
  left: 0;
  right: 0;
  text-align: center;
  font-size: 10px;
  color: var(--hb-text-3);
}

.detail-head {
  margin-top: 16px;
}

.detail-brand {
  font-size: 12px;
  color: var(--hb-text-3);
}

.detail-name {
  display: block;
  margin-top: 4px;
  font-size: 21px;
  line-height: 1.4;
  font-weight: 700;
  color: var(--hb-text);
}

.detail-price-row {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 10px;
  margin-top: 10px;
  flex-wrap: wrap;
}

.detail-price {
  font-size: 28px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}

.detail-updated {
  display: block;
  margin-top: 6px;
}

.detail-reason {
  display: block;
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.detail-basis {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.detail-match-note {
  display: block;
  margin-top: 10px;
  line-height: 1.6;
}

.detail-subtitle {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.detail-body {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.detail-point {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}

.detail-point__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--hb-primary);
}

.detail-point__text {
  font-size: 13px;
  color: var(--hb-text-2);
}

.similar-list {
  display: flex;
  flex-direction: row;
  gap: 10px;
  margin-top: 10px;
}

.similar-item {
  flex: 1;
  background: #fff;
  border-radius: 16px;
  padding: 10px;
  box-shadow: var(--hb-shadow-card);
  display: flex;
  flex-direction: column;
}

.similar-item__visual {
  height: 72px;
  border-radius: 12px;
  background: linear-gradient(160deg, #fff5ee 0%, #ffecef 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 8px;
}

.similar-item__letter {
  width: 36px;
  height: 44px;
  border-radius: 8px;
  background: linear-gradient(180deg, #ef627d 0%, #f59b82 100%);
  color: #fff;
  font-size: 17px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.similar-item__brand {
  font-size: 10px;
  color: var(--hb-text-3);
}

.similar-item__name {
  margin-top: 2px;
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.45;
  height: 35px;
  overflow: hidden;
}

.similar-item__price {
  margin-top: 6px;
  font-size: 14px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}

.detail-actions {
  margin-top: 20px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.detail-action-icon {
  width: 50px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.detail-action-icon__label {
  font-size: 10px;
  color: var(--hb-text-2);
}

.detail-action-btn {
  flex: 1;
}
</style>
