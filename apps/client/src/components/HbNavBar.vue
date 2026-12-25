<script setup lang="ts">
import { computed } from 'vue'
import { back as goBack } from '@/router/navigation'

const props = withDefaults(
  defineProps<{
    title?: string
    brand?: boolean
    back?: boolean
    transparent?: boolean
    rightText?: string
  }>(),
  { title: '', brand: false, back: false, transparent: false, rightText: '' }
)

const emit = defineEmits<{ (e: 'right'): void }>()

/** 契约 §1.9：getSystemInfoSync 已废弃 → getWindowInfo，保留 try/catch 回退 0 */
const statusBarHeight = computed(() => {
  try {
    const info = uni.getWindowInfo()
    return info.statusBarHeight || 0
  } catch (e) {
    return 0
  }
})

function onBack() {
  goBack('/pages/home/index')
}

function onRight() {
  emit('right')
}
</script>

<template>
  <view class="hb-nav" :class="{ 'hb-nav--transparent': transparent }" :style="{ paddingTop: statusBarHeight + 'px' }">
    <view class="hb-nav__inner">
      <view class="hb-nav__left">
        <view v-if="back" class="hb-nav__back hb-press" aria-label="返回" @click="onBack">
          <uni-icons type="left" size="20" color="currentColor" />
        </view>
        <template v-if="brand">
          <image class="hb-nav__logo" src="/static/brand/bee.png" mode="aspectFit" />
          <text class="hb-nav__brand">发小蜜</text>
          <text class="hb-nav__slogan">HairBee</text>
        </template>
        <text v-else class="hb-nav__title hb-ellipsis">{{ title }}</text>
      </view>
      <view class="hb-nav__right">
        <text v-if="rightText" class="hb-nav__right-text hb-press" @click="onRight">{{ rightText }}</text>
        <slot name="right" />
      </view>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.hb-nav {
  background: var(--hb-bg);
  position: relative;
  z-index: 20;
}

.hb-nav--transparent {
  background: transparent;
}

.hb-nav__inner {
  height: 52px;
  padding: 0 var(--hb-page-padding);
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.hb-nav__left {
  display: flex;
  flex-direction: row;
  align-items: center;
  min-width: 0;
  flex: 1;
}

.hb-nav__back {
  width: 36px;
  height: 36px;
  margin-left: -8px;
  margin-right: 4px;
  border-radius: 50%;
  color: var(--hb-text);
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--hb-surface);
  flex-shrink: 0;
}

.hb-nav__logo {
  width: 34px;
  height: 34px;
  margin-right: 8px;
  flex-shrink: 0;
}

.hb-nav__brand {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 0.02em;
  flex-shrink: 0;
}

.hb-nav__slogan {
  font-size: var(--hb-font-xs);
  color: var(--hb-primary-dark);
  margin-left: 6px;
  padding: 2px 6px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-primary-soft);
  font-weight: 600;
  letter-spacing: 0.04em;
  flex-shrink: 0;
}

.hb-nav__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.hb-nav__right {
  display: flex;
  flex-direction: row;
  align-items: center;
  flex-shrink: 0;
  gap: 8px;
}

.hb-nav__right-text {
  font-size: var(--hb-font-base);
  color: var(--hb-primary-dark);
  font-weight: 500;
  padding: 6px 4px;
}

/* #ifdef MP-WEIXIN */
.hb-nav__inner {
  padding-right: 100px;
}
/* #endif */
</style>
