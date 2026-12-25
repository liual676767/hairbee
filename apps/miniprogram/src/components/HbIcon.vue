<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(
  defineProps<{
    name: string;
    size?: number;
    color?: string;
    filled?: boolean;
  }>(),
  { size: 18, color: "ink", filled: false },
);

const src = computed(() => `/static/icons/${props.name}${props.filled ? "-filled" : ""}-${props.color}.png`);
const style = computed(() => ({ width: `${props.size}px`, height: `${props.size}px` }));
</script>

<template>
  <image class="hb-icon" :src="src" :style="style" mode="aspectFit" />
</template>

<style scoped>
.hb-icon {
  display: block;
  flex-shrink: 0;
}
</style>
