<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'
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
    <view class="launch__halo launch__halo--a" />
    <view class="launch__halo launch__halo--b" />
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
      <view v-if="appStore.isDemoMode" class="launch__demo">当前为演示模式 · 页面内容含演示数据</view>
      <text class="launch__skip hb-press" @click="enter">跳过等待，立即进入</text>
      <text class="launch__copy">发小蜜 HairBee · 日常洗护参考，不作为医疗诊断依据</text>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.launch {
  min-height: 100vh;
  position: relative;
  overflow: hidden;
  background: linear-gradient(180deg, #fff3ee 0%, #fff9f5 46%, #fff9f5 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 40px 24px 32px;
}

.launch__halo {
  position: absolute;
  border-radius: 50%;
  filter: blur(2px);
}

.launch__halo--a {
  width: 280px;
  height: 280px;
  top: -80px;
  right: -110px;
  background: radial-gradient(circle, rgba(243, 184, 75, 0.24) 0%, rgba(243, 184, 75, 0) 70%);
}

.launch__halo--b {
  width: 320px;
  height: 320px;
  bottom: -100px;
  left: -140px;
  background: radial-gradient(circle, rgba(239, 98, 125, 0.18) 0%, rgba(239, 98, 125, 0) 70%);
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
  font-size: 34px;
  font-weight: 700;
  letter-spacing: 4px;
  color: var(--hb-text);
}

.launch__en {
  margin-top: 4px;
  font-size: 12px;
  letter-spacing: 5px;
  color: var(--hb-primary);
  font-weight: 600;
}

.launch__slogan {
  margin-top: 18px;
  font-size: 16px;
  color: var(--hb-text-2);
  letter-spacing: 0.5px;
}

.launch__tags {
  margin-top: 22px;
  display: flex;
  flex-direction: row;
  gap: 8px;
}

.launch__tag {
  font-size: 12px;
  color: var(--hb-primary-dark);
  background: rgba(239, 98, 125, 0.08);
  border-radius: 999px;
  padding: 6px 12px;
}

.launch__footer {
  position: absolute;
  left: 0;
  right: 0;
  bottom: calc(28px + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 0 24px;
}

.launch__demo {
  font-size: 12px;
  color: #7c5206;
  background: #fff6e3;
  border: 1px solid rgba(243, 184, 75, 0.35);
  padding: 5px 12px;
  border-radius: 999px;
}

.launch__skip {
  font-size: 14px;
  color: var(--hb-primary-dark);
  font-weight: 500;
  padding: 6px 12px;
}

.launch__copy {
  font-size: 11px;
  color: var(--hb-text-3);
  text-align: center;
}
</style>
