<script setup lang="ts">
defineProps<{ label: string }>();
</script>
<template>
  <div>
    <div class="kicker">{{ label }}</div>
    <h2><slot /></h2>
  </div>
</template>
<style scoped>
.kicker {
  display: flex;
  gap: 14px;
  align-items: center;
  letter-spacing: 0.14em;
  color: var(--bee-bronze);
  font-size: var(--bee-small);
  margin-bottom: 18px;
}
.kicker:before {
  content: "";
  width: 34px;
  height: 1px;
  background: var(--bee-gold);
}
h2 {
  font: normal var(--bee-h2) / var(--bee-tight) var(--bee-display);
}
</style>
