<script setup lang="ts">
import { ref } from 'vue'
import HbButton from '@/components/HbButton.vue'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'

const appStore = useAppStore()
const current = ref(0)

const slides = [
  {
    icon: 'camera',
    title: '拍一拍，了解发质特点',
    desc: '按照引导拍摄发根、发缝与发尾照片，结合简单问卷，帮助了解头皮与发丝状态。',
    note: '目标约 60 秒完成'
  },
  {
    icon: 'medal',
    title: '有依据的个性化分析',
    desc: 'AI 结合问卷和照片可见表现，区分“你填写的信息”“照片观察”“知识库建议”，不确定的内容不会强行下结论。',
    note: '结果透明可追溯'
  },
  {
    icon: 'gift',
    title: '选对洗护，坚持养护',
    desc: '从真实商品库中筛选适合的洗发水，并生成 21 天养护计划，把科学洗护变成每天的小习惯。',
    note: '日常洗护参考'
  }
]

function next() {
  if (current.value < slides.length - 1) {
    current.value += 1
    return
  }
  appStore.markOnboardingSeen()
  go(ROUTES.privacyConsent, true)
}

function skip() {
  appStore.markOnboardingSeen()
  go(ROUTES.privacyConsent, true)
}
</script>

<template>
  <view class="onboarding">
    <view class="onboarding__top">
      <text class="onboarding__brand">发小蜜</text>
      <text class="onboarding__skip hb-press" @click="skip">跳过</text>
    </view>

    <swiper class="onboarding__swiper" :current="current" @change="(e: any) => (current = e.detail.current)">
      <swiper-item v-for="(slide, index) in slides" :key="index">
        <view class="onboarding__slide">
          <view class="onboarding__visual">
            <image class="onboarding__bee" src="/static/brand/bee.png" mode="aspectFit" />
            <view class="onboarding__icon-badge">
              <uni-icons :type="slide.icon" size="24" color="#C84262" />
            </view>
          </view>
          <text class="onboarding__note">{{ slide.note }}</text>
          <text class="hb-h1 onboarding__title">{{ slide.title }}</text>
          <text class="onboarding__desc">{{ slide.desc }}</text>
        </view>
      </swiper-item>
    </swiper>

    <view class="onboarding__bottom">
      <view class="onboarding__dots">
        <view v-for="(_, index) in slides" :key="index" class="onboarding__dot" :class="{ 'onboarding__dot--active': current === index }" />
      </view>
      <HbButton size="lg" @click="next">{{ current === slides.length - 1 ? '开始体验' : '下一步' }}</HbButton>
      <text class="onboarding__legal">继续即表示你已阅读并了解我们的隐私说明，下一步将请你单独确认授权。</text>
    </view>
  </view>
</template>

<style lang="scss" scoped>
.onboarding {
  height: 100vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #fff1ec 0%, #fff9f5 42%, #fff9f5 100%);
  padding-top: var(--status-bar-height);
}

.onboarding__top {
  height: 52px;
  padding: 0 20px;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.onboarding__brand {
  font-size: 18px;
  font-weight: 700;
  color: var(--hb-text);
}

.onboarding__skip {
  font-size: 13px;
  color: var(--hb-text-3);
  padding: 8px 4px;
}

.onboarding__swiper {
  flex: 1;
  height: 0;
  width: 100%;
}

.onboarding__swiper swiper-item {
  overflow: visible;
}

.onboarding__slide {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20px 28px 8px;
  text-align: center;
}

.onboarding__visual {
  width: 190px;
  height: 190px;
  border-radius: 50%;
  background: linear-gradient(160deg, #ffffff 0%, #fff3e4 100%);
  border: 1px solid rgba(243, 184, 75, 0.24);
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  margin-bottom: 26px;
}

.onboarding__bee {
  width: 136px;
  height: 136px;
}

.onboarding__icon-badge {
  position: absolute;
  right: 4px;
  bottom: 10px;
  width: 46px;
  height: 46px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 6px 16px rgba(239, 98, 125, 0.18);
  display: flex;
  align-items: center;
  justify-content: center;
}

.onboarding__note {
  font-size: 12px;
  color: var(--hb-primary-dark);
  background: rgba(239, 98, 125, 0.09);
  padding: 4px 12px;
  border-radius: 999px;
  margin-bottom: 14px;
}

.onboarding__title {
  font-size: 26px;
  max-width: 300px;
}

.onboarding__desc {
  margin-top: 14px;
  font-size: 15px;
  line-height: 1.75;
  color: var(--hb-text-2);
  max-width: 310px;
}

.onboarding__bottom {
  padding: 12px 24px calc(22px + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
}

.onboarding__dots {
  display: flex;
  flex-direction: row;
  gap: 6px;
  margin-bottom: 4px;
}

.onboarding__dot {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: #eadcd5;
  transition: all 200ms ease;
}

.onboarding__dot--active {
  width: 20px;
  background: var(--hb-primary);
}

.onboarding__legal {
  font-size: 11px;
  color: var(--hb-text-3);
  text-align: center;
  line-height: 1.6;
}
</style>
