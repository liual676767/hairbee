<script setup lang="ts">
/**
 * 环形评分（纯 view 实现）
 *
 * 实现方案：两段半圆旋转遮罩。微信小程序对 `conic-gradient` 的支持不稳定，
 * 因此不使用 conic-gradient，也不使用 canvas / svg：
 *   1) 底层一个 border 画出的圆环轨道；
 *   2) 左右各一个「半圆盘」（border-radius 半圆 + overflow:hidden 裁剪），
 *      绕环心旋转扫过轨道；0–50% 只转右半圆，50–100% 再转左半圆；
 *   3) 最上层一个内圆遮罩（背景色 = 卡片底色），把实心圆盘挖成环。
 * 全部只用到 border / border-radius / transform / overflow，跨端最稳。
 *
 * 契约见 docs/ui-upgrade/COMPONENT_CONTRACTS.md §1.11
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    score: number
    max?: number
    size?: number
    thickness?: number
    label?: string
    tone?: 'brand' | 'gold' | 'success'
    caption?: string
    /** 环内数字后缀，如 “分” 或 “%”；不传则不显示 */
    suffix?: string
    /** 内圆遮罩颜色，默认卡片底色；深色底上请传 rgba/令牌变量 */
    holeBg?: string
    /** 数值变化时是否用 transform 过渡（600ms） */
    animated?: boolean
  }>(),
  {
    max: 100,
    size: 132,
    thickness: 10,
    label: '',
    tone: 'gold',
    caption: '',
    suffix: '',
    holeBg: 'var(--hb-surface)',
    animated: true
  }
)

/** 0–100 的展示百分比（保留 1 位小数，避免 33.333 这类噪声） */
const percent = computed(() => {
  const max = props.max > 0 ? props.max : 100
  const raw = Number.isFinite(props.score) ? props.score : 0
  const ratio = Math.max(0, Math.min(1, raw / max))
  return Math.round(ratio * 1000) / 10
})

/** 环内数字：按 max 归一到原量纲，只取整数 */
const valueText = computed(() => {
  const max = props.max > 0 ? props.max : 100
  return Math.round((percent.value / 100) * max)
})

const radius = computed(() => props.size / 2)
const halfWidth = computed(() => props.size / 2)

/** 右半圆：percent 0 → -180°（整块被裁到左半边，不可见），50 → 0°（铺满右半边） */
const rightRotate = computed(() => (percent.value <= 50 ? -180 + percent.value * 3.6 : 0))
/** 左半圆：percent ≤50 → 180°（不可见），100 → 0°（铺满左半边） */
const leftRotate = computed(() => (percent.value <= 50 ? 180 : 180 - (percent.value - 50) * 3.6))

const rootStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`
}))

const trackStyle = computed(() => ({
  borderRadius: `${radius.value}px`,
  borderWidth: `${props.thickness}px`
}))

const rightHalfStyle = computed(() => ({
  width: `${halfWidth.value}px`,
  height: `${props.size}px`
}))

const leftHalfStyle = computed(() => ({
  width: `${halfWidth.value}px`,
  height: `${props.size}px`
}))

const semiBase = computed(() => ({
  width: `${halfWidth.value}px`,
  height: `${props.size}px`,
  transition: props.animated ? 'transform 600ms cubic-bezier(0.16, 1, 0.3, 1)' : 'none'
}))

const rightSemiStyle = computed(() => ({
  ...semiBase.value,
  borderRadius: `0 ${radius.value}px ${radius.value}px 0`,
  transform: `rotate(${rightRotate.value}deg)`
}))

const leftSemiStyle = computed(() => ({
  ...semiBase.value,
  borderRadius: `${radius.value}px 0 0 ${radius.value}px`,
  transform: `rotate(${leftRotate.value}deg)`
}))

const holeStyle = computed(() => ({
  top: `${props.thickness}px`,
  right: `${props.thickness}px`,
  bottom: `${props.thickness}px`,
  left: `${props.thickness}px`,
  borderRadius: `${Math.max(0, radius.value - props.thickness)}px`,
  background: props.holeBg
}))

const valueSize = computed(() => Math.round(props.size * 0.27))
</script>

<template>
  <view class="hb-ring-wrap hb-ring-wrap--inline">
    <view class="hb-ring" :class="`hb-ring--${tone}`" :style="rootStyle">
      <view class="hb-ring__track" :style="trackStyle" />
      <view class="hb-ring__half hb-ring__half--right" :style="rightHalfStyle">
        <view class="hb-ring__semi hb-ring__semi--right" :style="rightSemiStyle" />
      </view>
      <view class="hb-ring__half hb-ring__half--left" :style="leftHalfStyle">
        <view class="hb-ring__semi hb-ring__semi--left" :style="leftSemiStyle" />
      </view>
      <view class="hb-ring__hole" :style="holeStyle" />
      <view class="hb-ring__center">
        <slot>
          <view class="hb-ring__value-row">
            <text class="hb-ring__value" :style="{ fontSize: valueSize + 'px' }">{{ valueText }}</text>
            <text v-if="suffix" class="hb-ring__suffix">{{ suffix }}</text>
          </view>
          <text v-if="label" class="hb-ring__label">{{ label }}</text>
        </slot>
      </view>
    </view>
    <text v-if="caption" class="hb-ring__caption">{{ caption }}</text>
  </view>
</template>

<style lang="scss" scoped>
.hb-ring-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hb-ring-wrap--inline {
  width: auto;
}

.hb-ring {
  position: relative;
  flex-shrink: 0;
}

.hb-ring__track {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  border-style: solid;
  border-color: var(--hb-neutral-soft);
  box-sizing: border-box;
}

.hb-ring__half {
  position: absolute;
  top: 0;
  bottom: 0;
  overflow: hidden;
}

.hb-ring__half--right {
  right: 0;
}

.hb-ring__half--left {
  left: 0;
}

.hb-ring__semi {
  position: absolute;
  top: 0;
}

.hb-ring__semi--right {
  left: 0;
  transform-origin: left center;
}

.hb-ring__semi--left {
  right: 0;
  transform-origin: right center;
}

.hb-ring--brand .hb-ring__semi {
  background: var(--hb-primary);
}

.hb-ring--gold .hb-ring__semi {
  background: var(--hb-accent);
}

.hb-ring--success .hb-ring__semi {
  background: var(--hb-success);
}

.hb-ring__hole {
  position: absolute;
}

.hb-ring__center {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
}

.hb-ring__value-row {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  justify-content: center;
}

.hb-ring__value {
  font-family: var(--hb-font-num);
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.01em;
  color: inherit;
  font-variant-numeric: tabular-nums;
}

.hb-ring__suffix {
  margin-left: 2px;
  font-size: 11px;
  font-weight: 600;
  color: inherit;
  opacity: 0.75;
}

.hb-ring__label {
  margin-top: 4px;
  font-size: 11px;
  line-height: 1.4;
  color: inherit;
  opacity: 0.66;
}

.hb-ring__caption {
  margin-top: 8px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
  text-align: center;
}

@media (prefers-reduced-motion: reduce) {
  .hb-ring__semi {
    transition: none !important;
  }
}
</style>
