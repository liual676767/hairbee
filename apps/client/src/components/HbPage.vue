<script setup lang="ts">
import { computed } from 'vue'
import HbNavBar from './HbNavBar.vue'
import HbTabBar from './HbTabBar.vue'
import type { TabKey } from '@/types'

const props = withDefaults(
  defineProps<{
    title?: string
    brand?: boolean
    back?: boolean
    tab?: TabKey | ''
    flush?: boolean
    transparentNav?: boolean
    rightText?: string
    /** 新增：有固定底栏但不渲染 tab 时占位（如问卷底部操作条） */
    noTabBar?: boolean
    /** 新增：自定义底部留白，默认 '28px' */
    paddedBottom?: string
  }>(),
  {
    title: '',
    brand: false,
    back: false,
    tab: '',
    flush: false,
    transparentNav: false,
    rightText: '',
    noTabBar: false,
    paddedBottom: '28px'
  }
)

const emit = defineEmits<{ (e: 'nav-right'): void }>()

/** tab 渲染 tabbar + spacer；noTabBar 只保留 spacer（高度仍按 tabbar 计算，避免任何遮挡） */
const showTabBar = computed(() => Boolean(props.tab))
const showSpacer = computed(() => Boolean(props.tab) || props.noTabBar)
const bodyStyle = computed(() => ({ paddingBottom: props.paddedBottom }))
</script>

<template>
  <view class="hb-page">
    <HbNavBar
      v-if="title || brand"
      :title="title"
      :brand="brand"
      :back="back"
      :transparent="transparentNav"
      :right-text="rightText"
      @right="emit('nav-right')"
    >
      <template #right><slot name="nav-right" /></template>
    </HbNavBar>
    <view class="hb-page__body" :class="{ 'hb-page__body--flush': flush }" :style="bodyStyle">
      <slot />
    </view>
    <HbTabBar v-if="showTabBar" :active="tab as TabKey" />
    <view v-if="showSpacer" class="hb-tab-spacer" />
  </view>
</template>
