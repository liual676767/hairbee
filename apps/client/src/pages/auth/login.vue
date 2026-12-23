<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go } from '@/router/navigation'
import { describeError } from '@/utils/errors'

const appStore = useAppStore()
const userStore = useUserStore()

const tab = ref<'login' | 'register'>('login')
const showForm = ref(!appStore.isDemoMode || !appStore.demoEnabled)
const pending = ref(false)
const errorMsg = ref('')

const form = reactive({
  account: '',
  password: '',
  nickname: '',
  consent: false
})

const canSubmit = computed(() => {
  if (pending.value) return false
  if (form.account.trim().length < 4) return false
  if (form.password.length < (tab.value === 'register' ? 8 : 1)) return false
  if (tab.value === 'register' && (!form.nickname.trim() || !form.consent)) return false
  return true
})

async function enterDemo() {
  if (pending.value) return
  pending.value = true
  errorMsg.value = ''
  try {
    if (!appStore.isDemoMode) appStore.setRuntimeMode('demo')
    await userStore.loginDemo()
    await appStore.loadDemoOverview().catch(() => null)
    uni.reLaunch({ url: '/pages/home/index' })
  } catch (e) {
    errorMsg.value = describeError(e)
  } finally {
    pending.value = false
  }
}

async function submit() {
  if (!canSubmit.value) {
    if (tab.value === 'register' && !form.consent) errorMsg.value = '请先勾选同意隐私政策与用户协议'
    return
  }
  pending.value = true
  errorMsg.value = ''
  try {
    if (tab.value === 'login') {
      await userStore.login(form.account.trim(), form.password)
    } else {
      await userStore.register({
        account: form.account.trim(),
        password: form.password,
        nickname: form.nickname.trim(),
        consent_privacy: form.consent
      })
    }
    if (appStore.isDemoMode) {
      // 正式账号在演示模式下登录成功时，自动切回正式模式，避免演示数据与正式数据混淆
      appStore.setRuntimeMode('production')
    }
    uni.reLaunch({ url: '/pages/home/index' })
  } catch (e) {
    errorMsg.value = describeError(e)
  } finally {
    pending.value = false
  }
}

function switchTab(next: 'login' | 'register') {
  tab.value = next
  errorMsg.value = ''
}

function openDemoMode() {
  if (!appStore.demoEnabled) return
  appStore.setRuntimeMode('demo')
  enterDemo()
}

function goPrivacy() {
  go('/pages/legal/privacy-consent')
}
</script>

