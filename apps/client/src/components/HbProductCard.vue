<script setup lang="ts">
/**
 * HbProductCard —— 商品卡（契约 COMPONENT_CONTRACTS §1.14）
 * - layout: grid（两列网格）/ list（整行）
 * - 有 fitScore 时显示匹配度角标；fitReason 一行匹配理由
 * - 无商品图时用 CSS 绘制的瓶身剪影（不使用网络图片）
 * - 事件：click / toggle-favorite / compare
 *
 * 契约之外的附加可选 props（不破坏契约，供页面补充「主要功效 / 适合发质」分组）：
 *   effects?: string[]     主要功效标签
 *   suitable?: string[]    适合发质标签
 *   fitCaption?: string    匹配度说明，默认「规则推导」
 *   priceNote?: string     价格旁小字（如「每 100ml ¥22」）
 */
import { computed } from 'vue'

type Palette = 'blush' | 'honey' | 'sage' | 'amber' | 'ivory'

const props = withDefaults(
  defineProps<{
    product: {
      id: string
      name: string
      brand: string
      price: number | string
      capacity?: string
      descriptor?: string
      tags?: string[]
      imageSrc?: string
      palette?: string
    }
    fitScore?: number
    fitReason?: string
    favorite?: boolean
    layout?: 'grid' | 'list'
    effects?: string[]
    suitable?: string[]
    fitCaption?: string
    priceNote?: string
  }>(),
  {
    fitScore: 0,
    fitReason: '',
    favorite: false,
    layout: 'list',
    effects: () => [],
    suitable: () => [],
    fitCaption: '规则推导',
    priceNote: ''
  }
)

const emit = defineEmits<{
  (e: 'click'): void
  (e: 'toggle-favorite'): void
  (e: 'compare'): void
}>()

const paletteKey = computed<Palette>(() => {
  const raw = String(props.product.palette || '').toLowerCase()
  if (raw === 'honey' || raw === 'sage' || raw === 'amber' || raw === 'ivory' || raw === 'blush') {
    return raw as Palette
  }
  // 未指定时按 id 稳定分配（同一商品每次渲染配色一致）
  const hash = Array.from(props.product.id).reduce((sum, ch) => sum + ch.charCodeAt(0), 0)
  return (['blush', 'honey', 'ivory', 'sage', 'amber'] as Palette[])[hash % 5]
})

const priceText = computed(() => {
  const price = props.product.price
  if (typeof price === 'number') return `¥${Number.isInteger(price) ? price : price.toFixed(2)}`
  return String(price || '--')
})

const brandInitial = computed(() => (props.product.brand || 'H').slice(-1))
const effectList = computed(() => props.effects.slice(0, 3))
const suitableList = computed(() => props.suitable.slice(0, 3))
const hasFit = computed(() => Number(props.fitScore) > 0)
</script>

