<script setup lang="ts">
/**
 * 折线趋势（纯 view 实现，不使用 canvas / svg）
 *
 * 实现方案：点阵 + 绝对定位旋转线段。
 *   1) 归一化：按 min/max 把 value 映射到绘图区；
 *   2) 线段：相邻两点之间画一条 1.5px 线段，宽度 = 两点欧氏距离，
 *      以左端点为旋转中心，角度 = atan2(dy, dx)；
 *   3) 点：圆心 + 卡片底描边，最后一个点放大；
 *   4) 容器宽度用 `uni.createSelectorQuery` 量一次（H5 与小程序都支持）；
 *      量不到时（首帧 / 极端环境）自动降级为「只画点 + 竖线」，不画斜线，
 *      保证任何情况下图表都不会错位或溢出。
 *
 * 契约见 docs/ui-upgrade/COMPONENT_CONTRACTS.md §1.13
 */
import { computed, getCurrentInstance, nextTick, onMounted, ref } from 'vue'

interface TrendPoint {
  label: string
  value: number
}

const props = withDefaults(
  defineProps<{
    points: TrendPoint[]
    min?: number
    max?: number
    height?: number
    tone?: 'brand' | 'gold'
    /** 是否显示每个点上方数值 */
    showValue?: boolean
    /** 数值后缀，如 “分” */
    unit?: string
    /** 图下补充说明（数据点不足等） */
    footnote?: string
  }>(),
  {
    min: undefined,
    max: undefined,
    height: 132,
    tone: 'brand',
    showValue: true,
    unit: '',
    footnote: ''
  }
)

const TOP_PAD = 24
const BOTTOM_PAD = 24
const X_PAD = 10

const instance = getCurrentInstance()
const plotWidth = ref(0)

const list = computed(() =>
  props.points.filter((p) => p && typeof p.value === 'number' && Number.isFinite(p.value))
)

const bounds = computed(() => {
  const values = list.value.map((p) => p.value)
  if (!values.length) return { min: 0, max: 100 }
  const rawMin = props.min !== undefined ? props.min : Math.min(...values)
  const rawMax = props.max !== undefined ? props.max : Math.max(...values)
  if (rawMax === rawMin) return { min: Math.max(0, rawMin - 6), max: rawMax + 6 }
  return { min: rawMin, max: rawMax }
})

const plotHeight = computed(() => Math.max(48, props.height - TOP_PAD - BOTTOM_PAD))

/** 每个点的像素位置（宽度未知时只给百分比） */
const nodes = computed(() => {
  const items = list.value
  const count = items.length
  if (count === 0) return []
  const span = bounds.value.max - bounds.value.min || 1
  const width = plotWidth.value
  return items.map((point, index) => {
    const nx = count === 1 ? 0.5 : index / (count - 1)
    const normalized = Math.max(0, Math.min(1, (point.value - bounds.value.min) / span))
    const leftPercent = width ? 0 : (X_PAD / 3 + nx * (100 - (X_PAD / 3) * 2))
    const leftPx = width ? X_PAD + nx * (width - X_PAD * 2) : 0
    return {
      index,
      label: point.label,
      value: point.value,
      last: index === count - 1,
      xPercent: leftPercent,
      xPx: leftPx,
      yPx: TOP_PAD + (1 - normalized) * plotHeight.value,
      needlePx: normalized * plotHeight.value
    }
  })
})

const segments = computed(() => {
  if (!plotWidth.value) return []
  const items = nodes.value
  if (items.length < 2) return []
  return items.slice(1).map((curr, i) => {
    const prev = items[i]
    const dx = curr.xPx - prev.xPx
    const dy = curr.yPx - prev.yPx
    return {
      key: `${i}-${i + 1}`,
      left: prev.xPx,
      top: prev.yPx,
      width: Math.sqrt(dx * dx + dy * dy),
      angle: (Math.atan2(dy, dx) * 180) / Math.PI
    }
  })
})

const gridLines = computed(() => [0, 0.5, 1].map((r) => TOP_PAD + r * plotHeight.value))

