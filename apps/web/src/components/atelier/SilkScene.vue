<script setup lang="ts">
import { nextTick, ref, onMounted, onBeforeUnmount } from "vue";
import BeeMark from "./BeeMark.vue";
const epoch = ref(0);
const layer = ref<HTMLElement>(),
  canvas = ref<HTMLCanvasElement>();
let release: (() => void) | undefined;
let generation = 0;
const media = matchMedia("(prefers-reduced-motion: reduce)");
import { constrained as lite } from "@/composables/motion";
function move(e: PointerEvent) {
  if (e.pointerType === "mouse" && layer.value)
    layer.value.style.transform =
      "translate3d(" +
      (e.clientX / innerWidth - 0.5) * 12 +
      "px," +
      (e.clientY / innerHeight - 0.5) * 10 +
      "px,0)";
}
function stop() {
  generation++;
  release?.();
  release = undefined;
  window.removeEventListener("pointermove", move);
  if (layer.value) layer.value.style.transform = "";
}
async function start() {
  stop();
  if (lite || media.matches) return;
  const id = generation;
  epoch.value++;
  await nextTick();
  if (id !== generation) return;
  window.addEventListener("pointermove", move, { passive: true });
  try {
    // Leave the first paint and initial input handling free of GPU setup.
    await new Promise<void>(resolve => {
      if ("requestIdleCallback" in window) requestIdleCallback(()=>resolve(), {timeout: 1200});
      else setTimeout(resolve, 80);
    });
    if (!canvas.value || generation !== id) return;
    const { createFibres } = await import("./fibres");
    if (canvas.value && generation === id) release = createFibres(canvas.value);
  } catch {
    /* The photograph remains available without GPU support. */
  }
}
onMounted(() => {
  media.addEventListener("change", start);
});
onBeforeUnmount(() => {
  media.removeEventListener("change", start);
  stop();
});
</script>
<template>
  <div class="silk-stage" :class="{ lite }">
    <div ref="layer" class="silk-layer">
      <img
        src="@/assets/silk.webp"
        fetchpriority="high"
        alt="琥珀色精华凝在起伏的栗棕发丝上"
        @load="start"
      />
      <canvas :key="epoch" ref="canvas" aria-hidden="true"></canvas>
      <span class="drop"></span><span class="drop small"></span>
    </div>
    <RouterLink class="guide-bee" to="/advisor" aria-label="向小蜜咨询洗护问题"
      ><BeeMark
    /></RouterLink>
  </div>
</template>
<style scoped>
.silk-stage {
  position: absolute;
  right: 0;
  bottom: 0;
  width: 79%;
  aspect-ratio: 1.5;
  pointer-events: none;
}
.silk-layer {
  position: absolute;
  inset: -8px;
  transition: transform 1s ease-out;
  mask-image:
    linear-gradient(to right, transparent, #000 35%),
    linear-gradient(transparent, #000 10%);
  mask-composite: intersect;
}
img,
canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}
canvas {
  opacity: 0.76;
}
.guide-bee {
  position: absolute;
  pointer-events: auto;
  width: 6%;
  min-width: 46px;
  top: 28%;
  left: 48%;
  filter: drop-shadow(0 6px 6px #89511c33);
  animation: float 4s ease-in-out infinite;
}
.guide-bee svg {
  transform: rotate(24deg);
  transition: transform 0.45s;
}
.guide-bee:hover svg {
  transform: rotate(-8deg) scale(1.16);
}
.drop {
  position: absolute;
  left: 43%;
  top: 49%;
  width: 4%;
  aspect-ratio: 1;
  border-radius: 50%;
  background:
    radial-gradient(circle at 28% 23%, #fff 4%, transparent 12%),
    radial-gradient(
      circle at 60% 70%,
      #fff9d6 4%,
      #ffce635e 32%,
      #b67118aa 68%,
      #ffde8e 76%
    );
  box-shadow:
    inset -2px -2px 3px #fff8ca,
    0 7px 10px #9d622322;
  animation: float 5s ease-in-out infinite;
}
.small {
  width: 1.7%;
  top: 45%;
  left: 48%;
  animation-delay: -2s;
}
.lite * {
  animation: none;
}
@keyframes float {
  50% {
    translate: 0 -8px;
  }
}
@media (max-width: 740px) {
  .silk-stage {
    width: 125%;
  }
  .silk-layer {
    mask-image: linear-gradient(transparent, #000 24%);
  }
  .guide-bee {
    top: 18%;
    left: 49%;
  }
}
@media (orientation: landscape) and (max-height: 500px) and (max-width: 960px) {
  .silk-stage { width: 74%; }
  .silk-layer { mask-image: linear-gradient(90deg, transparent, black 48%); }
}
</style>
