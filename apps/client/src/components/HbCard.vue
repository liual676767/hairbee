<script setup lang="ts">
withDefaults(
  defineProps<{
    variant?: 'default' | 'flat' | 'warm' | 'honey'
    padding?: string
  }>(),
  { variant: 'default', padding: '' }
)
</script>

<template>
  <view class="hb-card" :class="[variant !== 'default' ? `hb-card--${variant}` : '']" :style="padding ? { padding } : undefined">
    <slot />
  </view>
</template>
