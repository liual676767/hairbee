<script setup lang="ts">
import { useRoute, useRouter } from "@/router";


const props = withDefaults(
  defineProps<{
    title?: string;
    eyebrow?: string;
    fallback?: string;
    transparent?: boolean;
    dark?: boolean;
  }>(),
  { title: "", eyebrow: "", fallback: "/home", transparent: false, dark: false },
);

const router = useRouter();

const goBack = () => {
  if (getCurrentPages().length > 1) {
    router.back();
  } else {
    router.replace(props.fallback);
  }
};
</script>

<template>
  <view class="topbar" :class="{ 'topbar--plain': transparent, 'topbar--dark': dark }">
    <view class="icon-btn" :class="{ 'icon-btn--dark': dark }" @tap="goBack">
      <HbIcon name="chevron-left" :size="21"   />
    </view>
    <view class="topbar__mid">
      <text v-if="eyebrow" class="topbar__sub">{{ eyebrow }}</text>
      <view v-if="title" class="topbar__title">{{ title }}</view>
    </view>
    <view class="topbar__actions">
      <slot name="right" />
    </view>
  </view>
</template>

<style scoped>
.topbar--dark .topbar__title {
  color: #fff7ec;
}

.topbar--dark .topbar__sub {
  color: rgba(255, 235, 204, 0.85);
}
</style>

