<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = withDefaults(
  defineProps<{
    score: number;
    size?: number;
    stroke?: number;
    tone?: "rose" | "honey" | "cream" | "sage";
    duration?: number;
    track?: string;
  }>(),
  { size: 112, stroke: 8, tone: "rose", duration: 950, track: "rgba(70, 42, 24, 0.08)" },
);

const uid = `ring-${Math.random().toString(36).slice(2, 8)}`;
const display = ref(0);
let raf = 0;

const radius = computed(() => (props.size - props.stroke) / 2);
const circumference = computed(() => 2 * Math.PI * radius.value);
const dashOffset = computed(() => circumference.value * (1 - display.value / 100));
const gradient = computed(() => {
  switch (props.tone) {
    case "honey":
      return ["#F7D488", "#E09A2F"];
    case "cream":
      return ["#FFF3DC", "#F3BE6B"];
    case "sage":
      return ["#9CC3A5", "#4E7E62"];
    default:
      return ["#F29A6A", "#D9556A"];
  }
});

const animate = () => {
  cancelAnimationFrame(raf);
  if (typeof window === "undefined") return;
  const start = performance.now();
  const target = Math.max(0, Math.min(100, props.score));
  const tick = (now: number) => {
    const progress = Math.min(1, (now - start) / props.duration);
    const eased = 1 - Math.pow(1 - progress, 3);
    display.value = Math.round(target * eased);
    if (progress < 1) raf = requestAnimationFrame(tick);
  };
  raf = requestAnimationFrame(tick);
};

onMounted(animate);
watch(() => props.score, animate);
onBeforeUnmount(() => cancelAnimationFrame(raf));
</script>

<template>
  <div class="ring" :style="{ width: `${size}px`, height: `${size}px` }">
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" aria-hidden="true">
      <defs>
        <linearGradient :id="uid" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" :stop-color="gradient[0]" />
          <stop offset="100%" :stop-color="gradient[1]" />
        </linearGradient>
      </defs>
      <circle :cx="size / 2" :cy="size / 2" :r="radius" fill="none" :stroke="track" :stroke-width="stroke" />
      <circle
        :cx="size / 2"
        :cy="size / 2"
        :r="radius"
        fill="none"
        :stroke="`url(#${uid})`"
        :stroke-width="stroke"
        stroke-linecap="round"
        :stroke-dasharray="circumference"
        :stroke-dashoffset="dashOffset"
        :transform="`rotate(-90 ${size / 2} ${size / 2})`"
      />
    </svg>
    <div class="ring__center">
      <slot :display="display">
        <span class="ring__value num">{{ display }}</span>
      </slot>
    </div>
  </div>
</template>

<style scoped>
.ring {
  position: relative;
  display: inline-grid;
  place-items: center;
  flex-shrink: 0;
}

.ring svg {
  display: block;
}

.ring__center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  text-align: center;
}

.ring__value {
  font-size: 30px;
  font-weight: 700;
  line-height: 1;
  color: var(--ink);
}
</style>
