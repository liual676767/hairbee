<script setup lang="ts">
withDefaults(
  defineProps<{
    variant?: 'default' | 'flat' | 'warm' | 'honey'
    padding?: string
    /** 新增：内置标题行 */
    title?: string
    subtitle?: string
    /** 新增：标题行右侧操作文案 */
    actionText?: string
  }>(),
  { variant: 'default', padding: '', title: '', subtitle: '', actionText: '' }
)

const emit = defineEmits<{ (e: 'action'): void }>()
</script>

<template>
  <view
    class="hb-card"
    :class="[variant !== 'default' ? `hb-card--${variant}` : '']"
    :style="padding ? { padding } : undefined"
  >
    <!-- 标题行：默认由 title/subtitle/actionText 渲染；header slot 完全覆盖 -->
    <view v-if="$slots.header || title || subtitle || actionText" class="hb-card__head">
      <slot name="header">
        <view class="hb-card__head-main">
          <text v-if="title" class="hb-card__title">{{ title }}</text>
          <text v-if="subtitle" class="hb-card__subtitle">{{ subtitle }}</text>
        </view>
        <text
          v-if="actionText"
          class="hb-card__action hb-press"
          role="button"
          :aria-label="actionText"
          @click="emit('action')"
        >{{ actionText }}</text>
      </slot>
    </view>

    <slot />

    <view v-if="$slots.footer" class="hb-card__foot">
      <slot name="footer" />
    </view>
  </view>
</template>

<style lang="scss" scoped>
.hb-card__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.hb-card__head-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.hb-card__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  line-height: var(--hb-leading-tight);
  color: var(--hb-text);
}

.hb-card__subtitle {
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  color: var(--hb-text-3);
}

.hb-card__action {
  flex-shrink: 0;
  font-size: var(--hb-font-sm);
  font-weight: 500;
  color: var(--hb-primary-dark);
  padding: 4px 0 4px 8px;
}

.hb-card__foot {
  margin-top: 12px;
}
</style>
