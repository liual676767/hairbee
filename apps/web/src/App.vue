<script setup lang="ts">
import { computed } from "vue";
import { useRoute } from "vue-router";
import TabBar from "@/components/TabBar.vue";
import ToastHost from "@/components/ToastHost.vue";

const route = useRoute();
const showTab = computed(() => Boolean(route.meta.tab) && route.name !== "home");
</script>

<template>
  <div class="app-frame">
    <RouterView v-slot="{ Component, route: current }">
      <Transition name="page-fade" mode="out-in">
        <component :is="Component" :key="current.fullPath" />
      </Transition>
    </RouterView>
    <TabBar v-if="showTab" />
    <ToastHost />
  </div>
</template>
