<script setup lang="ts">
withDefaults(
  defineProps<{
    variant?: 'brand' | 'gold' | 'green' | 'gray'
    /** 新增：sm=11px（标签/角标） md=12px（说明性标签），默认 sm */
    size?: 'sm' | 'md'
    /** 新增：仅描边 */
    plain?: boolean
  }>(),
  { variant: 'brand', size: 'sm', plain: false }
)
</script>

<template>
  <text
    class="hb-tag"
    :class="[
      variant !== 'brand' ? `hb-tag--${variant}` : '',
      `hb-tag--${size}`,
      { 'hb-tag--plain': plain }
    ]"
  ><slot /></text>
</template>
