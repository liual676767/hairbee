<script setup lang="ts">
withDefaults(defineProps<{ rows?: number; variant?: 'card' | 'list' | 'hero' }>(), { rows: 3, variant: 'card' })
</script>

<template>
  <div class="loading-block" :class="variant" aria-label="加载中">
    <template v-if="variant === 'hero'">
      <div class="skeleton" style="height: 178px; border-radius: 26px" />
      <div class="loading-grid">
        <div v-for="n in 4" :key="n" class="skeleton" style="height: 74px; border-radius: 18px" />
      </div>
      <div class="skeleton" style="height: 120px; border-radius: 22px" />
    </template>
    <template v-else>
      <div v-for="n in rows" :key="n" class="skeleton" :style="{ height: variant === 'list' ? '58px' : '92px', borderRadius: variant === 'list' ? '14px' : '20px' }" />
    </template>
  </div>
</template>

<style scoped>
.loading-block {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.loading-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}
</style>
