<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title?: string;
    sub?: string;
    tall?: boolean;
  }>(),
  { title: "", sub: "", tall: false },
);

const emit = defineEmits<{ (e: "update:modelValue", value: boolean): void }>();
const close = () => emit("update:modelValue", false);
</script>

<template>
  
    
      <view v-if="modelValue" class="sheet-mask" @tap="close">
        <view class="sheet" :class="{ 'sheet--tall': tall }" @tap.stop>
          <view class="sheet__handle"></view>
          <view v-if="title || $slots.header" class="sheet__head">
            <slot name="header">
              <view class="sheet__heading">
                <view class="sheet__title">{{ title }}</view>
                <view v-if="sub" class="sheet__sub">{{ sub }}</view>
              </view>
            </slot>
            <view class="sheet__close" @tap="close">
              <HbIcon name="x" :size="18" color="ink2" />
            </view>
          </view>
          <view class="sheet__body">
            <slot />
          </view>
          <view v-if="$slots.footer" class="sheet__foot">
            <slot name="footer" />
          </view>
        </view>
      </view>
    
  
</template>

<style scoped>
.sheet-mask {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  background: rgba(34, 20, 12, 0.46);


}

.sheet {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: 480px;
  max-height: 86vh;
  background: var(--surface);
  border-radius: 28px 28px 0 0;
  box-shadow: 0 -24px 70px rgba(34, 20, 12, 0.32);
  padding-bottom: env(safe-area-inset-bottom, 0px);
  overflow: hidden;
}

.sheet--tall {
  height: 86vh;
}

.sheet__handle {
  width: 38px;
  height: 4px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.18);
  margin: 10px auto 2px;
  flex-shrink: 0;
}

.sheet__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 20px 8px;
  flex-shrink: 0;
}

.sheet__heading {
  min-width: 0;
}

.sheet__title {
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--ink);
}

.sheet__sub {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--muted);
}

.sheet__close {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--surface-3);
  color: var(--ink-2);
  flex-shrink: 0;
  transition: transform 0.18s var(--ease), background 0.18s ease;
}

.sheet__close:active {
  transform: scale(0.92);
}

.sheet__body {
  padding: 6px 20px 20px;
  overflow-y: auto;

}

.sheet__foot {
  padding: 12px 20px 16px;
  border-top: 1px solid var(--line);
  background: rgba(255, 253, 249, 0.96);
  flex-shrink: 0;
}

</style>

