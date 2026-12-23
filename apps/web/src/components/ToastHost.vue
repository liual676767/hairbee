<script setup lang="ts">
import { Check, Info, TriangleAlert } from "lucide-vue-next";
import { useToast } from "@/composables/useToast";

const { toasts } = useToast();
</script>

<template>
  <Teleport to="body">
    <div class="toast-host" role="status" aria-live="polite">
      <TransitionGroup name="toast">
        <div v-for="item in toasts" :key="item.id" class="toast" :class="`toast--${item.tone}`">
          <Check v-if="item.tone === 'success'" :size="14" :stroke-width="2.6" />
          <TriangleAlert v-else-if="item.tone === 'warn'" :size="14" :stroke-width="2.4" />
          <Info v-else :size="14" :stroke-width="2.4" />
          <span>{{ item.text }}</span>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.toast-host {
  position: fixed;
  top: calc(env(safe-area-inset-top, 0px) + 16px);
  left: 50%;
  transform: translateX(-50%);
  z-index: 160;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: min(100%, 480px);
  padding: 0 18px;
  pointer-events: none;
}

.toast {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  max-width: 100%;
  padding: 10px 16px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.93);
  color: #fff7ec;
  font-size: 12.5px;
  font-weight: 500;
  line-height: 1.4;
  text-align: center;
  box-shadow: 0 16px 34px -14px rgba(44, 26, 17, 0.6);
  backdrop-filter: blur(10px);
}

.toast svg {
  flex-shrink: 0;
  color: #f6c96d;
}

.toast--warn svg {
  color: #ff9a86;
}

.toast-enter-active,
.toast-leave-active {
  transition: opacity 0.24s ease, transform 0.26s var(--ease);
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(-10px) scale(0.95);
}
</style>
