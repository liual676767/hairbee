<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ title?: string; message: string; retryText?: string }>(), {
  title: '加载失败',
  retryText: '重新加载',
})
defineEmits<{ (e: 'retry'): void }>()
</script>

<template>
  <div class="error-box" role="alert">
    <span class="icon-tile coral"><AppIcon name="alert" :size="21" /></span>
    <div class="strong">{{ title }}</div>
    <p class="muted small">{{ message }}</p>
    <button type="button" class="btn btn-soft btn-sm" @click="$emit('retry')">
      <AppIcon name="refresh" :size="15" />{{ retryText }}
    </button>
  </div>
</template>
