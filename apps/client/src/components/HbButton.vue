<script setup lang="ts">
type Variant = 'primary' | 'secondary' | 'soft' | 'ghost' | 'gold' | 'danger'
type Size = 'lg' | 'md' | 'sm'

const props = withDefaults(
  defineProps<{
    variant?: Variant
    size?: Size
    block?: boolean
    disabled?: boolean
    loading?: boolean
    icon?: string
    iconRight?: string
  }>(),
  { variant: 'primary', size: 'lg', block: true, disabled: false, loading: false, icon: '', iconRight: '' }
)

const emit = defineEmits<{ (e: 'click', event: any): void }>()

/** 图标颜色跟随按钮文字色（currentColor 兼容小程序内联样式不解析 var() 的情况） */
const iconColor = 'currentColor'

function onTap(event: any) {
  if (props.disabled || props.loading) return
  emit('click', event)
}
</script>

<template>
  <button
    class="hb-btn hb-press"
    :class="[`hb-btn--${variant}`, `hb-btn--${size}`, { 'hb-btn--block': block, 'hb-btn--disabled': disabled || loading }]"
    :disabled="disabled || loading"
    hover-class="none"
    @click="onTap"
  >
    <view v-if="loading" class="hb-btn__spinner" />
    <uni-icons v-else-if="icon" :type="icon" size="17" :color="iconColor" />
    <text class="hb-btn__text"><slot /></text>
    <uni-icons v-if="iconRight && !loading" :type="iconRight" size="16" :color="iconColor" />
  </button>
</template>

<style lang="scss" scoped>
/* 契约 §1.2：primary 改为纯色 primary 令牌（渐变只留给 Hero，单屏一个主角） */
.hb-btn {
  display: inline-flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 0 20px;
  border-radius: var(--hb-radius-pill);
  font-family: var(--hb-font);
  font-weight: 600;
  line-height: 1;
  border: none;
  margin: 0;
  transition: transform var(--hb-motion-fast) var(--hb-motion-ease), opacity var(--hb-motion-fast) var(--hb-motion-ease),
    background var(--hb-motion-fast) var(--hb-motion-ease);
  min-height: 44px; /* 触控红线（DESIGN_BASELINE §5.1） */
}

.hb-btn::after {
  border: none;
}

.hb-btn--block {
  display: flex;
  width: 100%;
}

.hb-btn--lg {
  height: 50px;
  min-height: 50px;
  font-size: var(--hb-font-lg);
}

.hb-btn--md {
  height: 42px;
  min-height: 42px;
  font-size: var(--hb-font-base);
}

.hb-btn--sm {
  height: 34px;
  min-height: 34px;
  font-size: var(--hb-font-sm);
  padding: 0 14px;
}

.hb-btn--primary {
  background: var(--hb-primary);
  color: var(--hb-surface);
  border: none;
}

.hb-btn--secondary {
  background: var(--hb-surface);
  color: var(--hb-primary-dark);
  border: 1px solid var(--hb-primary);
}

.hb-btn--soft {
  background: var(--hb-primary-soft);
  color: var(--hb-primary-dark);
  border: none;
}

.hb-btn--ghost {
  background: transparent;
  color: var(--hb-text-2);
  border: 1px solid var(--hb-line);
}

.hb-btn--gold {
  background: var(--hb-accent-soft);
  color: var(--hb-warning-ink);
  border: none;
}

.hb-btn--danger {
  background: var(--hb-danger);
  color: var(--hb-surface);
  border: none;
}

.hb-btn--disabled {
  opacity: 0.45;
}

.hb-btn:active {
  transform: scale(0.98);
  opacity: 0.9;
}

.hb-btn__text {
  color: inherit;
  font-size: inherit;
  font-weight: inherit;
  line-height: 1.2;
}

.hb-btn__spinner {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.45);
  border-top-color: var(--hb-surface);
  animation: hbSpin 0.8s linear infinite;
}

.hb-btn--secondary .hb-btn__spinner,
.hb-btn--soft .hb-btn__spinner,
.hb-btn--ghost .hb-btn__spinner,
.hb-btn--gold .hb-btn__spinner {
  border-color: rgba(200, 66, 98, 0.25);
  border-top-color: var(--hb-primary-dark);
}

.hb-btn--gold .hb-btn__spinner {
  border-color: rgba(243, 184, 75, 0.35);
  border-top-color: var(--hb-warning-ink);
}

.hb-btn--ghost .hb-btn__spinner {
  border-color: var(--hb-line);
  border-top-color: var(--hb-text-2);
}

@keyframes hbSpin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .hb-btn {
    transition: none;
  }
  .hb-btn:active {
    transform: none;
    opacity: 1;
  }
  .hb-btn__spinner {
    animation-duration: 1.6s;
  }
}
</style>
