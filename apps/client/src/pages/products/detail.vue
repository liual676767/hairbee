<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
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
  favorites.value = getStorage<string[]>(STORAGE_KEYS.demoFavorites, [])
  compareIds.value = getStorage<string[]>(STORAGE_KEYS.compareIds, [])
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

/**
 * 结构化信息表：全部来自演示快照的既有字段（match_basis / cautions / reason），
 * 不补写任何商品成分、功效或价格；缺失项如实标注「演示数据未提供」。
 */
const structure = computed(() => {
  if (!item.value) return []
  const basis = item.value.match_basis
  return [
    {
      key: 'effects',
      label: '核心功效方向',
      values: basis.filter((b) => !/头皮|扁塌|贴伏|发尾偏干/.test(b)),
      missing: '演示数据未提供独立功效字段'
    },
    {
      key: 'hair',
      label: '适用发质 / 需求',
      values: basis.filter((b) => /头皮|扁塌|贴伏|发尾/.test(b)),
      missing: '演示数据未提供发质字段'
    },
    {
      key: 'formula',
      label: '成分说明',
      values: [] as string[],
      missing: '演示商品未接入真实成分表，无法展示完整成分与主要成分解析'
    }
  ]
})

const usageSteps = computed(() => {
  if (!item.value) return []
  return [
    '取适量于掌心，加水揉出泡沫后涂抹于湿发。',
    '以指腹轻柔按摩头皮，避免用指甲抓挠。',
    item.value.cautions,
    '充分冲洗干净；发尾偏干时可只把护发素涂抹在发中至发尾。'
  ]
})

