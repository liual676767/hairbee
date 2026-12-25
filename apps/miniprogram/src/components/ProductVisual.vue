<script setup lang="ts">
import type { Product } from "@/types";

withDefaults(
  defineProps<{
    product: Product;
    variant?: "card" | "hero" | "mini";
  }>(),
  { variant: "card" },
);
</script>

<template>
  <view class="pv" :class="`pv--${variant}`">
    <view class="pv__halo"></view>
    <view v-if="variant === 'hero'" class="pv__ring"></view>
    <image class="pv__bottle" :src="`/static/products/${product.id}.png`" mode="aspectFit" />
  </view>
</template>

<style scoped>
.pv {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  overflow: hidden;
  border-radius: inherit;
  background: linear-gradient(152deg, #F7ECE4 0%, #EBD8CC 100%);
}
.pv__halo {
  position: absolute;
  top: 9%;
  left: 12%;
  width: 76%;
  aspect-ratio: 1;
  border-radius: 50%;
  background: radial-gradient(circle at 50% 46%, rgba(255, 250, 240, 0.9) 0%, rgba(255, 255, 255, 0) 68%);
  z-index: 0;
}
.pv__ring {
  position: absolute;
  top: 4%;
  left: 5%;
  width: 90%;
  aspect-ratio: 1;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.55);
  z-index: 0;
}
.pv__bottle {
  position: relative;
  z-index: 1;
  width: 86%;
  height: 92%;
}
.pv--card .pv__bottle { width: 90%; height: 94%; }
.pv--hero .pv__bottle { width: 76%; height: 88%; }
.pv--mini .pv__bottle { width: 88%; height: 94%; }
</style>
