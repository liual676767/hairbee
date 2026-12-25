<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()

onShow(() => {
  ensureSessionForMode()
})

const inviteCode = computed(() => {
  if (appStore.isDemoMode && userStore.isDemoAccount) return 'DEMO2026'
  return userStore.user?.user_no || '登录后生成'
})

const rules = [
  '邀请好友注册并完成首次检测后，邀请关系才会记录为有效邀请（功能待上线）',
  '邀请奖励与分享机制默认关闭，仅在核实平台规则并完成合规配置后启用',
  '不会以强制分享作为获取核心报告或检测结果的条件',
  '邀请记录、奖励发放与状态变更均由服务端记录并支持后台审计'
]

function copyInvite() {
  if (!userStore.isLoggedIn) {
    go(ROUTES.login)
    return
  }
  const text = `我在用发小蜜 HairBee 了解自己的发质，邀请你一起科学洗护～ 邀请码：${inviteCode.value}`
  uni.setClipboardData({
    data: text,
    success: () => uni.showToast({ title: '邀请文案与邀请码已复制', icon: 'none' })
  })
}
</script>

<template>
  <HbPage title="邀请好友" :back="true">
    <HbModeBanner text="功能未启用 · 当前不发奖励、不生成邀请记录" />

    <view class="iv-hero">
      <image class="iv-hero__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <text class="iv-hero__title">邀请好友一起科学洗护</text>
      <text class="iv-hero__desc">邀请奖励与分享机制默认关闭，当前仅展示邀请码与规则说明，不发放任何奖励。</text>

      <view class="iv-code">
        <view class="iv-code__main">
          <text class="iv-code__label">我的邀请码</text>
          <text class="iv-code__value">{{ inviteCode }}</text>
        </view>
        <HbButton variant="gold" size="sm" :block="false" @click="copyInvite">
          {{ userStore.isLoggedIn ? '复制文案' : '登录后获取' }}
        </HbButton>
      </view>
    </view>

    <view class="hb-mt-5">
      <text class="iv-title">邀请规则</text>
      <view class="iv-rules">
        <view v-for="(rule, index) in rules" :key="index" class="iv-rule">
          <text class="iv-rule__num">{{ String(index + 1).padStart(2, '0') }}</text>
          <text class="iv-rule__text">{{ rule }}</text>
        </view>
      </view>
    </view>

    <view class="hb-mt-5">
      <view class="hb-between">
        <text class="iv-title">邀请记录</text>
        <HbTag variant="gray">未启用</HbTag>
      </view>
      <view class="iv-record">
        <text class="iv-record__title">暂无邀请记录</text>
        <text class="iv-record__desc">邀请关系、奖励发放与状态变更需在功能启用后由服务端记录，当前不会展示虚构邀请。</text>
      </view>
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      小程序内分享给好友需使用平台分享能力并遵守平台规则；分享海报与邀请链接能力将在合规配置完成后启用。
    </view>

    <view class="iv-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.points)">我的蜜豆</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.settings)">返回设置</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.iv-hero {
  border-radius: var(--hb-radius-lg);
  padding: 22px 16px 18px;
  background: var(--hb-gradient-honey);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.iv-hero__bee {
  width: 84px;
  height: 84px;
}

.iv-hero__title {
  margin-top: 8px;
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-warning-ink);
}

.iv-hero__desc {
  margin-top: 6px;
  font-size: var(--hb-font-xs);
  line-height: 1.65;
  color: var(--hb-warning-ink);
}

.iv-code {
  margin-top: 16px;
  width: 100%;
  padding: 12px 14px;
  border-radius: var(--hb-radius-card);
  background: rgba(255, 255, 255, 0.78);
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
}

.iv-code__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.iv-code__label {
  font-size: var(--hb-font-xs);
  color: var(--hb-warning-ink);
}

.iv-code__value {
  font-size: var(--hb-font-lg);
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--hb-text);
}

.iv-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.iv-rules {
  margin-top: 10px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 4px 14px;
}

.iv-rule {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid var(--hb-line);
}

.iv-rule:last-child {
  border-bottom: none;
}

.iv-rule__num {
  font-size: var(--hb-font-xs);
  font-weight: 700;
  color: var(--hb-gold-ink);
  line-height: 19px;
  flex-shrink: 0;
}

.iv-rule__text {
  flex: 1;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.iv-record {
  margin-top: 10px;
  padding: 16px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.iv-record__title {
  display: block;
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
}

.iv-record__desc {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.iv-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
