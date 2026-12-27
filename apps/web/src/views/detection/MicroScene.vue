<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch } from "vue";
import { gsap } from "gsap";
const props = defineProps<{ step: number; paused: boolean }>();
const field = ref<HTMLElement>();
const points = [
  [141, 344],
  [274, 264],
  [377, 275],
  [478, 187],
  [596, 169],
  [697, 90],
];
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
const limited =
  navigator.hardwareConcurrency <= 4 ||
  ((navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 8) <= 4;
let ctx: ReturnType<typeof gsap.context> | undefined;
function motion() {
  ctx?.revert();
  if (props.paused || limited || reduce.matches || document.hidden) return;
  ctx = gsap.context(() => {
    gsap.to(".fibre", {
      scale: 1.09,
      xPercent: 1.5,
      duration: 9,
      yoyo: true,
      repeat: -1,
      ease: "sine.inOut",
    });
    gsap.to(".beam", {
      x: 700,
      y: -325,
      duration: 3.6,
      repeat: -1,
      yoyo: true,
      ease: "sine.inOut",
    });
    gsap.to(".dust", {
      x: 95,
      y: -52,
      opacity: 0,
      stagger: { each: 0.14, repeat: -1 },
      duration: 3,
      ease: "sine.inOut",
    });
  }, field.value);
}
watch(() => props.paused, motion, { flush: "post" });
onMounted(() => {
  motion();
  reduce.addEventListener("change", motion);
  document.addEventListener("visibilitychange", motion);
});
onBeforeUnmount(() => {
  ctx?.revert();
  reduce.removeEventListener("change", motion);
  document.removeEventListener("visibilitychange", motion);
});
</script>
<template>
  <div ref="field" class="scene" aria-hidden="true">
    <div class="fibre" />
    <svg viewBox="0 0 800 480" preserveAspectRatio="xMidYMid slice">
      <defs>
        <linearGradient id="lab-light">
          <stop stop-color="#ffda86" stop-opacity="0" />
          <stop offset=".76" stop-color="#ffe6a8" stop-opacity=".28" />
          <stop offset="1" stop-color="#ffe6a8" stop-opacity="0" />
        </linearGradient>
      </defs>
      <g v-if="!paused">
        <g class="beam">
          <g transform="translate(40 420) rotate(-30)">
            <rect
              x="-68"
              y="-400"
              width="90"
              height="800"
              fill="url(#lab-light)"
            />
            <path d="M0 -400V400" stroke="#fff0bc" stroke-opacity=".8" />
          </g>
        </g>
        <circle
          v-for="i in 24"
          :key="i"
          class="dust"
          :cx="(i * 139) % 780"
          :cy="(i * 53) % 460"
          :r="(i % 3) + 0.75"
          fill="#ffdc90"
        />
      </g>
      <polyline
        :points="points.join(' ')"
        stroke="#ffebba"
        stroke-width="1"
        stroke-dasharray="4 6"
        fill="none"
      />
      <g
        v-for="([x, y], i) of points"
        :key="i"
        :transform="'translate(' + x + ',' + y + ')'"
      >
        <circle
          r="5"
          :fill="i <= step ? '#ffda86' : '#573012'"
          stroke="white"
        />
        <g v-if="i === step" stroke="#fff3cb" fill="none">
          <circle r="26" />
          <circle r="38" stroke-dasharray="1 6" stroke-width="4" />
          <path d="M-48 0h12M36 0h12M0 36v12M0 -48v12" />
        </g>
      </g>
    </svg>
    <span>HAIRBEE　 /　 MICRO STUDY</span><small>微距创意示意</small>
  </div>
</template>
<style scoped>
.scene {
  position: relative;
  overflow: hidden;
  border-radius: 6px;
  background: #210e04;
  aspect-ratio: 1.35;
}
.fibre,
svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}
.fibre {
  background: url("@/assets/micro.webp") center/cover;
}
span,
small {
  position: absolute;
  left: 6%;
  bottom: 6%;
  color: #fff5d9;
  font: 12px Georgia;
  letter-spacing: 0.12em;
  text-shadow: 0 1px 4px #120500;
}
small {
  left: auto;
  right: 6%;
  letter-spacing: 0;
}
@media (max-width: 960px) {
  .scene {
    height: clamp(155px, 29svh, 340px);
    aspect-ratio: auto;
  }
  span,
  small {
    font-size: 10px;
  }
}
</style>
