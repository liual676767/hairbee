<script setup lang="ts">
import { LoaderCircle, Check, TriangleAlert } from "lucide-vue-next";
import BeeAction from "./BeeAction.vue";
defineProps<{
  kind: "loading" | "skeleton" | "empty" | "error" | "success";
  text: string;
  action?: string;
}>();
defineEmits<{ action: [] }>();
</script>
<template>
  <div
    class="bee-state"
    :class="kind"
    :role="kind === 'error' ? 'alert' : 'status'"
  >
    <LoaderCircle v-if="kind === 'loading'" aria-hidden="true" />
    <Check v-if="kind === 'success'" aria-hidden="true" />
    <TriangleAlert v-if="kind === 'error'" aria-hidden="true" />
    <span>{{ text }}</span>
    <slot />
    <BeeAction v-if="action" secondary type="button" @click="$emit('action')">{{
      action
    }}</BeeAction>
  </div>
</template>
<style scoped>
.bee-state {
  display: grid;
  justify-items: center;
  gap: 12px;
  padding: 24px;
  text-align: center;
  color: var(--bee-muted);
  overflow-wrap: anywhere;
  animation: appear var(--bee-normal) var(--bee-ease);
}
.loading svg {
  animation: spin 900ms linear infinite;
}
.error {
  color: #963929;
}
.success {
  color: #40624d;
}
.skeleton:before {
  content: "";
  width: 100%;
  height: 4em;
  border-radius: var(--bee-radius);
  background: var(--bee-sand);
  animation: pulse 1000ms ease-in-out infinite alternate;
}
@keyframes appear {
  from {
    opacity: 0;
    translate: 0 4px;
  }
}
@keyframes spin {
  to {
    rotate: 360deg;
  }
}
@keyframes pulse {
  to {
    opacity: 0.45;
  }
}
</style>
