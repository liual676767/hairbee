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
              <uni-icons :type="slide.icon" size="24" color="currentColor" />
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
        <view
          v-for="(_, index) in slides"
          :key="index"
          class="onboarding__dot"
          :class="{ 'onboarding__dot--active': current === index }"
        />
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
  background: var(--hb-bg);
  padding-top: var(--status-bar-height);
}

.onboarding__top {
  height: 52px;
  padding: 0 var(--hb-page-padding);
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.onboarding__brand {
  font-size: var(--hb-font-lg);
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 0.02em;
}

.onboarding__skip {
  font-size: var(--hb-font-base);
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
  height: 100%;
}

.onboarding__slide {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 100%;
  box-sizing: border-box;
  padding: 8px 24px 32px;
  text-align: center;
}

.onboarding__visual {
  width: 176px;
  height: 176px;
  border-radius: 50%;
  background: var(--hb-gradient-warm);
  border: 1px solid var(--hb-line);
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  margin-bottom: 24px;
}

.onboarding__bee {
  width: 124px;
  height: 124px;
}

.onboarding__icon-badge {
  position: absolute;
  right: 4px;
  bottom: 10px;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: var(--hb-surface);
  color: var(--hb-primary-dark);
  box-shadow: var(--hb-shadow-float);
  display: flex;
  align-items: center;
  justify-content: center;
}

.onboarding__note {
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
  background: var(--hb-primary-soft);
  padding: 4px 12px;
  border-radius: var(--hb-radius-pill);
  margin-bottom: 14px;
  line-height: 1.5;
}

.onboarding__title {
  max-width: 300px;
}

.onboarding__desc {
  margin-top: 14px;
  font-size: var(--hb-font-md);
  line-height: var(--hb-leading-relaxed);
  color: var(--hb-text-2);
  max-width: 310px;
}

.onboarding__bottom {
  padding: 12px var(--hb-page-padding) calc(22px + env(safe-area-inset-bottom));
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
  border-radius: var(--hb-radius-pill);
  background: var(--hb-line);
  transition: width var(--hb-motion-base) var(--hb-motion-ease), background var(--hb-motion-base) var(--hb-motion-ease);
}

.onboarding__dot--active {
  width: 20px;
  background: var(--hb-primary);
}

.onboarding__legal {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  text-align: center;
  line-height: var(--hb-leading-base);
}

@media (prefers-reduced-motion: reduce) {
  .onboarding__dot {
    transition: none;
  }
}
</style>
