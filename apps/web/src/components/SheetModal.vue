<script setup lang="ts">
import { onBeforeUnmount, watch } from "vue";
import { X } from "lucide-vue-next";

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title?: string;
    sub?: string;
    tall?: boolean;
  }>(),
  { title: "", sub: "", tall: false },
);

const emit = defineEmits<{ (e: "update:modelValue", value: boolean): void }>();

const close = () => emit("update:modelValue", false);

const onKeydown = (event: KeyboardEvent) => {
  if (event.key === "Escape") close();
};

watch(
  () => props.modelValue,
  (open) => {
    if (typeof document === "undefined") return;
    document.documentElement.style.overflow = open ? "hidden" : "";
    if (open) window.addEventListener("keydown", onKeydown);
    else window.removeEventListener("keydown", onKeydown);
  },
);

onBeforeUnmount(() => {
  if (typeof document !== "undefined") document.documentElement.style.overflow = "";
  window.removeEventListener("keydown", onKeydown);
});
</script>

<template>
  <Teleport to="body">
    <Transition name="sheet">
      <div v-if="modelValue" class="sheet-mask" role="presentation" @click.self="close">
        <section class="sheet" :class="{ 'sheet--tall': tall }" role="dialog" aria-modal="true" :aria-label="title || '弹层'">
          <div class="sheet__handle" aria-hidden="true"></div>
          <header v-if="title || $slots.header" class="sheet__head">
            <slot name="header">
              <div class="sheet__heading">
                <h2 class="sheet__title">{{ title }}</h2>
                <p v-if="sub" class="sheet__sub">{{ sub }}</p>
              </div>
            </slot>
            <button type="button" class="sheet__close" aria-label="关闭" @click="close">
              <X :size="18" :stroke-width="2.1" />
            </button>
          </header>
          <div class="sheet__body">
            <slot />
          </div>
          <footer v-if="$slots.footer" class="sheet__foot">
            <slot name="footer" />
          </footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.sheet-mask {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(34, 19, 12, 0.46);
  backdrop-filter: blur(5px);
  -webkit-backdrop-filter: blur(5px);
}

.sheet {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 480px;
  max-height: 86dvh;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-lg) var(--hb-radius-lg) 0 0;
  box-shadow: var(--hb-shadow-sheet);
  padding-bottom: env(safe-area-inset-bottom, 0px);
  overflow: hidden;
}

.sheet--tall {
  height: 86dvh;
}

.sheet__handle {
  width: 38px;
  height: 4px;
  border-radius: var(--hb-radius-pill);
  background: rgba(70, 42, 24, 0.18);
  margin: 10px auto 2px;
  flex-shrink: 0;
}

.sheet__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 20px 8px;
  flex-shrink: 0;
}

.sheet__heading {
  min-width: 0;
}

.sheet__title {
  font-family: var(--font-serif);
  font-size: var(--hb-font-xl);
  font-weight: 700;
  line-height: var(--hb-leading-tight);
  color: var(--ink);
}

.sheet__sub {
  margin-top: 4px;
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  color: var(--muted);
}

.sheet__close {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: var(--hb-radius-pill);
  background: var(--surface-3);
  color: var(--ink-2);
  flex-shrink: 0;
  transition: transform 0.18s var(--ease), background 0.18s ease;
}

.sheet__close:active {
  transform: scale(0.92);
}

.sheet__body {
  padding: 6px 20px 20px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.sheet__foot {
  padding: 12px 20px 16px;
  border-top: 1px solid var(--line);
  background: var(--hb-surface);
  flex-shrink: 0;
}

.sheet-enter-active,
.sheet-leave-active {
  transition: opacity 0.26s ease;
}

.sheet-enter-active .sheet,
.sheet-leave-active .sheet {
  transition: transform 0.34s var(--ease);
}

.sheet-enter-from,
.sheet-leave-to {
  opacity: 0;
}

.sheet-enter-from .sheet,
.sheet-leave-to .sheet {
  transform: translateY(100%);
}
</style>
