<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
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
    <view class="invite-hero">
      <image class="invite-hero__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <text class="invite-hero__title">邀请好友一起科学洗护</text>
      <text class="invite-hero__desc">邀请奖励与分享机制默认关闭，当前仅展示邀请码与规则说明，不发放任何奖励。</text>
      <view class="invite-code">
        <text class="invite-code__label">我的邀请码</text>
        <text class="invite-code__value">{{ inviteCode }}</text>
        <HbButton variant="gold" size="sm" :block="false" @click="copyInvite">{{ userStore.isLoggedIn ? '复制邀请文案' : '登录后获取' }}</HbButton>
      </view>
    </view>

    <view class="hb-mt-5">
      <text class="hb-card-title">邀请规则</text>
      <HbCard class="hb-mt-3" padding="14px 16px">
        <view v-for="(rule, index) in rules" :key="index" class="rule-row">
          <view class="rule-index">{{ index + 1 }}</view>
          <text class="rule-text">{{ rule }}</text>
        </view>
      </HbCard>
    </view>

    <view class="hb-mt-5">
      <view class="hb-between">
        <text class="hb-card-title">邀请记录</text>
        <HbTag variant="gray">{{ appStore.isDemoMode ? '演示数据' : '真实状态' }}</HbTag>
      </view>
      <HbCard class="hb-mt-3" padding="16px">
        <view v-if="appStore.isDemoMode" class="record-row">
          <view class="hb-flex-1">
            <text class="record-title">暂无邀请记录（演示数据）</text>
            <text class="record-desc">邀请记录列表、状态与奖励发放将在邀请功能正式启用后展示。</text>
          </view>
          <HbTag variant="gray">未启用</HbTag>
        </view>
        <view v-else class="record-row">
          <view class="hb-flex-1">
            <text class="record-title">暂无邀请记录</text>
            <text class="record-desc">邀请功能尚未启用，当前没有邀请记录。</text>
          </view>
          <HbTag variant="gray">未启用</HbTag>
        </view>
      </HbCard>
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      小程序内分享给好友需使用平台分享能力并遵守平台规则；分享海报与邀请链接能力将在合规配置完成后启用。
    </view>

    <view class="invite-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.points)">我的蜜豆</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.settings)">返回设置</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.invite-hero {
  border-radius: 22px;
  padding: 22px 16px 18px;
  background: linear-gradient(150deg, #fff7e3 0%, #fdecc8 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.invite-hero__bee {
  width: 88px;
  height: 88px;
}

.invite-hero__title {
  margin-top: 8px;
  font-size: 21px;
  font-weight: 700;
  color: #5f3d00;
}

.invite-hero__desc {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.65;
  color: #7c5206;
}

.invite-code {
  margin-top: 16px;
  width: 100%;
  padding: 12px 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.75);
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.invite-code__label {
  font-size: 11px;
  color: #8a6a2c;
  flex-shrink: 0;
}

.invite-code__value {
  flex: 1;
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 1px;
  color: #5f3d00;
  text-align: left;
}

.rule-row {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 6px 0;
}

.rule-index {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: rgba(243, 184, 75, 0.22);
  color: #8a5a00;
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
}

.rule-text {
  flex: 1;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.record-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
}

.record-title {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.record-desc {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.invite-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