function measure() {
  const query = uni.createSelectorQuery().in((instance?.proxy as any) ?? undefined)
  query
    .select('.hb-trend__plot')
    .boundingClientRect((rect: any) => {
      const width = Array.isArray(rect) ? rect[0]?.width : rect?.width
      if (typeof width === 'number' && width > 0) plotWidth.value = Math.round(width)
    })
    .exec()
}

onMounted(() => {
  nextTick(() => {
    measure()
    // 小程序里首帧布局可能还没完成，再补量一次
    setTimeout(measure, 120)
  })
})
</script>

<template>
  <view class="hb-trend">
    <view class="hb-trend__plot" :style="{ height: height + 'px' }">
      <view v-for="(y, i) in gridLines" :key="`g-${i}`" class="hb-trend__grid" :style="{ top: y + 'px' }" />

      <!-- 降级：宽度未知时用竖线表达相对高低 -->
      <view
        v-for="node in nodes"
        v-show="!plotWidth"
        :key="`needle-${node.index}`"
        class="hb-trend__needle"
        :class="`hb-trend__needle--${tone}`"
        :style="{ left: node.xPercent + '%', top: node.yPx + 'px', height: node.needlePx + 'px' }"
      />

      <!-- 线段 -->
      <view
        v-for="seg in segments"
        :key="seg.key"
        class="hb-trend__seg"
        :class="`hb-trend__seg--${tone}`"
        :style="{
          left: seg.left + 'px',
          top: seg.top + 'px',
          width: seg.width + 'px',
          transform: `rotate(${seg.angle}deg)`
        }"
      />

      <!-- 点 + 标签 -->
      <view
        v-for="node in nodes"
        :key="node.index"
        class="hb-trend__node"
        :style="plotWidth ? { left: node.xPx + 'px', top: node.yPx + 'px' } : { left: node.xPercent + '%', top: node.yPx + 'px' }"
      >
        <view class="hb-trend__dot" :class="[`hb-trend__dot--${tone}`, { 'hb-trend__dot--last': node.last }]" />
        <text v-if="showValue" class="hb-trend__value">{{ node.value }}{{ unit }}</text>
        <text class="hb-trend__label">{{ node.label }}</text>
      </view>
    </view>

    <text v-if="footnote" class="hb-trend__footnote">{{ footnote }}</text>
  </view>
</template>

<style lang="scss" scoped>
.hb-trend {
  width: 100%;
}

.hb-trend__plot {
  position: relative;
  width: 100%;
}

.hb-trend__grid {
  position: absolute;
  left: 0;
  right: 0;
  height: 1px;
  background: rgba(41, 36, 33, 0.06);
}

.hb-trend__needle {
  position: absolute;
  width: 2px;
  margin-left: -1px;
  border-radius: 1px;
  opacity: 0.28;
}

.hb-trend__needle--brand {
  background: var(--hb-primary);
}

.hb-trend__needle--gold {
  background: var(--hb-accent);
}

.hb-trend__seg {
  position: absolute;
  height: 1.5px;
  transform-origin: left center;
  border-radius: 1px;
  opacity: 0.9;
}

.hb-trend__seg--brand {
  background: var(--hb-primary);
}

.hb-trend__seg--gold {
  background: var(--hb-accent);
}

.hb-trend__node {
  position: absolute;
  transform: translate(-50%, -50%);
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hb-trend__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  border: 1.5px solid var(--hb-surface);
  box-sizing: content-box;
}

.hb-trend__dot--brand {
  background: var(--hb-primary);
}

.hb-trend__dot--gold {
  background: var(--hb-accent);
}

.hb-trend__dot--last {
  width: 9px;
  height: 9px;
}

.hb-trend__value {
  position: absolute;
  bottom: 15px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.3;
  color: var(--hb-text);
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.hb-trend__label {
  position: absolute;
  top: 15px;
  font-size: 11px;
  line-height: 1.3;
  color: var(--hb-text-3);
  white-space: nowrap;
}

.hb-trend__footnote {
  display: block;
  margin-top: 10px;
  font-size: 11px;
  line-height: 1.55;
  color: var(--hb-text-3);
  text-align: center;
}
</style>
