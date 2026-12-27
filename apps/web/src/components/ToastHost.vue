<script setup lang="ts">
import { Check, Info, TriangleAlert } from "lucide-vue-next";
import { useToast } from "@/composables/useToast";

const { toasts } = useToast();
</script>

<template>
  <Teleport to="body">
    <div class="toast-host" role="status" aria-live="polite">
      <TransitionGroup name="toast">
        <div
          v-for="item in toasts"
          :key="item.id"
          class="toast"
          :class="`toast--${item.tone}`"
        >
          <Check
            v-if="item.tone === 'success'"
            :size="14"
            :stroke-width="2.6"
          />
          <TriangleAlert
            v-else-if="item.tone === 'warn'"
            :size="14"
            :stroke-width="2.4"
          />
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
  border-radius: 12px;
  background: var(--hb-ink-deep);
  color: var(--hb-bg);
  font-size: var(--hb-font-sm);
  font-weight: 500;
  line-height: 1.4;
  overflow-wrap: anywhere;
  text-align: center;
  box-shadow: var(--hb-shadow-float);
}

.toast svg {
  flex-shrink: 0;
  color: var(--hb-accent);
}

.toast--success svg {
  color: #bdddc4;
}
.toast--warn svg {
  color: var(--hb-secondary);
}

.toast-enter-active,
.toast-leave-active {
  transition:
    opacity var(--hb-motion-base) var(--hb-motion-ease),
    transform var(--hb-motion-slow) var(--hb-motion-ease);
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(-10px) scale(0.95);
}
</style>
