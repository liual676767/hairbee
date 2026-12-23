<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    subtitle?: string
    actionText?: string
  }>(),
  { subtitle: '', actionText: '' }
)
const emit = defineEmits<{ (e: 'action'): void }>()
</script>

<template>
  <view class="hb-section-head">
    <view class="hb-section-head__left">
      <text class="hb-section-head__title">{{ title }}</text>
      <text v-if="subtitle" class="hb-section-head__sub">{{ subtitle }}</text>
    </view>
    <text v-if="actionText" class="hb-section-head__action hb-press" @click="emit('action')">{{ actionText }}</text>
  </view>
</template>

<style lang="scss" scoped>
.hb-section-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.hb-section-head__left {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.hb-section-head__title {
  font-size: 18px;
  font-weight: 600;
  color: var(--hb-text);
}

.hb-section-head__sub {
  font-size: 12px;
  color: var(--hb-text-3);
}

.hb-section-head__action {
  font-size: 13px;
  color: var(--hb-primary-dark);
  font-weight: 500;
  flex-shrink: 0;
}
</style>
