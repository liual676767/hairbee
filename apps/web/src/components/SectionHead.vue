<script setup lang="ts">
import { ChevronRight } from "lucide-vue-next";

defineProps<{
  eyebrow?: string;
  title: string;
  sub?: string;
  actionText?: string;
}>();
const emit = defineEmits<{ (e: "action"): void }>();
</script>

<template>
  <div class="sec-head">
    <div class="sec-head__main">
      <span v-if="eyebrow" class="eyebrow sec-head__eyebrow">{{ eyebrow }}</span>
      <h2 class="sec-head__title">{{ title }}</h2>
      <p v-if="sub" class="sec-head__sub">{{ sub }}</p>
    </div>
    <button v-if="actionText" type="button" class="sec-head__action" @click="emit('action')">
      {{ actionText }}
      <ChevronRight :size="14" :stroke-width="2" />
    </button>
    <slot name="right" />
  </div>
</template>

<style scoped>
.sec-head__eyebrow {
  margin-bottom: 6px;
}
</style>
