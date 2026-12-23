<script setup lang="ts">
import BottomNav from './components/BottomNav.vue'
import ToastHost from './components/ToastHost.vue'
</script>

<template>
  <div class="app-frame">
    <router-view v-slot="{ Component }">
      <transition name="fade" mode="out-in">
        <component :is="Component" />
      </transition>
    </router-view>
  </div>
  <BottomNav />
  <ToastHost />
</template>