<template>
  <view class="hbc" :class="[`hbc--${layout}`]" hover-class="hbc--press" :hover-stay-time="80" @click="emit('click')">
    <!-- 商品视觉 / 瓶身剪影占位 -->
    <view class="hbc__visual" :class="`hbc__visual--${paletteKey}`">
      <image v-if="product.imageSrc" class="hbc__img" :src="product.imageSrc" mode="aspectFit" />
      <view v-else class="hbc__stage">
        <view class="hbc__halo" />
        <view class="hbc__bottle">
          <view class="hbc__cap" />
          <view class="hbc__neck" />
          <view class="hbc__body">
            <view class="hbc__shine" />
            <view class="hbc__label">
              <view class="hbc__label-band" />
              <text class="hbc__label-letter">{{ brandInitial }}</text>
              <view class="hbc__label-rule" />
            </view>
          </view>
        </view>
      </view>

      <view v-if="hasFit" class="hbc__fit">
        <text class="hbc__fit-num">{{ fitScore }}</text>
        <text class="hbc__fit-unit">匹配</text>
      </view>

      <view class="hbc__fav" :class="{ 'hbc__fav--on': favorite }" @click.stop="emit('toggle-favorite')">
        <uni-icons :type="favorite ? 'heart-filled' : 'heart'" size="16" :color="favorite ? '#EF627D' : '#716963'" />
      </view>
    </view>

    <!-- 信息区 -->
    <view class="hbc__info">
      <view class="hbc__head">
        <text class="hbc__brand">{{ product.brand }}</text>
        <text v-if="product.capacity && layout === 'list'" class="hbc__spec">{{ product.capacity }}</text>
      </view>
      <text class="hbc__name">{{ product.name }}</text>

      <view class="hbc__price-row">
        <text class="hbc__price">{{ priceText }}</text>
        <text v-if="priceNote" class="hbc__price-note">{{ priceNote }}</text>
      </view>

      <view v-if="effectList.length" class="hbc__meta">
        <text class="hbc__meta-key">主要功效</text>
        <view class="hbc__meta-val">
          <text v-for="tag in effectList" :key="tag" class="hbc__tag hbc__tag--brand">{{ tag }}</text>
        </view>
      </view>
      <view v-if="suitableList.length" class="hbc__meta">
        <text class="hbc__meta-key">适合发质</text>
        <view class="hbc__meta-val">
          <text v-for="tag in suitableList" :key="tag" class="hbc__tag hbc__tag--gray">{{ tag }}</text>
        </view>
      </view>

      <view v-if="fitReason" class="hbc__reason">
        <text class="hbc__reason-text">{{ fitReason }}</text>
        <text v-if="hasFit" class="hbc__reason-caption">{{ fitCaption }}</text>
      </view>

      <view class="hbc__foot">
        <text class="hbc__more">查看详情 ›</text>
        <view class="hbc__compare" @click.stop="emit('compare')">
          <uni-icons type="tune" size="13" color="#8D837C" />
          <text class="hbc__compare-text">对比</text>
        </view>
      </view>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.hbc {
  display: flex;
  flex-direction: row;
  gap: 12px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 10px;
  overflow: hidden;
}

.hbc--grid {
  flex-direction: column;
  gap: 8px;
  padding: 8px;
}

/* ---------- 视觉区 ---------- */
.hbc__visual {
  position: relative;
  width: 104px;
  flex-shrink: 0;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
  overflow: hidden;
}

.hbc--grid .hbc__visual {
  width: 100%;
  height: 152px;
}

.hbc--list .hbc__visual {
  height: 132px;
}

.hbc__img {
  width: 100%;
  height: 100%;
}

.hbc__stage {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* 背景色调（只用令牌色） */
.hbc__visual--blush {
  background: var(--hb-primary-soft);
}

.hbc__visual--honey {
  background: var(--hb-accent-soft);
}

.hbc__visual--sage {
  background: var(--hb-neutral-soft);
}

.hbc__visual--amber {
  background: var(--hb-warning-soft);
}

.hbc__visual--ivory {
  background: var(--hb-bg);
}

.hbc__halo {
  position: absolute;
  top: 18%;
  left: 12%;
  width: 76%;
  height: 64%;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.55);
}

.hbc__bottle {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  transform: scale(0.92);
}

.hbc--grid .hbc__bottle {
  transform: scale(1.15);
}

.hbc__cap {
  width: 22px;
  height: 9px;
  border-radius: 3px 3px 1px 1px;
  background: var(--hb-primary-dark);
}

.hbc__neck {
  width: 14px;
  height: 5px;
  background: var(--hb-primary-dark);
  opacity: 0.85;
}

