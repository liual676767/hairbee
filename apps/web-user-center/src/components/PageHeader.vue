<script setup lang="ts">
import { useRouter } from 'vue-router'
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ title: string; subtitle?: string; back?: boolean }>(), {
  subtitle: '',
  back: true,
})

const router = useRouter()

function goBack() {
  const state = window.history.state as { back?: string | null } | null
  if (state && state.back) router.back()
  else router.push('/')
}
</script>

<template>
  <header class="page-header">
    <button v-if="back" class="back-btn" type="button" aria-label="返回" @click="goBack">
      <AppIcon name="chevron-left" :size="20" />
    </button>
    <div class="header-titles">
      <h1>{{ title }}</h1>
      <p v-if="subtitle">{{ subtitle }}</p>
    </div>
    <div class="header-action">
      <slot name="right" />
    </div>
  </header>
</template>
