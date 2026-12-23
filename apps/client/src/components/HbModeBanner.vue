<script setup lang="ts">
import { useAppStore } from '@/stores/app'
import { go } from '@/router/navigation'

withDefaults(defineProps<{ text?: string; linkText?: string; to?: string }>(), {
  text: '演示模式 · 当前展示演示数据',
  linkText: '模式说明',
  to: '/pages/mine/settings'
})

const appStore = useAppStore()
</script>

<template>
  <view v-if="appStore.isDemoMode" class="hb-mode-banner">
    <view class="hb-row hb-gap-2">
      <view class="hb-mode-banner__dot" />
      <text class="hb-mode-banner__text">{{ text }}</text>
    </view>
    <text class="hb-mode-banner__link" @click="go(to)">{{ linkText }}</text>
  </view>
</template>

<style lang="scss" scoped>
.hb-mode-banner {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  margin-bottom: 12px;
  border-radius: 12px;
  background: #fff6e3;
  border: 1px solid rgba(243, 184, 75, 0.35);
}

.hb-mode-banner__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--hb-accent);
  flex-shrink: 0;
}

.hb-mode-banner__text {
  font-size: 12px;
  color: #7c5206;
  font-weight: 500;
}

.hb-mode-banner__link {
  font-size: 12px;
  color: #8a5a00;
  text-decoration: underline;
  flex-shrink: 0;
  padding-left: 8px;
}
</style>
