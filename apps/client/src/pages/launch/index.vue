<script setup lang="ts">
import { onMounted, ref } from 'vue'
import HbButton from '@/components/HbButton.vue'
import { useAppStore } from '@/stores/app'
import { ROUTES } from '@/router/navigation'
import { ensureSessionForMode, delay } from '@/utils/session'

const appStore = useAppStore()
const leaving = ref(false)

async function decideNext() {
  if (leaving.value) return
  leaving.value = true
  if (!appStore.onboardingSeen) {
    uni.reLaunch({ url: ROUTES.onboarding })
  } else if (!appStore.privacyAccepted) {
    uni.reLaunch({ url: ROUTES.privacyConsent })
  } else {
    uni.reLaunch({ url: '/pages/home/index' })
    ensureSessionForMode()
  }
}

async function enter() {
  if (!appStore.ready) {
    await Promise.race([appStore.bootstrap(), delay(500)])
  }
  await decideNext()
}

onMounted(async () => {
  if (!appStore.ready) {
    await Promise.race([appStore.bootstrap(), delay(900)])
  }
  setTimeout(decideNext, 1000)
})
</script>

<template>
  <view class="launch">
    <view class="launch__content">
      <image class="launch__bee hb-fade-in" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <text class="launch__name">发小蜜</text>
      <text class="launch__en">HAIRBEE</text>
      <text class="launch__slogan">懂你的发质，选对每一次洗护。</text>
      <view class="launch__tags">
        <text class="launch__tag">AI 发质分析</text>
        <text class="launch__tag">个性化洗护</text>
        <text class="launch__tag">21 天养护</text>
      </view>
    </view>

    <view class="launch__footer">
      <view v-if="appStore.isDemoMode" class="launch__demo">
        <view class="launch__demo-dot" />
        <text class="launch__demo-text">演示模式 · 页面内容含演示数据</text>
      </view>
      <HbButton variant="secondary" size="md" :block="false" @click="enter">跳过等待，立即进入</HbButton>
      <text class="launch__copy">发小蜜 HairBee · 日常洗护参考，不作为医疗诊断依据</text>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.launch {
  min-height: 100vh;
  position: relative;
  overflow: hidden;
  background: var(--hb-bg);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 24px 32px;
}

.launch__content {
  display: flex;
  flex-direction: column;
  align-items: center;
  position: relative;
  z-index: 1;
}

.launch__bee {
  width: 156px;
  height: 156px;
}

.launch__name {
  margin-top: 18px;
  font-size: var(--hb-font-3xl);
  font-weight: 700;
  letter-spacing: 0.12em;
  color: var(--hb-text);
  line-height: var(--hb-leading-tight);
}

.launch__en {
  margin-top: 4px;
  font-size: var(--hb-font-sm);
  letter-spacing: 0.4em;
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.launch__slogan {
  margin-top: 18px;
  font-size: var(--hb-font-md);
  line-height: var(--hb-leading-base);
  color: var(--hb-text-2);
  text-align: center;
}

.launch__tags {
  margin-top: 22px;
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.launch__tag {
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
  background: var(--hb-primary-soft);
  border-radius: var(--hb-radius-pill);
  padding: 6px 12px;
  line-height: 1.4;
}

.launch__footer {
  position: absolute;
  left: 0;
  right: 0;
  bottom: calc(24px + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 0 24px;
}

.launch__demo {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-warning-soft);
  border: 1px solid rgba(243, 184, 75, 0.35);
}

.launch__demo-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--hb-accent);
  flex-shrink: 0;
}

.launch__demo-text {
  font-size: var(--hb-font-sm);
  color: var(--hb-warning-ink);
  line-height: 1.4;
}

.launch__copy {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  text-align: center;
  line-height: var(--hb-leading-base);
}

@media (prefers-reduced-motion: reduce) {
  .hb-fade-in {
    animation: none;
  }
}
</style>
