<script setup lang="ts">
import { dismissToast, toasts } from '../stores/ui'
import AppIcon from './AppIcon.vue'
</script>

<template>
  <Teleport to="body">
    <div class="toast-host" aria-live="polite">
      <div v-for="item in toasts" :key="item.id" class="toast-item" :class="item.type" @click="dismissToast(item.id)">
        <AppIcon :name="item.type === 'success' ? 'check-circle' : item.type === 'error' ? 'alert' : 'info'" :size="17" />
        <span>{{ item.message }}</span>
      </div>
    </div>
  </Teleport>
</template>
