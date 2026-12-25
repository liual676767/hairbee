<script setup lang="ts">
import HbButton from './HbButton.vue'

withDefaults(
  defineProps<{
    title?: string
    desc?: string
    actionText?: string
    /** 新增：主/次动作区分，默认 soft */
    actionVariant?: 'primary' | 'soft'
    compact?: boolean
    /** 新增：自定义空状态图，默认 bee.png */
    imageSrc?: string
  }>(),
  {
    title: '这里暂时还是空的',
    desc: '',
    actionText: '',
    actionVariant: 'soft',
    compact: false,
    imageSrc: '/static/brand/bee.png'
  }
)
const emit = defineEmits<{ (e: 'action'): void }>()
</script>

<template>
  <view class="hb-empty" :class="{ 'hb-empty--compact': compact }">
    <image class="hb-empty__img" :src="imageSrc" mode="aspectFit" />
    <text class="hb-empty__title">{{ title }}</text>
    <text v-if="desc" class="hb-empty__desc">{{ desc }}</text>
    <view v-if="actionText" class="hb-empty__action">
      <HbButton :variant="actionVariant" size="md" :block="false" @click="emit('action')">{{ actionText }}</HbButton>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.hb-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 28px 16px 24px;
}

.hb-empty--compact {
  padding: 16px 12px;
}

.hb-empty__img {
  width: 92px;
  height: 92px;
  opacity: 0.96;
}

.hb-empty--compact .hb-empty__img {
  width: 68px;
  height: 68px;
}

.hb-empty__title {
  margin-top: 10px;
  font-size: var(--hb-font-md);
  font-weight: 600;
  line-height: var(--hb-leading-tight);
  color: var(--hb-text);
}

.hb-empty__desc {
  margin-top: 6px;
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-relaxed);
  color: var(--hb-text-3);
  max-width: 280px;
}

.hb-empty__action {
  margin-top: 14px;
}
</style>