const displayIndex = computed(() => {
  if (!item.value) return ''
  return `DEMO-${String(item.value.rank).padStart(3, '0')}`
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

function openSimilar(target: DemoRecommendation) {
  go(`${ROUTES.productDetail}?id=demo-${target.rank}`, true)
}
</script>

<template>
  <HbPage title="商品详情" :back="true">
    <HbModeBanner text="演示数据 · 商品、价格与匹配分均为演示内容" />
    <template v-if="item && appStore.isDemoMode">
      <!-- 大图区：主视觉 + 品牌 + 名称 + 价格层级 -->
      <view class="pd-visual">
        <view class="pd-visual__stage">
          <view class="pd-visual__halo" />
          <view class="pd-bottle">
            <view class="pd-bottle__cap" />
            <view class="pd-bottle__neck" />
            <view class="pd-bottle__body">
              <view class="pd-bottle__shine" />
              <view class="pd-bottle__label">
                <view class="pd-bottle__band" />
                <text class="pd-bottle__letter">{{ item.brand.slice(-1) }}</text>
                <view class="pd-bottle__rule" />
              </view>
            </view>
          </view>
        </view>
        <view class="pd-visual__badges">
          <HbTag variant="gold">演示数据</HbTag>
          <HbTag variant="gray">{{ item.spec }}</HbTag>
        </view>
        <view class="pd-visual__fav" :class="{ 'pd-visual__fav--on': isFavorite }" @click="toggleFavorite">
          <uni-icons :type="isFavorite ? 'heart-filled' : 'heart'" size="20" :color="isFavorite ? '#EF627D' : '#716963'" />
        </view>
        <text class="pd-visual__note">演示商品无真实商品图片与功效数据</text>
      </view>

      <view class="pd-head">
        <text class="pd-head__brand">{{ item.brand }}</text>
        <text class="pd-head__name">{{ item.name }}</text>
        <view class="pd-head__price-row">
          <text class="pd-head__price">{{ formatPrice(item.price_cents) }}</text>
          <text class="pd-head__spec">{{ item.spec }}</text>
        </view>
        <text class="pd-head__unit">每 100ml 约 {{ formatPrice(item.price_per_100ml_cents) }} · 演示定价</text>
        <text class="pd-head__no">演示编号 {{ displayIndex }}</text>
      </view>

      <!-- AI 匹配理由 -->
      <HbCard class="hb-mt-4">
        <view class="hb-between">
          <text class="pd-block-title">AI 匹配理由</text>
          <HbTag variant="gold">{{ item.match_label }} {{ item.match_score }}</HbTag>
        </view>
        <text class="pd-reason">{{ item.reason }}</text>
        <view class="pd-basis">
          <HbChip v-for="basis in item.match_basis" :key="basis" :label="basis" size="sm" />
        </view>
        <text class="pd-caption">匹配分由规则推导得出，仅用于演示排序展示，不是医学准确率或使用效果保证。</text>
      </HbCard>

      <!-- 结构化信息表 -->
      <HbCard class="hb-mt-4">
        <text class="pd-block-title">产品信息</text>
        <view class="pd-table">
          <view v-for="row in structure" :key="row.key" class="pd-table__row">
            <text class="pd-table__key">{{ row.label }}</text>
            <view class="pd-table__val">
              <view v-if="row.values.length" class="pd-table__chips">
                <HbTag v-for="value in row.values" :key="value" variant="gray">{{ value }}</HbTag>
              </view>
              <text v-else class="pd-table__missing">{{ row.missing }}</text>
            </view>
          </view>
          <view class="pd-table__row">
            <text class="pd-table__key">使用注意</text>
            <view class="pd-table__val">
              <text class="pd-table__text">{{ item.cautions }}</text>
            </view>
          </view>
        </view>
        <view class="pd-table__link" @click="go(ROUTES.ingredients)">
          <uni-icons type="search" size="14" color="#C84262" />
          <text class="pd-table__link-text">去成分科普查证相关成分</text>
        </view>
      </HbCard>

      <!-- 使用方法 -->
      <HbCard class="hb-mt-4">
        <text class="pd-block-title">使用方法</text>
        <view v-for="(step, index) in usageSteps" :key="index" class="pd-step">
          <text class="pd-step__num">{{ String(index + 1).padStart(2, '0') }}</text>
          <text class="pd-step__text">{{ step }}</text>
        </view>
      </HbCard>

      <view class="hb-notice hb-notice--muted hb-mt-4">
        使用任何洗护产品前请留意自身耐受情况；如出现持续不适，请停止使用并寻求专业帮助。本页信息不构成医疗建议。
      </view>

      <!-- 相似商品 -->
      <view class="hb-mt-5">
        <text class="pd-block-title">同批演示商品</text>
        <view class="pd-similar">
          <view v-for="sim in similar" :key="sim.rank" class="pd-similar__item" @click="openSimilar(sim)">
            <view class="pd-similar__visual">
              <view class="pd-similar__cap" />
              <view class="pd-similar__body">{{ sim.brand.slice(-1) }}</view>
            </view>
            <text class="pd-similar__brand">{{ sim.brand }}</text>
            <text class="pd-similar__name">{{ sim.name }}</text>
            <text class="pd-similar__price">{{ formatPrice(sim.price_cents) }}</text>
          </view>
        </view>
      </view>

      <!-- 底部操作条：无购买链接时禁用 -->
      <view class="pd-actions">
        <view class="pd-actions__fav" @click="toggleFavorite">
          <uni-icons :type="isFavorite ? 'heart-filled' : 'heart'" size="20" :color="isFavorite ? '#EF627D' : '#716963'" />
          <text class="pd-actions__fav-label">{{ isFavorite ? '已收藏' : '收藏' }}</text>
        </view>
        <view class="pd-actions__compare" @click="addCompare">
          <text class="pd-actions__compare-text">{{ inCompare ? '查看对比' : '加入对比' }}</text>
        </view>
        <view class="pd-actions__buy">
          <view class="pd-actions__buy-btn pd-actions__buy-btn--disabled">
            <text class="pd-actions__buy-text">前往购买</text>
          </view>
          <text class="pd-actions__buy-note">演示数据，无真实购买链接</text>
        </view>
      </view>
      <view class="pd-spacer" />
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          :title="appStore.isDemoMode ? '未找到该演示商品' : '真实商品详情尚未接入'"
          :desc="appStore.isDemoMode ? '演示商品编号无效，请从推荐页重新进入。' : '真实商品库尚未接入，当前不会展示虚构商品、价格或评价。'"
          action-text="去推荐页"
          @action="go('/pages/recommend/index')"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
/* ---------- 大图区 ---------- */
.pd-visual {
  position: relative;
  height: 268px;
  border-radius: var(--hb-radius-lg);
  background: var(--hb-gradient-warm);
  overflow: hidden;
}

.pd-visual__stage {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

.pd-visual__halo {
  position: absolute;
  width: 210px;
  height: 210px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.5);
}

.pd-bottle {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.pd-bottle__cap {
  width: 54px;
  height: 20px;
  border-radius: 6px 6px 2px 2px;
  background: var(--hb-primary-dark);
}

.pd-bottle__neck {
  width: 34px;
  height: 10px;
  background: var(--hb-primary-dark);
  opacity: 0.85;
}

.pd-bottle__body {
  position: relative;
  width: 116px;
  height: 152px;
  border-radius: 22px 22px 30px 30px;
  background: var(--hb-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 16px 30px rgba(41, 36, 33, 0.18);
}

.pd-bottle__shine {
  position: absolute;
  top: 14px;
  left: 16px;
  width: 12px;
  height: 104px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.32);
}

.pd-bottle__label {
  width: 78px;
  padding: 10px 6px 12px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.95);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
}

.pd-bottle__band {
  width: 44px;
  height: 4px;
  border-radius: 2px;
  background: var(--hb-gold-ink);
  opacity: 0.5;
}

.pd-bottle__letter {
  font-size: var(--hb-font-2xl);
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1;
}

.pd-bottle__rule {
  width: 36px;
  height: 1px;
  background: var(--hb-line);
}

.pd-visual__badges {
  position: absolute;
  top: 14px;
  left: 14px;
  display: flex;
  flex-direction: row;
  gap: 6px;
}

.pd-visual__fav {
  position: absolute;
  top: 10px;
  right: 10px;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.92);
  display: flex;
  align-items: center;
  justify-content: center;
}

.pd-visual__note {
  position: absolute;
  bottom: 10px;
  left: 0;
  right: 0;
  text-align: center;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

/* ---------- 头部信息 ---------- */
.pd-head {
  margin-top: 16px;
}

.pd-head__brand {
  font-size: var(--hb-font-sm);
  color: var(--hb-text-3);
  letter-spacing: 0.06em;
}

.pd-head__name {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xl);
  line-height: 1.4;
  font-weight: 700;
  color: var(--hb-text);
}

.pd-head__price-row {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 10px;
  margin-top: 10px;
}

.pd-head__price {
  font-size: var(--hb-font-2xl);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.1;
}

.pd-head__spec {
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
}

.pd-head__unit {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.pd-head__no {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

/* ---------- 区块 ---------- */
.pd-block-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.pd-reason {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-base);
  line-height: 1.7;
  color: var(--hb-text-2);
}

.pd-basis {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.pd-caption {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-3);
}

.pd-table {
  margin-top: 10px;
}

.pd-table__row {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--hb-line);
}

.pd-table__row:last-child {
  border-bottom: none;
}

.pd-table__key {
  width: 78px;
  flex-shrink: 0;
  font-size: var(--hb-font-sm);
  color: var(--hb-text-3);
  line-height: 1.5;
}

.pd-table__val {
  flex: 1;
  min-width: 0;
}

.pd-table__chips {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
}

.pd-table__text {
  font-size: var(--hb-font-sm);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.pd-table__missing {
  font-size: var(--hb-font-sm);
  line-height: 1.6;
  color: var(--hb-text-3);
}

.pd-table__link {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 5px;
  margin-top: 12px;
  height: 34px;
}

.pd-table__link-text {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.pd-step {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 10px;
  margin-top: 10px;
}

.pd-step__num {
  font-size: var(--hb-font-xs);
  font-weight: 700;
  color: var(--hb-primary);
  line-height: 20px;
  flex-shrink: 0;
}

.pd-step__text {
  flex: 1;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

/* ---------- 相似商品 ---------- */
.pd-similar {
  display: flex;
  flex-direction: row;
  gap: 10px;
  margin-top: 10px;
}

.pd-similar__item {
  flex: 1;
  min-width: 0;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  padding: 10px;
  box-shadow: var(--hb-shadow-card);
}

.pd-similar__visual {
  height: 70px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-primary-soft);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  margin-bottom: 8px;
}

.pd-similar__cap {
  width: 16px;
  height: 6px;
  border-radius: 2px 2px 0 0;
  background: var(--hb-primary-dark);
}

.pd-similar__body {
  width: 32px;
  height: 40px;
  border-radius: 7px 7px 9px 9px;
  background: var(--hb-primary);
  color: var(--hb-surface);
  font-size: var(--hb-font-base);
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.pd-similar__brand {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.pd-similar__name {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.45;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
}

.pd-similar__price {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-base);
  font-weight: 700;
  color: var(--hb-primary-dark);
}

/* ---------- 底部操作条 ---------- */
.pd-actions {
  position: fixed;
  left: 50%;
  transform: translateX(-50%);
  bottom: 0;
  width: 100%;
  max-width: var(--hb-max-width);
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  padding: 10px 16px calc(10px + env(safe-area-inset-bottom));
  background: var(--hb-surface);
  border-top: 1px solid var(--hb-line);
  z-index: 30;
}

.pd-actions__fav {
  width: 46px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.pd-actions__fav-label {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.pd-actions__compare {
  height: 44px;
  padding: 0 14px;
  border-radius: var(--hb-radius-pill);
  border: 1px solid var(--hb-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.pd-actions__compare-text {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.pd-actions__buy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.pd-actions__buy-btn {
  height: 44px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
  display: flex;
  align-items: center;
  justify-content: center;
}

.pd-actions__buy-btn--disabled {
  background: var(--hb-neutral-soft);
}

.pd-actions__buy-text {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text-3);
}

.pd-actions__buy-note {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  text-align: center;
  line-height: 1.3;
}

.pd-spacer {
  height: 88px;
}
</style>
