<script setup lang="ts">
import { ArrowRight } from "lucide-vue-next";
defineProps<{ to?: string; secondary?: boolean }>();
</script>
<template>
  <component
    :is="to ? 'router-link' : 'button'"
    :to="to"
    class="bee-action"
    :class="{ secondary }"
  >
    <slot /><ArrowRight v-if="!secondary" :size="18" />
  </component>
</template>
<style scoped>
.bee-action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  min-height: 54px;
  padding: 0 26px;
  border-radius: var(--bee-pill);
  background: var(--bee-ink);
  color: white;
  font-size: 15px;
  letter-spacing: 0.04em;
  transition:
    transform var(--bee-fast),
    box-shadow var(--bee-fast);
}
.secondary {
  background: transparent;
  color: var(--bee-ink);
  border: 1px solid #73553680;
  gap: 8px;
}
.bee-action:hover {
  box-shadow: var(--bee-shadow);
  transform: translateY(-2px);
}
.bee-action:active {
  transform: scale(0.96);
}
@media (max-width: 1000px) {
  .bee-action {
    font-size: 14px;
    min-height: 48px;
    padding: 0 18px;
    gap: 7px;
  }
}
</style>
