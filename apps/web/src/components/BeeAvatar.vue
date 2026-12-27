<script setup lang="ts">
withDefaults(
  defineProps<{
    size?: number;
    ring?: boolean;
    float?: boolean;
    alt?: string;
    /** 新增：允许传入自定义品牌图（默认 /assets/bee.png） */
    src?: string;
  }>(),
  { size: 44, ring: false, float: false, alt: "发小蜜小蜜蜂", src: "./assets/bee.png" },
);
</script>

<template>
  <span
    class="bee"
    :class="{ 'bee--ring': ring, 'bee--float': float }"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <img :src="src" :alt="alt" draggable="false" />
  </span>
</template>

<style scoped>
.bee {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border-radius: 50%;
  overflow: hidden;
  background: var(--hb-accent-soft);
  box-shadow: inset 0 0 0 1px var(--hb-surface);
}

.bee img {
  width: 112%;
  height: 112%;
  max-width: none;
  object-fit: cover;
  user-select: none;
}

.bee--ring {
  box-shadow: 0 0 0 1.5px var(--hb-surface), 0 0 0 4px var(--hb-primary-soft), var(--hb-shadow-card);
}

.bee--float {
  animation: float-y 4.2s ease-in-out infinite;
}

@media (prefers-reduced-motion: reduce) {
  .bee--float {
    animation: none;
  }
}
</style>
