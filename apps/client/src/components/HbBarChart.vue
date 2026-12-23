<script setup lang="ts">
import { computed } from 'vue'

interface BarItem {
  key?: string
  label: string
  score: number | null
  note?: string
}

const props = withDefaults(defineProps<{ items: BarItem[]; max?: number }>(), { max: 100 })

const normalized = computed(() =>
  props.items.map((item) => {
    if (item.score === null || item.score === undefined) {
      return { ...item, width: 0, unknown: true }
    }
    const value = Math.max(0, Math.min(props.max, item.score))
    return { ...item, width: Math.round((value / props.max) * 100), unknown: false }
  })
)
</script>

<template>
  <view class="hb-bars">
    <view v-for="(item, index) in normalized" :key="item.key || item.label" class="hb-bars__row">
      <view class="hb-bars__head">
        <text class="hb-bars__label">{{ item.label }}</text>
        <text class="hb-bars__value">{{ item.unknown ? '暂无数据' : `${item.score}` }}</text>
      </view>
      <view class="hb-bars__track">
        <view
          v-if="!item.unknown"
          class="hb-bars__fill"
          :class="{ 'hb-bars__fill--alt': index % 2 === 1 }"
          :style="{ width: item.width + '%' }"
        />
        <view v-else class="hb-bars__unknown" />
      </view>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.hb-bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.hb-bars__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 5px;
}

.hb-bars__label {
  font-size: 13px;
  color: var(--hb-text-2);
}

.hb-bars__value {
  font-size: 12px;
  color: var(--hb-text-3);
  font-variant-numeric: tabular-nums;
}

.hb-bars__track {
  height: 8px;
  border-radius: 999px;
  background: #f7efea;
  overflow: hidden;
}

.hb-bars__fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #f7a6b4 0%, #ef627d 100%);
  transition: width 300ms cubic-bezier(0.22, 0.61, 0.36, 1);
}

.hb-bars__fill--alt {
  background: linear-gradient(90deg, #fbd08a 0%, #f3b84b 100%);
}

.hb-bars__unknown {
  height: 100%;
  width: 100%;
  background: repeating-linear-gradient(135deg, #f1e9e4 0, #f1e9e4 6px, #faf5f2 6px, #faf5f2 12px);
}
</style>
