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

const display = ref(0);
let timer: ReturnType<typeof setInterval> | null = null;

const gradient = computed(() => {
  switch (props.tone) {
    case "honey": return ["#F7D488", "#E09A2F"];
    case "cream": return ["#FFF3DC", "#F3BE6B"];
    case "sage": return ["#9CC3A5", "#4E7E62"];
    default: return ["#F29A6A", "#D9556A"];
  }
});

const ringStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  background: `conic-gradient(from -90deg, ${gradient.value[0]} 0%, ${gradient.value[1]} ${display.value}%, ${props.track} ${display.value}% 100%)`,
}));
const innerStyle = computed(() => ({
  inset: `${props.stroke}px`,
  backgroundColor: props.tone === "cream" ? "#3A2B2C" : "#FFFDFB",
}));

const animate = () => {
  if (timer) clearInterval(timer);
  const target = Math.max(0, Math.min(100, props.score));
  const start = Date.now();
  timer = setInterval(() => {
    const progress = Math.min(1, (Date.now() - start) / Math.max(1, props.duration));
    const eased = 1 - Math.pow(1 - progress, 3);
    display.value = Math.round(target * eased);
    if (progress >= 1 && timer) { clearInterval(timer); timer = null; }
  }, 24);
};

onMounted(animate);
watch(() => props.score, animate);
onBeforeUnmount(() => { if (timer) clearInterval(timer); });
</script>

<template>
  <view class="ring" :style="ringStyle">
    <view class="ring__inner" :style="innerStyle">
      <slot :display="display">
        <text class="ring__value num">{{ display }}</text>
      </slot>
    </view>
  </view>
</template>

<style scoped>
.ring {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border-radius: 50%;
}
.ring__inner {
  position: absolute;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  border-radius: 50%;
  text-align: center;
}
.ring__value {
  font-size: 30px;
  font-weight: 700;
  line-height: 1;
  color: var(--ink);
}
</style>