<template>
  <HbPage title="登录 / 注册" :back="true">
    <view v-if="appStore.isDemoMode && appStore.demoEnabled && !showForm" class="login-demo">
      <image class="login-demo__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <text class="login-demo__badge">演示模式</text>
      <text class="login-demo__title">一键体验发小蜜完整界面</text>
      <text class="login-demo__desc">演示账号与正式数据完全隔离，所有展示内容均标注“演示数据”，不会写入任何正式用户数据。</text>
      <HbButton size="lg" :loading="pending" icon="scan" @click="enterDemo">一键进入演示账号</HbButton>
      <text v-if="errorMsg" class="login-error">{{ errorMsg }}</text>
      <text class="login-demo__switch hb-press" @click="showForm = true">使用正式账号登录 / 注册</text>
    </view>

    <template v-else>
      <view class="login-head">
        <image class="login-head__bee" src="/static/brand/bee.png" mode="aspectFit" />
        <view class="hb-flex-1">
          <text class="hb-h2">{{ appStore.isDemoMode ? '正式账号登录' : '欢迎回来' }}</text>
          <text class="hb-muted">{{ appStore.isDemoMode ? '登录后将自动切换为正式模式' : '登录后可保存报告、养护计划与偏好设置' }}</text>
        </view>
      </view>

      <view v-if="!appStore.isDemoMode" class="login-tabs">
        <view class="login-tabs__item" :class="{ 'login-tabs__item--on': tab === 'login' }" @click="switchTab('login')">登录</view>
        <view class="login-tabs__item" :class="{ 'login-tabs__item--on': tab === 'register' }" @click="switchTab('register')">注册</view>
      </view>

      <view class="hb-card hb-mt-4 login-form">
        <view v-if="tab === 'register'" class="login-field">
          <text class="hb-label">昵称</text>
          <input v-model="form.nickname" class="hb-input" placeholder="怎么称呼你（1-30 字）" maxlength="30" />
        </view>
        <view class="login-field">
          <text class="hb-label">手机号或邮箱</text>
          <input v-model="form.account" class="hb-input" placeholder="请输入手机号或邮箱" maxlength="120" />
        </view>
        <view class="login-field">
          <text class="hb-label">密码</text>
          <input v-model="form.password" class="hb-input" password placeholder="请输入密码" maxlength="64" />
          <text v-if="tab === 'register'" class="hb-muted login-hint">至少 8 位，需同时包含字母和数字</text>
        </view>

        <view v-if="tab === 'register'" class="login-consent hb-press" @click="form.consent = !form.consent">
          <view class="login-consent__box" :class="{ 'login-consent__box--on': form.consent }">
            <uni-icons v-if="form.consent" type="checkmarkempty" size="13" color="#FFFFFF" />
          </view>
          <text class="login-consent__text">我已阅读并同意 <text class="hb-link" @click.stop="goPrivacy">《隐私政策与用户协议》</text></text>
        </view>

        <text v-if="errorMsg" class="login-error">{{ errorMsg }}</text>

        <HbButton size="lg" :loading="pending" :disabled="!canSubmit" @click="submit">
          {{ tab === 'login' ? '登录' : '注册并登录' }}
        </HbButton>

        <view class="login-links">
          <text v-if="tab === 'login'" class="hb-link hb-press" @click="switchTab('register')">还没有账号？去注册</text>
          <text v-else class="hb-link hb-press" @click="switchTab('login')">已有账号？去登录</text>
          <text v-if="appStore.demoEnabled" class="hb-link hb-press" @click="openDemoMode">进入演示模式</text>
        </view>
      </view>

      <view v-if="appStore.isDemoMode" class="login-back hb-press" @click="showForm = false">
        <uni-icons type="left" size="14" color="#C84262" />
        <text class="hb-link">返回演示模式一键体验</text>
      </view>
    </template>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      微信小程序内支持微信一键登录：服务端配置 WECHAT_APP_ID 与 WECHAT_APP_SECRET 后，小程序端将展示微信登录入口。
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.login-demo {
  margin-top: 18px;
  padding: 26px 20px 24px;
  border-radius: 22px;
  background: linear-gradient(160deg, #fff1f3 0%, #fff6ea 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10px;
}

.login-demo__bee {
  width: 104px;
  height: 104px;
}

.login-demo__badge {
  font-size: 12px;
  color: #7c5206;
  background: #fff6e3;
  border: 1px solid rgba(243, 184, 75, 0.4);
  padding: 4px 12px;
  border-radius: 999px;
  font-weight: 500;
}

.login-demo__title {
  font-size: 21px;
  font-weight: 700;
  color: var(--hb-text);
  margin-top: 2px;
}

.login-demo__desc {
  font-size: 13px;
  line-height: 1.7;
  color: var(--hb-text-2);
  margin-bottom: 8px;
}

.login-demo__switch {
  font-size: 13px;
  color: var(--hb-primary-dark);
  padding: 8px 4px;
  font-weight: 500;
}

.login-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 14px 2px 0;
}

.login-head__bee {
  width: 54px;
  height: 54px;
}

.login-head .hb-muted {
  display: block;
  margin-top: 2px;
}

.login-tabs {
  display: flex;
  flex-direction: row;
  margin-top: 16px;
  padding: 4px;
  border-radius: 999px;
  background: #f7efea;
}

.login-tabs__item {
  flex: 1;
  height: 38px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  color: var(--hb-text-2);
  border-radius: 999px;
  transition: all 180ms ease;
}

.login-tabs__item--on {
  background: #fff;
  color: var(--hb-primary-dark);
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(41, 36, 33, 0.06);
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.login-field {
  display: flex;
  flex-direction: column;
}

.login-hint {
  margin-top: 6px;
}

.login-consent {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
}

.login-consent__box {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  border: 1.5px solid #d9cbc3;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.login-consent__box--on {
  background: var(--hb-primary);
  border-color: var(--hb-primary);
}

.login-consent__text {
  font-size: 13px;
  color: var(--hb-text-2);
  line-height: 1.6;
}

.login-error {
  font-size: 13px;
  color: var(--hb-danger);
  line-height: 1.5;
}

.login-links {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 0 2px;
}

.login-back {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 16px 0 0;
}
</style>
