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
          <view class="hb-tabbar__scan" :class="{ 'hb-tabbar__scan--active': active === 'detect' }">
            <uni-icons type="scan" size="26" color="#FFFFFF" />
          </view>
          <text class="hb-tabbar__label hb-tabbar__label--center" :class="{ 'hb-tabbar__label--active': active === 'detect' }">
            {{ tab.label }}
          </text>
        </template>
        <template v-else>
          <uni-icons
            :type="tab.icon"
            size="22"
            :color="active === tab.key ? '#C84262' : '#8D837C'"
          />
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
  background: rgba(255, 255, 255, 0.98);
  border-top: 1px solid var(--hb-line);
  box-shadow: 0 -2px 16px rgba(41, 36, 33, 0.05);
}

.hb-tabbar__inner {
  height: 62px;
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
  transition: transform 150ms ease;
}

.hb-tabbar__item:active {
  transform: scale(0.96);
}

.hb-tabbar__item--center {
  justify-content: flex-end;
  padding-bottom: 2px;
}

.hb-tabbar__scan {
  position: absolute;
  top: -18px;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: linear-gradient(135deg, #ef627d 0%, #c84262 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 20px rgba(239, 98, 125, 0.32);
  border: 3px solid #fff9f5;
}

.hb-tabbar__scan--active {
  background: linear-gradient(135deg, #c84262 0%, #a83350 100%);
}

.hb-tabbar__label {
  font-size: 11px;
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

.hb-tabbar__item--center {
  padding-top: 24px;
}

.hb-tabbar__safe {
  height: env(safe-area-inset-bottom);
  background: #fff;
}
</style>
