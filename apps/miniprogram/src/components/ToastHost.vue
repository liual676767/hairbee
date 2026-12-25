<script setup lang="ts">

import { useToast } from "@/composables/useToast";

const { toasts } = useToast();
</script>

<template>
  
    <view class="toast-host">
      
        <view v-for="item in toasts" :key="item.id" class="toast" :class="`toast--${item.tone}`">
          <HbIcon name="check" v-if="item.tone === 'success'" :size="14"   / color="honeylight" />
          <HbIcon name="triangle-alert" v-else-if="item.tone === 'warn'" :size="14"   / color="warn" />
          <HbIcon name="info" v-else :size="14"   / color="honeylight" />
          <text>{{ item.text }}</text>
        </view>
      
    </view>
  
</template>

<style scoped>
.toast-host {
  position: fixed;
  top: calc(env(safe-area-inset-top, 0px) + 16px);
  left: 50%;
  transform: translateX(-50%);
  z-index: 160;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: min(100%, 480px);
  padding: 0 18px;
  pointer-events: none;
}

.toast {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  max-width: 100%;
  padding: 10px 16px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.93);
  color: #fff7ec;
  font-size: 12.5px;
  font-weight: 500;
  line-height: 1.4;
  text-align: center;
  box-shadow: 0 16px 34px -14px rgba(44, 26, 17, 0.6);

}



.toast-enter-active,
.toast-leave-active {
  transition: opacity 0.24s ease, transform 0.26s var(--ease);
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(-10px) scale(0.95);
}
</style>

