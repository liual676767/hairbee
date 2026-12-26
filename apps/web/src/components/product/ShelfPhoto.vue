<script setup lang="ts">
import { computed, ref } from "vue";
import type { Product } from "@/types";
import { demo, lite } from "./shelf";
const props = defineProps<{ p: Product; gallery?: boolean }>();
const assets = import.meta.glob<string>("../../assets/shelf/*.webp", {
  eager: true,
  import: "default",
});
const top = ref(false),
  zoom = ref(false),
  failed = ref(""),
  origin = ref("50% 50%");
const url = computed(() =>
  demo
    ? assets[
        "../../assets/shelf/" + props.p.id + (top.value ? "-top" : "") + ".webp"
      ]
    : "",
);
function point(e: MouseEvent) {
  if (!props.gallery || (!e.detail && e.type === "click")) return;
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
  origin.value =
    ((e.clientX - r.left) * 100) / r.width +
    "% " +
    ((e.clientY - r.top) * 100) / r.height +
    "%";
}
</script>
<template>
  <div class="photo">
    <component
      :is="gallery ? 'button' : 'div'"
      v-if="url && failed !== url"
      class="frame"
      :class="{ zoom, gallery, light: lite }"
      :aria-label="gallery ? (zoom ? '还原图片' : '局部放大') : undefined"
      @mousemove="point"
      @click="gallery && (point($event), (zoom = !zoom))"
    >
      <Transition name="angle" mode="out-in"
        ><img
          :key="url"
          :src="url"
          :alt="p.name + (top ? '俯拍' : '正面') + '概念图'"
          :style="{ transformOrigin: origin }"
          @error="failed = url"
      /></Transition>
    </component>
    <div v-else class="blank">{{ p.brand }} · 图片暂缺</div>
    <div class="angles" v-if="gallery && url">
      <button
        v-for="(label, i) in ['正面', '俯拍细节']"
        :key="label"
        :aria-pressed="top === !!i"
        @click="
          top = !!i;
          zoom = false;
          failed = '';
        "
      >
        {{ label }}</button
      ><span>{{
        failed === url ? "切换重试" : zoom ? "点击还原" : "点击局部放大"
      }}</span>
    </div>
  </div>
</template>
<style scoped>
.frame,
.blank {
  display: grid;
  width: 100%;
  aspect-ratio: 1;
  overflow: hidden;
  place-items: center;
  background: var(--bee-sand);
  border-radius: var(--bee-radius);
}
img {
  width: 100%;
  transition:
    transform 0.55s var(--bee-ease),
    opacity 0.22s;
}
.gallery {
  cursor: zoom-in;
}
.frame.zoom {
  cursor: zoom-out;
}
.zoom img {
  transform: scale(2.2);
}
.angle-enter-from,
.angle-leave-to {
  opacity: 0;
}
.angles {
  display: flex;
  gap: 16px;
  align-items: center;
  font-size: 13px;
  color: var(--bee-muted);
}
.angles span {
  margin-left: auto;
}
.angles button {
  min-height: 44px;
  border-bottom: 2px solid transparent;
}
.angles [aria-pressed="true"] {
  border-color: var(--bee-gold);
  color: var(--bee-ink);
}
@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .frame:not(.zoom, .light):hover img {
    transform: scale(1.045);
  }
}
.light img {
  transition: none;
}
</style>
