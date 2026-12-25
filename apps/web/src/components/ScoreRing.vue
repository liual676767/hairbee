<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = withDefaults(
  defineProps<{
    score: number;
    max?: number;
    size?: number;
    stroke?: number;
    tone?: "rose" | "honey" | "cream" | "sage";
    duration?: number;
    track?: string;
    /** 环内标签文案 */
    label?: string;
    /** 环下说明，如「规则推导」；按契约 §2.7 新增 */
    caption?: string;
  }>(),
  { max: 100, size: 112, stroke: 8, tone: "rose", duration: 950, track: "rgba(70, 42, 24, 0.08)", label: "", caption: "" },
);

const uid = `ring-${Math.random().toString(36).slice(2, 8)}`;
const display = ref(0);
let raf = 0;

const radius = computed(() => (props.size - props.stroke) / 2);
const circumference = computed(() => 2 * Math.PI * radius.value);
/** 支持 max 非 100 的评分 */
const ratio = computed(() => {
  const max = props.max > 0 ? props.max : 100;
  return Math.min(1, Math.max(0, display.value / max));
});
const dashOffset = computed(() => circumference.value * (1 - ratio.value));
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
  const max = props.max > 0 ? props.max : 100;
  const start = performance.now();
  const target = Math.max(0, Math.min(max, props.score));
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
  <div class="ring-wrap">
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
          <span v-if="label" class="ring__label">{{ label }}</span>
        </slot>
      </div>
    </div>
    <span v-if="caption" class="ring__caption">{{ caption }}</span>
  </div>
</template>

<style scoped>
.ring-wrap {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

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

.ring__label {
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.14em;
  color: var(--ink-3);
}

.ring__caption {
  font-size: 9.5px;
  line-height: 1.4;
  letter-spacing: 0.02em;
  /* 继承父级文字色（深色封面卡上为浅色，浅底上为深色），避免在深底上不可读 */
  color: currentColor;
  opacity: 0.72;
  text-align: center;
  white-space: nowrap;
}
</style>
