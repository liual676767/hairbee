<script setup lang="ts">
import { useMotionEnvironment } from "@/composables/motion";
import { useRoute } from "vue-router";
import TabBar from "@/components/TabBar.vue";
import ToastHost from "@/components/ToastHost.vue";

const route = useRoute();
useMotionEnvironment();
</script>

<template>
  <div
    class="app-frame"
    :class="{
      'bee-tabs':
        route.meta.tab ||
        ['checkin', 'detect-photo'].includes(String(route.name)),
    }"
  >
    <TabBar />
    <RouterView v-slot="{ Component, route: current }">
      <Transition name="bee-page" mode="out-in">
        <component :is="Component" :key="current.fullPath" />
      </Transition>
    </RouterView>
    <ToastHost />
  </div>
</template>
