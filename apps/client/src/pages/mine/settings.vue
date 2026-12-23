<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'
import { APP_VERSION } from '@/config/env'
import { getPlatformLabel } from '@/adapters/platform'

const appStore = useAppStore()
const userStore = useUserStore()
const checking = ref(false)

const backendText = computed(() => {
  if (appStore.backendStatus === 'online') return '已连接'
  if (appStore.backendStatus === 'offline') return '未连接'
  return '检测中'
})

onShow(() => {
  appStore.refreshMeta()
})

async function checkConnection() {
  if (checking.value) return
  checking.value = true
  await appStore.refreshMeta()
  checking.value = false
  uni.showToast({
    title: appStore.backendStatus === 'online' ? '后端服务连接正常' : '后端服务暂不可用，请确认已启动',
    icon: 'none'
  })
}

function switchMode(mode: 'demo' | 'production') {
  if (mode === appStore.runtimeMode) return
  if (mode === 'demo' && !appStore.demoEnabled) {
    uni.showToast({ title: '演示模式未开启', icon: 'none' })
    return
  }
  uni.showModal({
    title: mode === 'demo' ? '切换到演示模式' : '切换到正式模式',
    content:
      mode === 'demo'
        ? '演示模式将自动登录隔离的演示账号，并展示明确标注“演示数据”的示例内容，不会影响正式用户数据。'
        : '正式模式不会加载任何演示数据；如当前为演示账号将自动退出，需要登录正式账号才能保存数据。',
    confirmText: '确认切换',
    cancelText: '取消',
    success: async (res) => {
      if (!res.confirm) return
      appStore.setRuntimeMode(mode)
      if (mode === 'production') {
        if (userStore.isDemoAccount) userStore.resetAuth()
      }
      await ensureSessionForMode()
      uni.reLaunch({ url: '/pages/home/index' })
    }
  })
}

function logout() {
  uni.showModal({
    title: '退出登录',
    content: '退出后需要重新登录才能查看报告与养护记录。',
    cancelText: '取消',
    confirmText: '退出登录',
    success: async (res) => {
      if (!res.confirm) return
      await userStore.logout()
      appStore.demoOverview = null
      uni.reLaunch({ url: ROUTES.login })
    }
  })
}

const links = [
  { label: '隐私与授权管理', desc: '查看并撤回已授予的授权', url: ROUTES.privacyAuth },
  { label: '账号注销', desc: '注销账号与数据清理说明', url: ROUTES.deleteAccount },
  { label: '帮助与客服', desc: '常见问题与反馈入口', url: ROUTES.help },
  { label: '关于发小蜜', desc: '品牌故事、版本与声明', url: ROUTES.about }
]
</script>

<template>
  <HbPage title="设置与安全" :back="true">
    <view class="hb-mt-2">
      <text class="hb-card-title">运行模式</text>
      <text class="hb-muted settings-sub">演示模式与正式模式数据隔离；切换后将重新进入首页。</text>

      <view v-if="appStore.demoEnabled" class="mode-list">
        <view class="mode-card hb-press" :class="{ 'mode-card--on': appStore.isDemoMode }" @click="switchMode('demo')">
          <view class="mode-card__top">
            <text class="mode-card__title">演示模式</text>
            <HbTag v-if="appStore.isDemoMode" variant="gold">当前模式</HbTag>
            <HbTag v-else variant="gray">可切换</HbTag>
          </view>
          <text class="mode-card__desc">自动登录隔离演示账号，展示完整界面与演示数据，所有相关内容标注“演示数据”。适合比赛展示与产品体验。</text>
        </view>
        <view class="mode-card hb-press" :class="{ 'mode-card--on': !appStore.isDemoMode }" @click="switchMode('production')">
          <view class="mode-card__top">
            <text class="mode-card__title">正式模式</text>
            <HbTag v-if="!appStore.isDemoMode" variant="green">当前模式</HbTag>
            <HbTag v-else variant="gray">可切换</HbTag>
          </view>
          <text class="mode-card__desc">面向真实用户，只展示真实数据与真实功能状态；未接入的能力会明确说明，不会用演示数据冒充结果。</text>
        </view>
      </view>
      <HbCard v-else class="hb-mt-3">
        <text class="hb-body">当前构建已关闭演示入口（VITE_ENABLE_DEMO_MODE=false 或后端 DEMO_MODE=false），仅可使用正式模式。</text>
      </HbCard>
    </view>

    <view class="hb-mt-5">
      <text class="hb-card-title">服务状态</text>
      <HbCard class="hb-mt-3" padding="14px 16px">
        <view class="info-row"><text class="info-row__k">后端服务</text><HbTag :variant="appStore.backendStatus === 'online' ? 'green' : 'gold'">{{ backendText }}</HbTag></view>
        <view class="info-row"><text class="info-row__k">客户端版本</text><text class="info-row__v">v{{ APP_VERSION }}</text></view>
        <view class="info-row"><text class="info-row__k">运行平台</text><text class="info-row__v">{{ getPlatformLabel() }}</text></view>
        <view class="info-row"><text class="info-row__k">服务端版本</text><text class="info-row__v">{{ appStore.meta?.version || '未知' }}</text></view>
        <view class="info-row"><text class="info-row__k">服务端环境</text><text class="info-row__v">{{ appStore.meta?.app_env || '未知' }}</text></view>
        <view class="info-row"><text class="info-row__k">演示入口</text><text class="info-row__v">{{ appStore.demoEnabled ? '已开启' : '已关闭' }}</text></view>
        <HbButton variant="soft" size="md" class="hb-mt-3" :loading="checking" @click="checkConnection">检查服务连接</HbButton>
      </HbCard>
    </view>

    <view class="hb-mt-5">
      <text class="hb-card-title">隐私与账号</text>
      <HbCard class="hb-mt-3" padding="4px 16px">
        <view v-for="item in links" :key="item.label" class="link-row hb-press" @click="go(item.url)">
          <view class="hb-flex-1">
            <text class="link-row__label">{{ item.label }}</text>
            <text class="link-row__desc">{{ item.desc }}</text>
          </view>
          <uni-icons type="right" size="15" color="#B9AEA7" />
        </view>
      </HbCard>
    </view>

    <view v-if="userStore.isLoggedIn" class="settings-actions">
      <HbButton variant="ghost" size="md" @click="logout">退出登录</HbButton>
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      安全提示：API 密钥仅保存在服务端环境变量中，前端不保存任何模型密钥；演示模式关闭时，演示登录与演示数据接口会被服务端拒绝。
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.settings-sub {
  display: block;
  margin-top: 4px;
  line-height: 1.6;
}

.mode-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.mode-card {
  background: #fff;
  border-radius: 16px;
  padding: 14px 16px;
  border: 1.5px solid var(--hb-line);
  box-shadow: var(--hb-shadow-card);
}

.mode-card--on {
  border-color: var(--hb-primary);
  background: #fff8f9;
}

.mode-card__top {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.mode-card__title {
  font-size: 15px;
  font-weight: 600;
  color: var(--hb-text);
}

.mode-card__desc {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.info-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 8px 0;
}

.info-row__k {
  font-size: 13px;
  color: var(--hb-text-2);
}

.info-row__v {
  font-size: 13px;
  color: var(--hb-text);
  font-weight: 500;
}

.link-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  padding: 12px 0;
  border-bottom: 1px solid var(--hb-line);
}

.link-row:last-child {
  border-bottom: none;
}

.link-row__label {
  display: block;
  font-size: 14px;
  font-weight: 500;
  color: var(--hb-text);
}

.link-row__desc {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.settings-actions {
  margin-top: 20px;
}
</style>
