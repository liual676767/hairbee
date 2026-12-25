<script setup lang="ts">
/**
 * 柱状 / 条形图（纯 view 实现）
 *
 * 契约见 docs/ui-upgrade/COMPONENT_CONTRACTS.md §1.10
 *   items / height / animated / showValue / tone，另加 layout="vertical" | "horizontal"
 * 横向变体同时承担「雷达图替代」职责（§1.12 决策：不新增 HbRadarChart）。
 *
 * 诚实性：score 为 null 的维度不补齐、不猜值，显示「暂无数据」虚线轨道。
 */
import { computed } from 'vue'

interface BarItem {
  key?: string
  label: string
  score: number | null
  note?: string
  /** 单条覆盖全局 tone */
  tone?: 'brand' | 'gold' | 'muted'
}

const props = withDefaults(
  defineProps<{
    items: BarItem[]
    max?: number
    height?: number
    animated?: boolean
    showValue?: boolean
    tone?: 'brand' | 'gold' | 'muted'
    layout?: 'vertical' | 'horizontal'
    /** 横向布局是否显示等级标签（按数值区间自动推导） */
    showLevel?: boolean
    /** 等级文案分档（从低到高），仅在 showLevel 时使用 */
    levelLabels?: string[]
    /** 图下补充说明 */
    note?: string
  }>(),
  {
    max: 100,
    height: 120,
    animated: true,
    showValue: true,
    tone: 'brand',
    layout: 'horizontal',
    showLevel: false,
    levelLabels: () => [],
    note: ''
  }
)

function levelOf(value: number): string {
  const labels = props.levelLabels
  if (!labels.length) return ''
  const ratio = props.max > 0 ? value / props.max : 0
  const index = Math.min(labels.length - 1, Math.max(0, Math.floor(ratio * labels.length)))
  return labels[index]
}

const normalized = computed(() =>
  props.items.map((item, index) => {
    const unknown = item.score === null || item.score === undefined || !Number.isFinite(item.score as number)
    const raw = unknown ? 0 : Math.max(0, Math.min(props.max, item.score as number))
    const ratio = props.max > 0 ? raw / props.max : 0
    return {
      key: item.key || `${item.label}-${index}`,
      label: item.label,
      score: item.score,
      note: item.note || '',
      unknown,
      value: raw,
      percent: Math.round(ratio * 1000) / 10,
      tone: item.tone || props.tone,
      level: unknown ? '' : levelOf(raw)
    }
  })
)

/** 纵向布局：柱高直接用参考高度计算，避免依赖父容器高度 */
const columns = computed(() => {
  const plot = Math.max(48, props.height)
  return normalized.value.map((item) => ({
    ...item,
    barHeight: item.unknown ? 0 : Math.max(4, Math.round((item.percent / 100) * plot))
  }))
})
</script>

<template>
  <view class="hb-chart" :class="[`hb-chart--${layout}`]">
    <!-- 横向条形：报告页主用 -->
    <view v-if="layout === 'horizontal'" class="hb-bars">
      <view v-for="item in normalized" :key="item.key" class="hb-bars__row">
        <view class="hb-bars__head">
          <text class="hb-bars__label">{{ item.label }}</text>
          <view class="hb-bars__side">
            <text v-if="showLevel && item.level" class="hb-bars__level" :class="`hb-bars__level--${item.tone}`">{{ item.level }}</text>
            <text v-if="showValue" class="hb-bars__value">{{ item.unknown ? '暂无数据' : item.score }}</text>
          </view>
        </view>
        <view class="hb-bars__track">
          <view
            v-if="!item.unknown"
            class="hb-bars__fill"
            :class="[`hb-bars__fill--${item.tone}`, { 'hb-bars__fill--animated': animated }]"
            :style="{ width: item.percent + '%' }"
          />
          <view v-else class="hb-bars__unknown" />
        </view>
        <text v-if="item.note" class="hb-bars__note">{{ item.note }}</text>
      </view>
    </view>

    <!-- 纵向柱状：保留给窄容器 / 对比场景 -->
    <view v-else class="hb-cols" :style="{ height: height + 'px' }">
      <view v-for="item in columns" :key="item.key" class="hb-cols__item">
        <view class="hb-cols__plot">
          <view
            v-if="!item.unknown"
            class="hb-cols__bar"
            :class="[`hb-cols__bar--${item.tone}`, { 'hb-cols__bar--animated': animated }]"
            :style="{ height: item.barHeight + 'px' }"
          />
          <view v-else class="hb-cols__unknown" />
        </view>
        <text v-if="showValue" class="hb-cols__value">{{ item.unknown ? '—' : item.score }}</text>
        <text class="hb-cols__label">{{ item.label }}</text>
      </view>
    </view>

    <text v-if="note" class="hb-chart__note">{{ note }}</text>
  </view>
