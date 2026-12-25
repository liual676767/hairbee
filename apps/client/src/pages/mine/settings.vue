<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'
import { getPlatformLabel } from '@/adapters/platform'

const appStore = useAppStore()
const userStore = useUserStore()
const checking = ref(false)

const backendText = computed(() => {
  if (appStore.backendStatus === 'online') return '已连接'
  if (appStore.backendStatus === 'offline') return '未连接'
  return '检测中'
})

const modeLabel = computed(() => (appStore.isDemoMode ? '演示模式' : '正式模式'))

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
        ? '演示模式将自动登录隔离的演示账号，并展示明确标注「演示数据」的示例内容，不会影响正式用户数据。'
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
  { label: '账号注销', desc: '注销账号与数据清理说明', url: ROUTES.deleteAccount, danger: true },
  { label: '帮助与客服', desc: '常见问题与反馈入口', url: ROUTES.help },
  { label: '关于发小蜜', desc: '品牌故事、版本与声明', url: ROUTES.about }
]
</script>

<template>
  <HbPage title="设置与安全" :back="true">
    <!-- 运行模式：分段控件（HbChip），不再使用原生 picker -->
    <HbCard>
      <view class="hb-between">
        <text class="st-title">运行模式</text>
        <HbTag :variant="appStore.isDemoMode ? 'gold' : 'green'">{{ modeLabel }}</HbTag>
      </view>
      <text class="st-sub">演示模式与正式模式数据隔离；切换后会重新进入首页。</text>

      <view v-if="appStore.demoEnabled" class="st-modes">
        <HbChip label="演示模式" :active="appStore.isDemoMode" @click="switchMode('demo')" />
        <HbChip label="正式模式" :active="!appStore.isDemoMode" @click="switchMode('production')" />
      </view>
      <view v-else class="st-note">当前构建已关闭演示入口，仅可使用正式模式。</view>

      <view class="st-mode-desc">
        <text class="st-mode-desc__text">
          {{
            appStore.isDemoMode
              ? '演示模式：自动登录隔离演示账号，展示标注「演示数据」的完整界面，适合比赛展示与产品体验。'
              : '正式模式：只展示真实数据与真实功能状态，未接入的能力会明确说明，不会用演示数据冒充结果。'
          }}
        </text>
      </view>
    </HbCard>

    <!-- 服务状态 -->
    <view class="hb-mt-5">
      <text class="st-title">服务状态</text>
      <HbCard class="hb-mt-3" padding="14px 16px">
        <view class="st-row"><text class="st-row__k">后端服务</text><HbTag :variant="appStore.backendStatus === 'online' ? 'green' : 'gold'">{{ backendText }}</HbTag></view>
        <view class="st-row"><text class="st-row__k">运行平台</text><text class="st-row__v">{{ getPlatformLabel() }}</text></view>
        <view class="st-row"><text class="st-row__k">服务端版本</text><text class="st-row__v">{{ appStore.meta?.version || '未知' }}</text></view>
        <view class="st-row"><text class="st-row__k">服务端环境</text><text class="st-row__v">{{ appStore.meta?.app_env || '未知' }}</text></view>
        <view class="st-row"><text class="st-row__k">演示入口</text><text class="st-row__v">{{ appStore.demoEnabled ? '已开启' : '已关闭' }}</text></view>
        <HbButton variant="soft" size="md" class="hb-mt-3" :loading="checking" @click="checkConnection">检查服务连接</HbButton>
      </HbCard>
    </view>

    <!-- 隐私与账号 -->
    <view class="hb-mt-5">
      <text class="st-title">隐私与账号</text>
      <view class="st-rows">
        <view v-for="item in links" :key="item.label" class="st-link" @click="go(item.url)">
          <view class="st-link__main">
            <text class="st-link__label" :class="{ 'st-link__label--danger': item.danger }">{{ item.label }}</text>
            <text class="st-link__desc">{{ item.desc }}</text>
          </view>
          <uni-icons type="right" size="14" color="#8D837C" />
        </view>
      </view>
    </view>

    <view v-if="userStore.isLoggedIn" class="st-logout">
      <HbButton variant="ghost" size="md" @click="logout">退出登录</HbButton>
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      安全提示：API 密钥仅保存在服务端环境变量中，前端不保存任何模型密钥；演示模式关闭时，演示登录与演示数据接口会被服务端拒绝。
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.st-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.st-sub {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-3);
}

.st-modes {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 12px;
}

.st-note {
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-neutral-soft);
  font-size: var(--hb-font-sm);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.st-mode-desc {
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-bg);
}

.st-mode-desc__text {
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.st-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 0;
}

.st-row__k {
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
}

.st-row__v {
  font-size: var(--hb-font-sm);
  color: var(--hb-text);
  font-weight: 500;
  text-align: right;
}

.st-rows {
  margin-top: 10px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 2px 14px;
}

.st-link {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  min-height: 56px;
  padding: 11px 0;
  border-bottom: 1px solid var(--hb-line);
}

.st-link:last-child {
  border-bottom: none;
}

.st-link__main {
  flex: 1;
  min-width: 0;
}

.st-link__label {
  display: block;
  font-size: var(--hb-font-base);
  font-weight: 500;
  color: var(--hb-text);
}

.st-link__label--danger {
  color: var(--hb-danger);
}

.st-link__desc {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.st-logout {
  margin-top: 20px;
}
</style>
