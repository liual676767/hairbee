<script setup lang="ts">
import { computed } from 'vue'
import type { AIStatus } from '@/types'

const props = defineProps<{
  aiStatus: AIStatus | null
  serverOnline: boolean
}>()

const statusTone = computed(() => {
  if (!props.serverOnline) return 'danger'
  if (!props.aiStatus) return 'neutral'
  if (props.aiStatus.ready && props.aiStatus.fully_configured) return 'sage'
  if (props.aiStatus.ready) return 'amber'
  return 'amber'
})

const statusText = computed(() => {
  if (!props.serverOnline) return '后端服务未连接'
  if (!props.aiStatus) return '正在检查 AI 服务'
  if (props.aiStatus.ready && props.aiStatus.fully_configured) return 'AI 服务已就绪'
  if (props.aiStatus.ready) return 'Embedding 待接入 · 检索降级'
  return 'AI 模型待接入'
})
</script>

<template>
  <view class="hb-header">
    <view class="hb-container hb-header__inner">
      <view class="hb-brand">
        <view class="hb-brand__mark">
          <text class="hb-brand__mark-text">蜜</text>
        </view>
        <view class="hb-brand__copy">
          <text class="hb-brand__name">发小蜜</text>
          <text class="hb-brand__en">HairBee · AI 头皮发质分析</text>
        </view>
      </view>
      <view class="hb-header__right">
        <view class="hb-header__note">五智能体协同 · 真实状态可追溯</view>
        <view class="hb-status" :class="`hb-status--${statusTone}`">
          <view class="hb-dot" />
          <text>{{ statusText }}</text>
        </view>
      </view>
    </view>
  </view>
</template>

<style scoped>
.hb-header {
  position: sticky;
  top: 0;
  z-index: 50;
  background: rgba(246, 239, 227, 0.86);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border-bottom: 1px solid rgba(74, 52, 30, 0.08);
}
.hb-header__inner {
  height: 76px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.hb-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}
.hb-brand__mark {
  width: 42px;
  height: 42px;
  border-radius: 14px 14px 14px 4px;
  background: linear-gradient(140deg, #d69038 0%, #a94e28 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 18px rgba(169, 78, 40, 0.25);
  transform: rotate(-3deg);
}
.hb-brand__mark-text {
  color: #fff8ec;
  font-family: var(--hb-font-serif);
  font-weight: 700;
  font-size: 21px;
  transform: rotate(3deg);
}
.hb-brand__copy {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}
.hb-brand__name {
  font-family: var(--hb-font-serif);
  font-size: 21px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--hb-ink);
}
.hb-brand__en {
  font-size: 11.5px;
  color: var(--hb-muted);
  letter-spacing: 0.04em;
  margin-top: 2px;
}
.hb-header__right {
  display: flex;
  align-items: center;
  gap: 14px;
}
.hb-header__note {
  font-size: 12px;
  color: var(--hb-muted);
  letter-spacing: 0.04em;
}
.hb-status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 13px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  border: 1px solid transparent;
}
.hb-status--sage { background: var(--hb-sage-soft); color: #3f5a46; border-color: rgba(86, 116, 92, 0.22); }
.hb-status--amber { background: var(--hb-amber-soft); color: #805214; border-color: rgba(154, 100, 24, 0.22); }
.hb-status--danger { background: var(--hb-danger-soft); color: var(--hb-danger); border-color: rgba(178, 59, 46, 0.22); }
.hb-status--neutral { background: rgba(74, 52, 30, 0.07); color: var(--hb-muted); }
@media (max-width: 760px) {
  .hb-header__inner { height: 66px; }
  .hb-header__note { display: none; }
  .hb-brand__mark { width: 36px; height: 36px; border-radius: 12px 12px 12px 4px; }
  .hb-brand__mark-text { font-size: 18px; }
  .hb-brand__name { font-size: 18px; }
  .hb-brand__en { font-size: 10px; }
  .hb-status { padding: 6px 10px; font-size: 11px; }
}
</style>
