<script setup lang="ts">


defineProps<{
  eyebrow?: string;
  title: string;
  sub?: string;
  actionText?: string;
}>();
const emit = defineEmits<{ (e: "action"): void }>();
</script>

<template>
  <view class="sec-head">
    <view class="sec-head__main">
      <text v-if="eyebrow" class="eyebrow sec-head__eyebrow">{{ eyebrow }}</text>
      <view class="sec-head__title">{{ title }}</view>
      <view v-if="sub" class="sec-head__sub">{{ sub }}</view>
    </view>
    <view v-if="actionText" class="sec-head__action" @tap="emit('action')">
      {{ actionText }}
      <HbIcon name="chevron-right" :size="14"   />
    </view>
    <slot name="right" />
  </view>
</template>

<style scoped>
.sec-head__eyebrow {
  margin-bottom: 6px;
}
</style>

