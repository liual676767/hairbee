<script setup lang="ts">
import HbButton from './HbButton.vue'

withDefaults(
  defineProps<{
    title?: string
    desc?: string
    actionText?: string
    compact?: boolean
  }>(),
  { title: '这里暂时还是空的', desc: '', actionText: '', compact: false }
)
const emit = defineEmits<{ (e: 'action'): void }>()
</script>

<template>
  <view class="hb-empty" :class="{ 'hb-empty--compact': compact }">
    <image class="hb-empty__img" src="/static/brand/bee.png" mode="aspectFit" />
    <text class="hb-empty__title">{{ title }}</text>
    <text v-if="desc" class="hb-empty__desc">{{ desc }}</text>
    <view v-if="actionText" class="hb-empty__action">
      <HbButton variant="soft" size="md" :block="false" @click="emit('action')">{{ actionText }}</HbButton>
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
  font-size: 15px;
  font-weight: 600;
  color: var(--hb-text);
}

.hb-empty__desc {
  margin-top: 6px;
  font-size: 13px;
  line-height: 1.65;
  color: var(--hb-text-3);
  max-width: 280px;
}

.hb-empty__action {
  margin-top: 14px;
}
</style>
