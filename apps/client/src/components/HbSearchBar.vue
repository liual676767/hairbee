<script setup lang="ts">
/**
 * HbSearchBar —— 搜索框（契约 COMPONENT_CONTRACTS §1.16）
 * readonly = true 时不聚焦输入，整体作为按钮触发 click（用于跳转独立搜索页）。
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    placeholder?: string
    showAction?: boolean
    actionText?: string
    readonly?: boolean
  }>(),
  { placeholder: '搜索', showAction: false, actionText: '搜索', readonly: false }
)

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'search', value: string): void
  (e: 'click'): void
  (e: 'clear'): void
}>()

const keyword = computed({
  get: () => props.modelValue,
  set: (value: string) => emit('update:modelValue', value)
})

function onInput(event: any) {
  emit('update:modelValue', String(event?.detail?.value ?? ''))
}

function onConfirm() {
  emit('search', props.modelValue.trim())
}

function onRootTap() {
  if (props.readonly) emit('click')
}

function onClear() {
  emit('update:modelValue', '')
  emit('clear')
}
</script>

<template>
  <view class="hbsb" :class="{ 'hbsb--readonly': readonly }" @click="onRootTap">
    <uni-icons type="search" size="17" color="#8D837C" />
    <view v-if="readonly" class="hbsb__fake">
      <text class="hbsb__placeholder">{{ modelValue || placeholder }}</text>
    </view>
    <input
      v-else
      class="hbsb__input"
      :value="keyword"
      :placeholder="placeholder"
      placeholder-class="hbsb__ph"
      confirm-type="search"
      :maxlength="40"
      @input="onInput"
      @confirm="onConfirm"
    />
    <view v-if="!readonly && modelValue" class="hbsb__clear" @click.stop="onClear">
      <uni-icons type="clear" size="16" color="#8D837C" />
    </view>
    <view v-if="showAction && !readonly" class="hbsb__action" @click.stop="onConfirm">
      <text class="hbsb__action-text">{{ actionText }}</text>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.hbsb {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  height: 46px;
  padding: 0 14px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
}

.hbsb--readonly {
  height: 46px;
}

.hbsb__fake {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: row;
  align-items: center;
}

.hbsb__placeholder {
  font-size: var(--hb-font-base);
  color: var(--hb-text-3);
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.hbsb__input {
  flex: 1;
  min-width: 0;
  height: 44px;
  font-size: var(--hb-font-base);
  color: var(--hb-text);
}

.hbsb__clear {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
}

.hbsb__action {
  flex-shrink: 0;
  height: 30px;
  padding: 0 12px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary-soft);
  display: flex;
  align-items: center;
  justify-content: center;
}

.hbsb__action-text {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-primary-dark);
}
</style>
