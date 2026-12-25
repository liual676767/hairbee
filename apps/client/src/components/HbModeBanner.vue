<script setup lang="ts">
import { useAppStore } from '@/stores/app'
import { go } from '@/router/navigation'

withDefaults(defineProps<{ text?: string; linkText?: string; to?: string; fixed?: boolean }>(), {
  text: '演示模式 · 当前展示演示数据',
  linkText: '模式说明',
  to: '/pages/mine/settings',
  fixed: false
})

const appStore = useAppStore()
</script>

<template>
  <view v-if="appStore.isDemoMode" class="hb-mode-banner" :class="{ 'hb-mode-banner--fixed': fixed }">
    <view class="hb-row hb-gap-2 hb-mode-banner__main">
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
  gap: 8px;
  padding: 8px 12px;
  margin-bottom: 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
  border: 1px solid rgba(243, 184, 75, 0.35);
}

/* 吸顶：留在页面顶部，不遮挡内容（顶部留白由页面首个模块承担） */
.hb-mode-banner--fixed {
  position: sticky;
  top: 0;
  z-index: 30;
  backdrop-filter: none;
  box-shadow: var(--hb-shadow-card);
}

.hb-mode-banner__main {
  min-width: 0;
  flex: 1;
}

.hb-mode-banner__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--hb-accent);
  flex-shrink: 0;
}

.hb-mode-banner__text {
  font-size: var(--hb-font-sm);
  color: var(--hb-warning-ink);
  font-weight: 500;
  line-height: var(--hb-leading-base);
}

.hb-mode-banner__link {
  font-size: var(--hb-font-sm);
  color: var(--hb-warning-ink);
  text-decoration: underline;
  flex-shrink: 0;
  padding: 4px 0 4px 8px;
}
</style>
