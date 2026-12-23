<script setup lang="ts">
withDefaults(defineProps<{ variant?: 'brand' | 'gold' | 'green' | 'gray' }>(), { variant: 'brand' })
</script>

<template>
  <text class="hb-tag" :class="variant !== 'brand' ? `hb-tag--${variant}` : ''"><slot /></text>
</template>
