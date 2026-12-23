<script setup lang="ts">
import HbNavBar from './HbNavBar.vue'
import HbTabBar from './HbTabBar.vue'
import type { TabKey } from '@/types'

withDefaults(
  defineProps<{
    title?: string
    brand?: boolean
    back?: boolean
    tab?: TabKey | ''
    flush?: boolean
    transparentNav?: boolean
    rightText?: string
  }>(),
  { title: '', brand: false, back: false, tab: '', flush: false, transparentNav: false, rightText: '' }
)

const emit = defineEmits<{ (e: 'nav-right'): void }>()
</script>

<template>
  <view class="hb-page">
    <HbNavBar v-if="title || brand" :title="title" :brand="brand" :back="back" :transparent="transparentNav" :right-text="rightText" @right="emit('nav-right')">
      <template #right><slot name="nav-right" /></template>
    </HbNavBar>
    <view class="hb-page__body" :class="{ 'hb-page__body--flush': flush }">
      <slot />
    </view>
    <HbTabBar v-if="tab" :active="tab" />
    <view v-if="tab" class="hb-tab-spacer" />
  </view>
</template>
