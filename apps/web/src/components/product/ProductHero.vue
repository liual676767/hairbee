<script setup lang="ts">
import { Sparkles } from "lucide-vue-next";
import ProductVisual from "@/components/ProductVisual.vue";
import type { Product } from "@/types";

withDefaults(
  defineProps<{
    product: Product;
    fitScore?: number;
    inTopThree?: boolean;
  }>(),
  { fitScore: 0, inTopThree: false },
);
</script>

<template>
  <section class="pd-hero page-pad">
    <div class="pd-hero__stage">
      <ProductVisual :product="product" variant="hero" />
      <span v-if="fitScore" class="pd-hero__match">
        <Sparkles :size="12" :stroke-width="2.2" />
        匹配度 <b class="num">{{ fitScore }}%</b>
      </span>
      <span v-if="inTopThree" class="pd-hero__top">小蜜推荐</span>
    </div>
  </section>
</template>

<style scoped>
.pd-hero {
  padding-top: 4px;
}

.pd-hero__stage {
  position: relative;
  height: 330px;
  border-radius: 30px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.72);
  box-shadow: 0 30px 54px -34px rgba(120, 70, 36, 0.52);
  background: var(--surface-2);
}

.pd-hero__match {
  position: absolute;
  left: 14px;
  top: 14px;
  z-index: 4;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(255, 252, 246, 0.9);
  border: 1px solid rgba(255, 255, 255, 0.8);
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-2);
  backdrop-filter: blur(10px);
  box-shadow: 0 8px 18px -12px rgba(80, 44, 20, 0.45);
}

.pd-hero__match svg {
  color: var(--rose);
}

.pd-hero__match b {
  font-size: 15px;
  font-weight: 700;
  color: var(--rose-deep);
}

.pd-hero__top {
  position: absolute;
  right: 14px;
  top: 14px;
  z-index: 4;
  padding: 6px 11px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.82);
  color: var(--hb-accent-soft);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.08em;
  backdrop-filter: blur(8px);
}
</style>
