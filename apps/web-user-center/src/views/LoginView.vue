<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import { AUTH_MODE } from '../api/foundationAuth'
import { errorText } from '../api/http'
import { login, register } from '../stores/auth'
import { toast } from '../stores/ui'

const route = useRoute()
const router = useRouter()

const mode = ref<'login' | 'register'>('login')
const busy = ref(false)
const error = ref('')
const docModal = ref<{ open: boolean; title: string; body: string[] }>({ open: false, title: '', body: [] })

const loginForm = reactive({ username: '', password: '' })
const registerForm = reactive({ username: '', nickname: '', password: '', invite_code: '', agreed: false })

// 第六阶段集成：统一模式（VITE_AUTH_MODE=foundation）下账号由第一阶段权威认证管理，
// 只接受邮箱或手机号；默认模式保持第五阶段原有「用户名」规则，行为不变。
const UNIFIED = AUTH_MODE === 'foundation'
const usernameRule = UNIFIED
  ? /^(1[3-9]\d{9}|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})$/
  : /^[A-Za-z][A-Za-z0-9_]{2,19}$/
const usernameError = UNIFIED ? '请输入邮箱或手机号' : '用户名需以字母开头，3–20 位字母、数字或下划线'
const loginEmptyError = UNIFIED ? '请输入邮箱/手机号和密码' : '请输入用户名和密码'

if (route.query.expired) {
  toast('登录已过期，请重新登录', 'info')
}
if (typeof route.query.invite === 'string') {
  mode.value = 'register'
  registerForm.invite_code = route.query.invite.toUpperCase()
}

function switchMode(next: 'login' | 'register') {
  mode.value = next
  error.value = ''
}

function fillDemo() {
  loginForm.username = 'demo'
  loginForm.password = 'Hairbee@2026'
  mode.value = 'login'
  error.value = ''
}

function afterAuth() {
  const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
  const target = redirect.startsWith('/') && !redirect.startsWith('//') ? redirect : '/'
  router.replace(target)
}

