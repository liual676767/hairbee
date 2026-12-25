<script setup lang="ts">
import { useRouter } from "vue-router";
import { ChevronLeft } from "lucide-vue-next";

const props = withDefaults(
  defineProps<{
    title?: string;
    eyebrow?: string;
    fallback?: string;
    transparent?: boolean;
    dark?: boolean;
    /** 新增：吸顶（默认沿用 .topbar 的 sticky 行为，置 false 可取消） */
    sticky?: boolean;
  }>(),
  { title: "", eyebrow: "", fallback: "/home", transparent: false, dark: false, sticky: true },
);

const router = useRouter();

const goBack = () => {
  if (window.history.state && window.history.state.back) {
    router.back();
  } else {
    router.replace(props.fallback);
  }
};
</script>

<template>
  <header
    class="topbar"
    :class="{ 'topbar--plain': transparent, 'topbar--dark': dark, 'topbar--static': !sticky }"
  >
    <button type="button" class="icon-btn" :class="{ 'icon-btn--dark': dark }" aria-label="返回" @click="goBack">
      <ChevronLeft :size="21" :stroke-width="2.1" />
    </button>
    <div class="topbar__mid">
      <span v-if="eyebrow" class="topbar__sub">{{ eyebrow }}</span>
      <h1 v-if="title" class="topbar__title">{{ title }}</h1>
    </div>
    <div class="topbar__actions">
      <slot name="right" />
    </div>
  </header>
</template>

<style scoped>
.topbar--static {
  position: static;
}

.topbar--dark .topbar__title {
  color: var(--hb-bg);
}

.topbar--dark .topbar__sub {
  color: rgba(255, 249, 245, 0.85);
}
</style>
