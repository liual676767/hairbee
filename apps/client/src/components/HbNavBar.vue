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

const statusBarHeight = computed(() => {
  try {
    const info = uni.getSystemInfoSync()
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
          <uni-icons type="left" size="20" color="#292421" />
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
  padding: 0 16px;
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
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.85);
  flex-shrink: 0;
}

.hb-nav__logo {
  width: 34px;
  height: 34px;
  margin-right: 8px;
  flex-shrink: 0;
}

.hb-nav__brand {
  font-size: 20px;
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 0.5px;
  flex-shrink: 0;
}

.hb-nav__slogan {
  font-size: 10px;
  color: var(--hb-primary);
  margin-left: 6px;
  padding: 2px 6px;
  border-radius: 6px;
  background: rgba(239, 98, 125, 0.1);
  font-weight: 600;
  letter-spacing: 0.3px;
  flex-shrink: 0;
}

.hb-nav__title {
  font-size: 17px;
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
  font-size: 13px;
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