async function submitLogin() {
  if (busy.value) return
  error.value = ''
  if (!loginForm.username.trim() || !loginForm.password) {
    error.value = loginEmptyError
    return
  }
  busy.value = true
  try {
    const user = await login(loginForm.username.trim(), loginForm.password)
    toast(`欢迎回来，${user.nickname}`)
    afterAuth()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}

async function submitRegister() {
  if (busy.value) return
  error.value = ''
  if (!usernameRule.test(registerForm.username.trim())) {
    error.value = usernameError
    return
  }
  if (registerForm.password.length < 8 || !/[A-Za-z]/.test(registerForm.password) || !/\d/.test(registerForm.password)) {
    error.value = '密码至少 8 位，且同时包含字母和数字'
    return
  }
  if (!registerForm.agreed) {
    error.value = '请先阅读并同意《隐私政策》与《用户协议》'
    return
  }
  busy.value = true
  try {
    const user = await register({
      username: registerForm.username.trim(),
      password: registerForm.password,
      nickname: registerForm.nickname.trim(),
      invite_code: registerForm.invite_code.trim().toUpperCase(),
      agreed: registerForm.agreed,
    })
    toast(`注册成功，${user.nickname}，100 蜜豆已到账`)
    afterAuth()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}

function openDoc(kind: 'privacy' | 'terms') {
  if (kind === 'privacy') {
    docModal.value = {
      open: true,
      title: '隐私政策（摘要）',
      body: [
        '我们仅收集为你提供发质分析、养护计划与个人中心服务所必需的信息：账号资料、你主动填写的发质情况、上传的照片与打卡记录。',
        '手机号仅用于登录与安全验证；头皮照片、脱发情况等敏感个人信息需单独授权后方可处理，可随时在「隐私授权管理」中撤回。',
        '你可以在「数据删除」中立即删除报告、收藏、打卡等数据，或通过「账号注销」删除账号及全部个人数据。',
        '微信、支付、邀请奖励等外部服务尚未接入，未接入期间不会向第三方共享你的个人信息。',
      ],
    }
  } else {
    docModal.value = {
      open: true,
      title: '用户协议（摘要）',
      body: [
        '发小蜜提供发质记录、护理建议与习惯打卡工具，不替代皮肤科医生或专业医疗诊断；如头皮出现红肿、疼痛、渗液或突然斑秃，请及时就医。',
        '请妥善保管账号与密码，不要将验证码告知他人。一个手机号只能绑定一个账号。',
        '蜜豆积分与连续打卡奖励仅用于站内激励，不可兑换现金；每个奖励档位仅可领取一次，系统通过幂等键防止重复领取。',
        '会员购买、优惠券核销与邀请奖励发放依赖尚未接入的支付/奖励服务，当前不会向你收取任何费用。',
      ],
    }
  }
}
</script>

<template>
  <main class="login-page">
    <div class="login-hero">
      <div class="hero-orb orb-one" />
      <div class="hero-orb orb-two" />
      <div class="brand-row">
        <span class="brand-mark"><AppIcon name="honey" :size="24" :stroke="1.9" /></span>
        <div>
          <div class="brand-name display-title">发小蜜</div>
          <div class="brand-en">HAIRBEE · 个人中心</div>
        </div>
      </div>
      <div class="hero-copy">
        <h1 class="display-title">把养护，<br />变成每天的小习惯。</h1>
        <p>记录发质变化，坚持 21 天养护计划，让每一次打卡都看得见。</p>
      </div>
      <div class="hero-badges">
        <span><AppIcon name="check-circle" :size="14" />每日打卡</span>
        <span><AppIcon name="trend" :size="14" />趋势对比</span>
        <span><AppIcon name="shield" :size="14" />隐私可控</span>
      </div>
    </div>

    <section class="login-sheet">
      <div class="auth-tabs" role="tablist">
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'login'"
          :class="{ active: mode === 'login' }"
          data-testid="tab-login"
          @click="switchMode('login')"
        >
          登录
        </button>
        <button
          type="button"
          role="tab"
          :aria-selected="mode === 'register'"
          :class="{ active: mode === 'register' }"
          data-testid="tab-register"
          @click="switchMode('register')"
        >
          注册新账号
        </button>
      </div>

      <form v-if="mode === 'login'" class="stack" novalidate @submit.prevent="submitLogin">
        <div class="field">
          <label for="login-username">{{ UNIFIED ? '邮箱或手机号' : '用户名或手机号' }}</label>
          <input
            id="login-username"
            v-model="loginForm.username"
            class="input"
            name="username"
            autocomplete="username"
            :placeholder="UNIFIED ? '请输入注册邮箱或手机号' : '请输入用户名或已绑定手机号'"
            data-testid="login-username"
          />
        </div>
        <div class="field">
          <label for="login-password">登录密码</label>
          <input
            id="login-password"
            v-model="loginForm.password"
            class="input"
            type="password"
            name="password"
            autocomplete="current-password"
            placeholder="请输入密码"
            data-testid="login-password"
          />
        </div>
        <p v-if="error" class="form-error" role="alert" data-testid="auth-error">{{ error }}</p>
        <button type="submit" class="btn btn-primary btn-lg btn-block" :disabled="busy" data-testid="login-submit">
          <span v-if="busy" class="spinner" />
          {{ busy ? '正在登录…' : '登录发小蜜' }}
        </button>
        <button v-if="!UNIFIED" type="button" class="demo-fill" data-testid="fill-demo" @click="fillDemo">
          <span class="icon-tile" style="width: 34px; height: 34px; border-radius: 11px"><AppIcon name="sparkle" :size="17" /></span>
          <span class="grow">
            <span class="strong" style="display: block; font-size: 13px">一键填入演示账号</span>
            <span class="muted tiny">demo / Hairbee@2026（含 4 份报告与 5 天打卡记录）</span>
          </span>
          <AppIcon name="chevron-right" :size="16" class="muted" />
        </button>
      </form>

      <form v-else class="stack" novalidate @submit.prevent="submitRegister">
        <div class="field">
          <label for="reg-username">{{ UNIFIED ? '邮箱或手机号' : '用户名' }}</label>
          <input
            id="reg-username"
            v-model="registerForm.username"
            class="input"
            name="username"
            autocomplete="username"
            :placeholder="UNIFIED ? '请输入邮箱或手机号' : '字母开头，3–20 位字母、数字或下划线'"
            data-testid="register-username"
          />
        </div>
        <div class="field">
          <label for="reg-nickname">昵称（选填）</label>
          <input
            id="reg-nickname"
            v-model="registerForm.nickname"
            class="input"
            name="nickname"
            maxlength="20"
            placeholder="大家怎么称呼你"
            data-testid="register-nickname"
          />
        </div>
        <div class="field">
          <label for="reg-password">设置密码</label>
          <input
            id="reg-password"
            v-model="registerForm.password"
            class="input"
            type="password"
            name="new-password"
            autocomplete="new-password"
            placeholder="至少 8 位，包含字母和数字"
            data-testid="register-password"
          />
        </div>
        <div v-if="!UNIFIED" class="field">
          <label for="reg-invite">邀请码（选填）</label>
          <input
            id="reg-invite"
            v-model="registerForm.invite_code"
            class="input"
            name="invite"
            maxlength="16"
            placeholder="填写好友的邀请码"
            data-testid="register-invite"
            style="text-transform: uppercase"
          />
        </div>
        <label class="agree-row">
          <input v-model="registerForm.agreed" type="checkbox" data-testid="register-agree" />
          <span>
            我已阅读并同意
            <button type="button" class="text-link" data-testid="login-policy-btn" @click.prevent="openDoc('privacy')">《隐私政策》</button>
            与
            <button type="button" class="text-link" data-testid="login-terms-btn" @click.prevent="openDoc('terms')">《用户协议》</button>
          </span>
        </label>
        <p v-if="error" class="form-error" role="alert" data-testid="auth-error">{{ error }}</p>
        <button type="submit" class="btn btn-primary btn-lg btn-block" :disabled="busy" data-testid="register-submit">
          <span v-if="busy" class="spinner" />
          {{ busy ? '正在创建账号…' : '注册并开始养护' }}
        </button>
        <p class="form-hint center">注册即送 100 蜜豆新友见面礼与一张 15 元新客立减券</p>
      </form>
    </section>

    <AppModal v-model="docModal.open" :title="docModal.title" subtitle="当前版本 2026-12-01">
      <div class="stack-sm">
        <p v-for="(paragraph, index) in docModal.body" :key="index" class="ink-2" style="font-size: 13px; line-height: 1.75">
          {{ paragraph }}
        </p>
      </div>
      <template #footer>
        <button type="button" class="btn btn-dark btn-block" @click="docModal.open = false">我已阅读</button>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  background: var(--bg);
  padding-bottom: 28px;
}

.login-hero {
  position: relative;
  overflow: hidden;
  padding: 30px 24px 62px;
  color: #fff4e2;
  background:
    radial-gradient(circle at 86% 18%, rgba(240, 184, 75, 0.45), transparent 38%),
    linear-gradient(155deg, #3e2b21 0%, #4c3224 48%, #6e4528 100%);
  border-radius: 0 0 36px 36px;
}

.hero-orb {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}

.orb-one {
  width: 180px;
  height: 180px;
  right: -62px;
  bottom: -70px;
  background: radial-gradient(circle at 35% 35%, rgba(255, 214, 137, 0.45), transparent 68%);
  border: 1px solid rgba(255, 223, 170, 0.2);
}

.orb-two {
  width: 86px;
  height: 86px;
  right: 46px;
  top: 24px;
  border: 1px solid rgba(255, 223, 170, 0.22);
  background: rgba(255, 223, 170, 0.06);
}

.brand-row {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 14px;
  color: #4a2f16;
  background: linear-gradient(140deg, #ffe0a3, #efb34e);
  box-shadow: 0 8px 18px rgba(0, 0, 0, 0.22);
}

.brand-name {
  font-size: 20px;
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: 0.08em;
}

.brand-en {
  margin-top: 2px;
  font-size: 9.5px;
  letter-spacing: 0.18em;
  color: rgba(255, 236, 208, 0.62);
}

.hero-copy {
  position: relative;
  margin-top: 34px;
}

.hero-copy h1 {
  font-size: 30px;
  line-height: 1.32;
  font-weight: 700;
  letter-spacing: 0.03em;
}

.hero-copy p {
  margin-top: 12px;
  max-width: 290px;
  font-size: 13px;
  line-height: 1.7;
  color: rgba(255, 238, 214, 0.74);
}

.hero-badges {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 22px;
}

.hero-badges span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  color: #ffebd0;
  background: rgba(255, 246, 230, 0.12);
  border: 1px solid rgba(255, 232, 198, 0.16);
  backdrop-filter: blur(6px);
}

.login-sheet {
  position: relative;
  z-index: 2;
  margin: -34px 16px 0;
  padding: 18px 18px 22px;
  background: var(--surface);
  border-radius: 28px;
  box-shadow: 0 18px 42px rgba(56, 35, 19, 0.14);
}

.auth-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  padding: 4px;
  margin-bottom: 18px;
  border-radius: 16px;
  background: #f3ebe0;
}

.auth-tabs button {
  border: none;
  background: transparent;
  border-radius: 12px;
  padding: 10px 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--muted);
  transition: all 0.18s ease;
}

.auth-tabs button.active {
  background: var(--surface);
  color: var(--ink);
  box-shadow: 0 4px 12px rgba(80, 50, 25, 0.1);
}

.demo-fill {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  margin-top: 4px;
  padding: 11px 12px;
  border-radius: 16px;
  border: 1px dashed rgba(133, 93, 43, 0.32);
  background: #fdf7ee;
  text-align: left;
  transition: background 0.15s ease;
}

.demo-fill:active {
  background: #f8eedf;
}

.agree-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--ink-2);
}

.agree-row input {
  margin-top: 3px;
  width: 15px;
  height: 15px;
  accent-color: var(--primary);
  flex-shrink: 0;
}

.spinner {
  width: 15px;
  height: 15px;
  border: 2px solid rgba(255, 255, 255, 0.4);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
