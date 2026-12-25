<script setup lang="ts">
/**
 * HbChip —— 筛选芯片（契约 COMPONENT_CONTRACTS §1.15）
 * 三态视觉：默认（白底描边）/ 选中（主色浅底 + 主色描边 + 主色文字）/ 关闭态（右侧叉）
 * 根类名使用 .hbchip，避免与 base.scss 的全局 .hb-chip 叠加。
 */
withDefaults(
  defineProps<{
    label: string
    active?: boolean
    size?: 'sm' | 'md'
    closable?: boolean
  }>(),
  { active: false, size: 'md', closable: false }
)

const emit = defineEmits<{ (e: 'click'): void; (e: 'close'): void }>()
</script>

<template>
  <view
    class="hbchip"
    :class="[`hbchip--${size}`, { 'hbchip--on': active, 'hbchip--closable': closable }]"
    hover-class="hbchip--press"
    :hover-stay-time="80"
    @click="emit('click')"
  >
    <text class="hbchip__label">{{ label }}</text>
    <view v-if="closable" class="hbchip__close" @click.stop="emit('close')">
      <uni-icons type="closeempty" size="12" :color="active ? '#C84262' : '#8D837C'" />
    </view>
  </view>
</template>

<style lang="scss" scoped>
.hbchip {
  display: inline-flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  gap: 2px;
  height: 34px;
  padding: 0 14px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
  flex-shrink: 0;
  transition: background var(--hb-motion-fast) var(--hb-motion-ease), border-color var(--hb-motion-fast) var(--hb-motion-ease),
    color var(--hb-motion-fast) var(--hb-motion-ease);
}

.hbchip--sm {
  height: 28px;
  padding: 0 11px;
}

.hbchip--closable {
  padding-right: 8px;
}

.hbchip__label {
  font-size: var(--hb-font-sm);
  line-height: 1.2;
  color: var(--hb-text-2);
  white-space: nowrap;
}

.hbchip--sm .hbchip__label {
  font-size: var(--hb-font-xs);
}

.hbchip--on {
  background: var(--hb-primary-soft);
  border-color: var(--hb-primary);
}

.hbchip--on .hbchip__label {
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.hbchip__close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: rgba(41, 36, 33, 0.05);
}

.hbchip--press {
  opacity: 0.86;
}

@media (prefers-reduced-motion: reduce) {
  .hbchip {
    transition: none;
  }
}
</style>
