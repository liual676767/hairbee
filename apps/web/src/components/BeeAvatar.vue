<script setup lang="ts">
withDefaults(
  defineProps<{
    size?: number;
    ring?: boolean;
    float?: boolean;
    alt?: string;
  }>(),
  { size: 44, ring: false, float: false, alt: "发小蜜小蜜蜂" },
);
</script>

<template>
  <span
    class="bee"
    :class="{ 'bee--ring': ring, 'bee--float': float }"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <img src="/assets/bee.png" :alt="alt" draggable="false" />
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
  background: radial-gradient(circle at 32% 26%, #fffdf6 0%, #fdf3df 58%, #f8e4c4 100%);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.7), 0 6px 14px -8px rgba(120, 72, 30, 0.4);
}

.bee img {
  width: 112%;
  height: 112%;
  max-width: none;
  object-fit: cover;
  user-select: none;
}

.bee--ring {
  box-shadow: 0 0 0 1.5px rgba(255, 249, 238, 0.9), 0 0 0 4px rgba(255, 241, 214, 0.28),
    0 10px 22px -12px rgba(120, 72, 30, 0.55);
}

.bee--float {
  animation: float-y 4.2s ease-in-out infinite;
}
</style>
