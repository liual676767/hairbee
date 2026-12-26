<script setup lang="ts">
import { ref, watch } from "vue";
const props = defineProps<{
  src: string;
  alt: string;
  width: number;
  height: number;
  priority?: boolean;
}>();
const status = ref("pending"),
  attempt = ref(0);
watch(
  () => props.src,
  () => (status.value = "pending"),
);
</script>
<template>
  <div class="bee-image" :style="{ aspectRatio: width + '/' + height }">
    <img
      v-if="status !== 'error'"
      :key="src + ':' + attempt"
      :src="src"
      :alt="alt"
      :width="width"
      :height="height"
      :loading="priority ? 'eager' : 'lazy'"
      :fetchpriority="priority ? 'high' : 'auto'"
      decoding="async"
      :class="{ loaded: status === 'loaded' }"
      @load="status = 'loaded'"
      @error="status = 'error'"
    />
    <button
      v-else
      type="button"
      @click="
        attempt++;
        status = 'pending';
      "
    >
      {{ alt }} · 加载失败，重试
    </button>
  </div>
</template>
<style scoped>
.bee-image {
  display: grid;
  place-items: center;
  position: relative;
  background: var(--bee-sand);
  overflow: hidden;
  border-radius: var(--bee-radius);
}
img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  opacity: 0;
  transition: opacity var(--bee-slow) var(--bee-ease);
}
.loaded {
  opacity: 1;
}
button {
  padding: 12px;
  min-height: 44px;
  overflow-wrap: anywhere;
  color: var(--bee-bronze);
}
</style>
