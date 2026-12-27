<script setup lang="ts">
import { ArrowRight } from "lucide-vue-next";
defineProps<{
  to?: string;
  secondary?: boolean;
  busy?: boolean;
  disabled?: boolean;
}>();
</script>
<template>
  <component
    :is="to && !busy && !disabled ? 'router-link' : 'button'"
    :to="busy || disabled ? undefined : to"
    :disabled="busy || disabled || undefined"
    :aria-busy="busy || undefined"
    class="bee-action"
    :class="{ secondary }"
  >
    <template v-if="busy">处理中…</template><slot v-else /><ArrowRight
      v-if="!secondary && !busy"
      :size="18"
    />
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
.bee-action:disabled {
  cursor: not-allowed;
  opacity: 0.62;
}
.bee-action:not(:disabled):hover {
  box-shadow: var(--bee-shadow);
  transform: translateY(-2px);
}
.bee-action:not(:disabled):active {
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