</template>

<style lang="scss" scoped>
.hb-chart {
  width: 100%;
}

/* ---------- 横向 ---------- */
.hb-bars {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hb-bars__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.hb-bars__label {
  flex: 1;
  min-width: 0;
  font-size: 14px;
  line-height: 1.4;
  color: var(--hb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hb-bars__side {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.hb-bars__level {
  padding: 2px 7px;
  border-radius: var(--hb-radius-sm);
  font-size: 11px;
  line-height: 1.5;
  font-weight: 500;
  background: var(--hb-primary-soft);
  color: var(--hb-primary-dark);
}

.hb-bars__level--gold {
  background: var(--hb-accent-soft);
  color: var(--hb-gold-ink);
}

.hb-bars__level--muted {
  background: var(--hb-neutral-soft);
  color: var(--hb-text-2);
}

.hb-bars__value {
  min-width: 30px;
  text-align: right;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
  font-variant-numeric: tabular-nums;
}

.hb-bars__track {
  height: 8px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
  overflow: hidden;
}

.hb-bars__fill {
  height: 100%;
  border-radius: var(--hb-radius-pill);
}

.hb-bars__fill--animated {
  transition: width 600ms cubic-bezier(0.16, 1, 0.3, 1);
}

.hb-bars__fill--brand {
  background: var(--hb-primary);
}

.hb-bars__fill--gold {
  background: var(--hb-accent);
}

.hb-bars__fill--muted {
  background: var(--hb-text-3);
}

.hb-bars__unknown {
  height: 100%;
  width: 100%;
  background: repeating-linear-gradient(
    135deg,
    var(--hb-neutral-soft) 0,
    var(--hb-neutral-soft) 6px,
    var(--hb-surface) 6px,
    var(--hb-surface) 12px
  );
}

.hb-bars__note {
  display: block;
  margin-top: 5px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
}

/* ---------- 纵向 ---------- */
.hb-cols {
  display: flex;
  flex-direction: row;
  align-items: flex-end;
  gap: 8px;
}

.hb-cols__item {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  height: 100%;
}

.hb-cols__plot {
  width: 100%;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-neutral-soft);
  overflow: hidden;
}

.hb-cols__bar {
  width: 100%;
  border-radius: var(--hb-radius-sm) var(--hb-radius-sm) 0 0;
}

.hb-cols__bar--animated {
  transition: height 600ms cubic-bezier(0.16, 1, 0.3, 1);
}

.hb-cols__bar--brand {
  background: var(--hb-primary);
}

.hb-cols__bar--gold {
  background: var(--hb-accent);
}

.hb-cols__bar--muted {
  background: var(--hb-text-3);
}

.hb-cols__unknown {
  width: 100%;
  height: 6px;
  background: repeating-linear-gradient(
    135deg,
    var(--hb-text-3) 0,
    var(--hb-text-3) 4px,
    var(--hb-neutral-soft) 4px,
    var(--hb-neutral-soft) 8px
  );
  opacity: 0.5;
}

.hb-cols__value {
  margin-top: 6px;
  font-size: 11px;
  font-weight: 600;
  color: var(--hb-text);
  font-variant-numeric: tabular-nums;
}

.hb-cols__label {
  margin-top: 2px;
  font-size: 11px;
  line-height: 1.4;
  color: var(--hb-text-3);
  text-align: center;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.hb-chart__note {
  display: block;
  margin-top: 12px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-3);
}

@media (prefers-reduced-motion: reduce) {
  .hb-bars__fill--animated,
  .hb-cols__bar--animated {
    transition: none;
  }
}
</style>
