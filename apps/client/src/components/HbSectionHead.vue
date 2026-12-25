<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    subtitle?: string
    actionText?: string
    /** 新增：标题上方英文小标（如 'MATCHED FOR YOU'） */
    eyebrow?: string
    /** 新增：右侧图标（无文字时使用） */
    actionIcon?: string
  }>(),
  { subtitle: '', actionText: '', eyebrow: '', actionIcon: '' }
)
const emit = defineEmits<{ (e: 'action'): void }>()
</script>

<template>
  <view class="hb-section-head">
    <view class="hb-section-head__left">
      <text v-if="eyebrow" class="hb-section-head__eyebrow">{{ eyebrow }}</text>
      <view class="hb-section-head__line">
        <text class="hb-section-head__title">{{ title }}</text>
        <text v-if="subtitle" class="hb-section-head__sub">{{ subtitle }}</text>
      </view>
    </view>

    <slot name="right">
      <text v-if="actionText" class="hb-section-head__action hb-press" @click="emit('action')">{{ actionText }}</text>
      <view
        v-else-if="actionIcon"
        class="hb-section-head__icon-btn hb-press"
        role="button"
        :aria-label="title"
        @click="emit('action')"
      >
        <uni-icons :type="actionIcon" size="17" color="currentColor" />
      </view>
    </slot>
  </view>
</template>

<style lang="scss" scoped>
.hb-section-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.hb-section-head__left {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.hb-section-head__eyebrow {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--hb-primary-dark);
  line-height: 1.4;
}

.hb-section-head__line {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.hb-section-head__title {
  font-size: var(--hb-font-xl);
  font-weight: 600;
  line-height: var(--hb-leading-tight);
  color: var(--hb-text);
}

.hb-section-head__sub {
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  color: var(--hb-text-3);
}

.hb-section-head__action {
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
  font-weight: 500;
  flex-shrink: 0;
  padding: 6px 0;
}

.hb-section-head__icon-btn {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
  color: var(--hb-text-2);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
</style>
