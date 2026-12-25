<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import { api } from "@/services";

withDefaults(
  defineProps<{
    text?: string;
    linkText?: string;
    linkTo?: string;
  }>(),
  { text: "演示模式 · 当前展示演示数据", linkText: "说明", linkTo: "/profile" },
);

const router = useRouter();

/**
 * 只在 mock 适配层下渲染：remote 模式接的是真实 /api/v1，数据不是演示数据，
 * 那时显示「演示模式」反而是错误标注（所以不能无条件展示）。
 */
const isMock = computed(() => api.mode === "mock");
</script>

<template>
  <div v-if="isMock" class="hb-demo-banner" role="note">
    <div class="hb-demo-banner__main">
      <span class="hb-demo-banner__dot" aria-hidden="true" />
      <span class="hb-demo-banner__text">{{ text }}</span>
    </div>
    <button type="button" class="hb-demo-banner__link" @click="router.push(linkTo)">{{ linkText }}</button>
  </div>
</template>

<style scoped>
/* 视觉与小程序 HbModeBanner 一致：warning-soft 底 / warning-ink 字 / accent 圆点 */
.hb-demo-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
  border: 1px solid rgba(243, 184, 75, 0.35);
}

.hb-demo-banner__main {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.hb-demo-banner__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--hb-accent);
  flex-shrink: 0;
}

.hb-demo-banner__text {
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  font-weight: 500;
  color: var(--hb-warning-ink);
}

.hb-demo-banner__link {
  flex-shrink: 0;
  font-size: var(--hb-font-sm);
  font-weight: 500;
  color: var(--hb-warning-ink);
  text-decoration: underline;
  padding: 4px 0 4px 8px;
  min-height: 0;
}
</style>
