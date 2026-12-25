<script setup lang="ts">
import { goTab } from '@/router/navigation'
import type { TabKey } from '@/types'

defineProps<{ active: TabKey }>()

const tabs: Array<{ key: TabKey; label: string; icon: string }> = [
  { key: 'home', label: '首页', icon: 'home' },
  { key: 'recommend', label: '推荐', icon: 'gift' },
  { key: 'detect', label: '检测', icon: 'scan' },
  { key: 'report', label: '报告', icon: 'list' },
  { key: 'mine', label: '我的', icon: 'person' }
]

function onTap(key: TabKey) {
  goTab(key)
}
</script>

<template>
  <view class="hb-tabbar hb-fixed-width">
    <view class="hb-tabbar__inner">
      <view
        v-for="tab in tabs"
        :key="tab.key"
        class="hb-tabbar__item"
        :class="{ 'hb-tabbar__item--center': tab.key === 'detect', 'hb-tabbar__item--active': active === tab.key }"
        @click="onTap(tab.key)"
      >
        <template v-if="tab.key === 'detect'">
          <view class="hb-tabbar__scan">
            <uni-icons type="scan" size="26" color="currentColor" />
          </view>
          <text class="hb-tabbar__label hb-tabbar__label--center" :class="{ 'hb-tabbar__label--active': active === 'detect' }">
            {{ tab.label }}
          </text>
        </template>
        <template v-else>
          <view class="hb-tabbar__icon" :class="{ 'hb-tabbar__icon--active': active === tab.key }">
            <uni-icons :type="tab.icon" size="22" color="currentColor" />
          </view>
          <text class="hb-tabbar__label" :class="{ 'hb-tabbar__label--active': active === tab.key }">
            {{ tab.label }}
          </text>
        </template>
      </view>
    </view>
    <view class="hb-tabbar__safe" />
  </view>
</template>

<style lang="scss" scoped>
.hb-tabbar {
  position: fixed;
  left: 0;
  bottom: 0;
  width: 100%;
  z-index: 60;
  background: var(--hb-surface);
  border-top: 1px solid var(--hb-line);
  box-shadow: var(--hb-shadow-card);
}

.hb-tabbar__inner {
  height: var(--hb-tabbar-height);
  display: flex;
  flex-direction: row;
  align-items: flex-end;
  padding-bottom: 4px;
}

.hb-tabbar__item {
  flex: 1;
  height: 56px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  position: relative;
  transition: transform var(--hb-motion-fast) var(--hb-motion-ease);
}

.hb-tabbar__item:active {
  transform: scale(0.96);
}

.hb-tabbar__item--center {
  justify-content: flex-end;
  padding-bottom: 2px;
  padding-top: 24px;
}

/* 契约 §1.8：纯色 primary 令牌 + shadow-float，去掉两层渐变与 3px 白边 */
.hb-tabbar__scan {
  position: absolute;
  top: -18px;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: var(--hb-primary);
  color: var(--hb-surface);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: var(--hb-shadow-float);
}

.hb-tabbar__icon {
  color: var(--hb-text-3);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: color var(--hb-motion-fast) var(--hb-motion-ease);
}

.hb-tabbar__icon--active {
  color: var(--hb-primary-dark);
}

.hb-tabbar__label {
  font-size: var(--hb-font-xs);
  line-height: 1.2;
  color: var(--hb-text-3);
}

.hb-tabbar__label--active {
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.hb-tabbar__label--center {
  margin-top: 0;
}

.hb-tabbar__safe {
  height: env(safe-area-inset-bottom);
  background: var(--hb-surface);
}

@media (prefers-reduced-motion: reduce) {
  .hb-tabbar__item {
    transition: none;
  }
  .hb-tabbar__item:active {
    transform: none;
  }
}
</style>
