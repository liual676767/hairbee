<script setup lang="ts">
import { computed } from 'vue'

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

const iconColor = computed(() => {
  if (props.variant === 'primary' || props.variant === 'danger') return '#FFFFFF'
  if (props.variant === 'gold') return '#6B4300'
  return '#C84262'
})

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
  transition: transform 150ms ease, opacity 150ms ease, background 150ms ease;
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
  font-size: 16px;
}

.hb-btn--md {
  height: 42px;
  font-size: 14px;
}

.hb-btn--sm {
  height: 34px;
  font-size: 13px;
  padding: 0 14px;
}

.hb-btn--primary {
  background: linear-gradient(135deg, #ef627d 0%, #c84262 100%);
  color: #ffffff;
}

.hb-btn--secondary {
  background: #ffffff;
  color: var(--hb-primary-dark);
  border: 1px solid rgba(239, 98, 125, 0.45);
}

.hb-btn--soft {
  background: rgba(239, 98, 125, 0.1);
  color: var(--hb-primary-dark);
}

.hb-btn--ghost {
  background: #ffffff;
  color: var(--hb-text-2);
  border: 1px solid var(--hb-line);
}

.hb-btn--gold {
  background: linear-gradient(135deg, #fdecc8 0%, #f7d58a 100%);
  color: #6b4300;
}

.hb-btn--danger {
  background: #c93d4f;
  color: #ffffff;
}

.hb-btn--disabled {
  opacity: 0.55;
}

.hb-btn:active {
  transform: scale(0.985);
  opacity: 0.92;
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
  border-top-color: #ffffff;
  animation: hbSpin 0.8s linear infinite;
}

.hb-btn--secondary .hb-btn__spinner,
.hb-btn--soft .hb-btn__spinner,
.hb-btn--ghost .hb-btn__spinner,
.hb-btn--gold .hb-btn__spinner {
  border-color: rgba(200, 66, 98, 0.25);
  border-top-color: var(--hb-primary-dark);
}

@keyframes hbSpin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .hb-btn__spinner {
    animation-duration: 1.6s;
  }
}
</style>
