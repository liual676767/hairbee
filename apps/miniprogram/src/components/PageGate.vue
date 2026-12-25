<script setup lang="ts">
/**
 * 页面级空状态 / 登录门禁：远端模式下未登录或接口不可用时，明确告知原因，
 * 不使用本地示例数据填充，避免把演示数据误当成真实数据。
 */
import BeeAvatar from "@/components/BeeAvatar.vue";

withDefaults(
  defineProps<{
    title: string;
    text?: string;
    actionText?: string;
    tone?: "auth" | "error";
  }>(),
  { text: "", actionText: "", tone: "auth" },
);

const emit = defineEmits<{ (e: "action"): void }>();
</script>

<template>
  <view class="gate" :class="`gate--${tone}`">
    <BeeAvatar :size="68" ring />
    <view class="gate__title display">{{ title }}</view>
    <view v-if="text" class="gate__text">{{ text }}</view>
    <view v-if="actionText" class="gate__action" @tap="emit('action')">{{ actionText }}</view>
  </view>
</template>

<style scoped>
.gate {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 42px 26px 38px;
  margin: 16px var(--pad-x) 20px;
  border-radius: 24px;
  background: rgba(255, 253, 249, 0.86);
  border: 1px solid rgba(214, 196, 178, 0.32);
  text-align: center;
}

.gate__title {
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 21px;
  line-height: 1.3;
  color: var(--ink);
}

/* 组件内样式隔离，全局 .btn 不会作用到这里，所以本地定义主按钮外观 */
.gate__action {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 38px;
  margin-top: 2px;
  padding: 0 20px;
  border-radius: 12px;
  font-size: 13px;
  font-weight: 600;
  color: #ffffff;
  background: var(--rose);
  box-shadow: 0 10px 20px -14px rgba(200, 66, 98, 0.58);
}

.gate__action:active {
  transform: scale(0.968);
  background: var(--rose-deep);
}

.gate__text {
  max-width: 300px;
  font-size: 12.4px;
  line-height: 1.72;
  color: var(--ink-3);
}

.gate--error {
  background: rgba(255, 244, 235, 0.9);
  border-color: rgba(217, 87, 107, 0.2);
}
</style>