.hbc__body {
  position: relative;
  width: 48px;
  height: 70px;
  border-radius: 10px 10px 13px 13px;
  background: var(--hb-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 6px 14px rgba(41, 36, 33, 0.12);
}

.hbc__shine {
  position: absolute;
  top: 8px;
  left: 7px;
  width: 6px;
  height: 46px;
  border-radius: 3px;
  background: rgba(255, 255, 255, 0.4);
}

.hbc__label {
  width: 34px;
  padding: 5px 2px;
  border-radius: 3px;
  background: rgba(255, 255, 255, 0.94);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.hbc__label-band {
  width: 20px;
  height: 3px;
  border-radius: 2px;
  background: var(--hb-gold-ink);
  opacity: 0.55;
}

.hbc__label-letter {
  font-size: var(--hb-font-md);
  font-weight: 700;
  line-height: 1.1;
  color: var(--hb-text);
}

.hbc__label-rule {
  width: 16px;
  height: 1px;
  background: var(--hb-line);
}

/* 配色变体 */
.hbc__visual--honey .hbc__cap,
.hbc__visual--honey .hbc__neck {
  background: var(--hb-gold-ink);
}

.hbc__visual--honey .hbc__body {
  background: var(--hb-accent);
}

.hbc__visual--sage .hbc__cap,
.hbc__visual--sage .hbc__neck {
  background: var(--hb-text);
}

.hbc__visual--sage .hbc__body {
  background: var(--hb-success);
}

.hbc__visual--amber .hbc__cap,
.hbc__visual--amber .hbc__neck {
  background: var(--hb-text);
}

.hbc__visual--amber .hbc__body {
  background: var(--hb-gold-ink);
}

.hbc__visual--ivory .hbc__cap,
.hbc__visual--ivory .hbc__neck {
  background: var(--hb-primary);
}

.hbc__visual--ivory .hbc__body {
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
}

.hbc__visual--ivory .hbc__shine {
  background: rgba(41, 36, 33, 0.06);
}

.hbc__visual--ivory .hbc__label {
  background: var(--hb-neutral-soft);
}

/* 匹配度角标 */
.hbc__fit {
  position: absolute;
  left: 6px;
  bottom: 6px;
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 1px;
  padding: 3px 7px;
  border-radius: var(--hb-radius-pill);
  background: rgba(255, 255, 255, 0.94);
}

.hbc__fit-num {
  font-size: var(--hb-font-sm);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1;
}

.hbc__fit-unit {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
  line-height: 1;
}

/* 收藏按钮 */
.hbc__fav {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.92);
  display: flex;
  align-items: center;
  justify-content: center;
}

/* ---------- 信息区 ---------- */
.hbc__info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  padding: 2px 2px 2px 0;
}

.hbc--grid .hbc__info {
  padding: 2px 2px 4px;
}

.hbc__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.hbc__brand {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  letter-spacing: 0.04em;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.hbc__spec {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  flex-shrink: 0;
}

.hbc__name {
  margin-top: 3px;
  font-size: var(--hb-font-base);
  font-weight: 600;
  line-height: 1.45;
  color: var(--hb-text);
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
}

.hbc--grid .hbc__name {
  font-size: var(--hb-font-sm);
  -webkit-line-clamp: 2;
}

.hbc__price-row {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 6px;
  margin-top: 5px;
  flex-wrap: wrap;
}

.hbc__price {
  font-size: var(--hb-font-lg);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.hbc--grid .hbc__price {
  font-size: var(--hb-font-md);
}

.hbc__price-note {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.hbc__meta {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 6px;
  margin-top: 6px;
}

.hbc__meta-key {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  line-height: 18px;
  flex-shrink: 0;
}

.hbc__meta-val {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 4px;
  flex: 1;
  min-width: 0;
}

.hbc__tag {
  padding: 1px 6px;
  border-radius: 4px;
  font-size: var(--hb-font-xs);
  line-height: 16px;
}

.hbc__tag--brand {
  background: var(--hb-primary-soft);
  color: var(--hb-primary-dark);
}

.hbc__tag--gray {
  background: var(--hb-neutral-soft);
  color: var(--hb-text-2);
}

.hbc__reason {
  margin-top: 7px;
  padding: 6px 8px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-bg);
}

.hbc__reason-text {
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-2);
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 1;
  overflow: hidden;
}

.hbc__reason-caption {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.hbc__foot {
  margin-top: auto;
  padding-top: 8px;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.hbc__more {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.hbc__compare {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 3px;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--hb-radius-pill);
  border: 1px solid var(--hb-line);
}

.hbc__compare-text {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.hbc--press {
  opacity: 0.94;
}

@media (prefers-reduced-motion: reduce) {
  .hbc {
    transition: none;
  }
}
</style>
