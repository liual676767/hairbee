<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { authState } from '../stores/auth'
import { toast } from '../stores/ui'
import type { IntegrationStatus, UserPublic } from '../types'

const loading = ref(true)
const loadError = ref('')
const user = ref<UserPublic | null>(null)
const smsStatus = ref<IntegrationStatus | null>(null)

const phone = ref('')
const code = ref('')
const error = ref('')
const sending = ref(false)
const binding = ref(false)
const devCode = ref('')
const devHint = ref('')
const countdown = ref(0)
const expiresIn = ref(0)
let timer: number | undefined

const phoneValid = computed(() => /^1[3-9]\d{9}$/.test(phone.value))
const codeValid = computed(() => /^\d{6}$/.test(code.value))
const sendLabel = computed(() => {
  if (sending.value) return '发送中…'
  if (countdown.value > 0) return `${countdown.value}s 后重发`
  return devCode.value ? '重新获取验证码' : '获取验证码'
})

function startCountdown(seconds: number) {
  window.clearInterval(timer)
  countdown.value = seconds
  timer = window.setInterval(() => {
    countdown.value = Math.max(0, countdown.value - 1)
    if (countdown.value === 0) window.clearInterval(timer)
  }, 1000)
}

function onPhoneInput(event: Event) {
  const input = event.target as HTMLInputElement
  phone.value = input.value.replace(/\D/g, '').slice(0, 11)
  input.value = phone.value
  error.value = ''
  devCode.value = ''
  devHint.value = ''
}

function onCodeInput(event: Event) {
  const input = event.target as HTMLInputElement
  code.value = input.value.replace(/\D/g, '').slice(0, 6)
  input.value = code.value
  error.value = ''
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const [profile, integrations] = await Promise.all([ucApi.profile(), ucApi.integrations()])
    user.value = profile.user
    smsStatus.value = integrations.integrations.sms
  } catch (e) {
    loadError.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function sendCode() {
  if (sending.value || countdown.value > 0) return
  error.value = ''
  if (!phoneValid.value) {
    error.value = '请输入正确的 11 位大陆手机号'
    return
  }
  sending.value = true
  try {
    const data = await ucApi.sendPhoneCode(phone.value)
    devCode.value = data.dev_code || ''
    devHint.value = data.dev_code ? '本地开发适配器已生成验证码（仅开发环境展示）' : '验证码已发送，请查收短信'
    expiresIn.value = data.expires_in
    startCountdown(data.resend_after || 60)
    toast('验证码已发送')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    sending.value = false
  }
}

function fillDevCode() {
  if (devCode.value) code.value = devCode.value
}

async function bind() {
  if (binding.value) return
  error.value = ''
  if (!phoneValid.value) {
    error.value = '请输入正确的 11 位大陆手机号'
    return
  }
  if (!codeValid.value) {
    error.value = '请输入 6 位数字验证码'
    return
  }
  binding.value = true
  try {
    const data = await ucApi.bindPhone(phone.value, code.value)
    user.value = data.user
    authState.user = data.user
    toast(data.message)
    code.value = ''
    devCode.value = ''
    devHint.value = ''
    countdown.value = 0
    window.clearInterval(timer)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    binding.value = false
  }
}

onMounted(load)
onBeforeUnmount(() => window.clearInterval(timer))
</script>

<template>
  <main class="page">
    <PageHeader title="手机号绑定" subtitle="用于登录、找回账号与安全验证" />

    <div class="body-pad">
      <ErrorBlock v-if="loadError" :message="loadError" @retry="load" />
      <div v-else-if="loading" class="stack">
        <div class="skeleton" style="height: 104px; border-radius: 22px" />
        <div class="skeleton" style="height: 260px; border-radius: 24px" />
      </div>
      <template v-else>
        <section class="current-card" data-testid="phone-current">
          <span class="icon-tile sage" style="width: 44px; height: 44px; border-radius: 15px"><AppIcon name="phone" :size="21" /></span>
          <div class="grow">
            <div class="tiny muted">当前绑定手机号</div>
            <div class="current-number num">{{ user?.phone_bound ? user.phone_masked : '尚未绑定手机号' }}</div>
            <div class="tiny muted" style="margin-top: 2px">
              {{ user?.phone_bound ? '可直接用手机号 + 密码登录' : '绑定后可使用手机号登录，并用于安全验证' }}
            </div>
          </div>
          <span class="tag" :class="user?.phone_bound ? 'tag-success' : 'tag-warn'">{{ user?.phone_bound ? '已绑定' : '未绑定' }}</span>
        </section>

        <section class="card form-card">
          <div class="step-head">
            <span class="step-no">1</span>
            <div>
              <h2>{{ user?.phone_bound ? '更换为新的手机号' : '输入要绑定的手机号' }}</h2>
              <p>一个手机号只能绑定一个发小蜜账号</p>
            </div>
          </div>
          <div class="field">
            <label for="phone-input">手机号</label>
            <div class="phone-field">
              <span class="prefix">+86</span>
              <input
                id="phone-input"
                class="input phone-input"
                type="tel"
                inputmode="numeric"
                autocomplete="tel"
                maxlength="11"
                placeholder="请输入 11 位手机号"
                :value="phone"
                data-testid="phone-input"
                @input="onPhoneInput"
              />
            </div>
          </div>
          <button
            type="button"
            class="btn btn-dark btn-block"
            style="margin-top: 12px"
            :disabled="sending || countdown > 0"
            data-testid="phone-send"
            @click="sendCode"
          >
            <AppIcon name="message" :size="16" />{{ sendLabel }}
          </button>

          <div v-if="devCode" class="dev-code-box" data-testid="phone-dev-code">
            <div class="between">
              <div>
                <div class="tiny muted">本地开发验证码（仅开发环境展示，{{ expiresIn }} 秒内有效）</div>
                <div class="dev-code num">{{ devCode }}</div>
              </div>
              <button type="button" class="btn btn-soft btn-sm" data-testid="phone-fill-code" @click="fillDevCode">填入验证码</button>
            </div>
            <p class="tiny muted" style="margin-top: 4px">{{ devHint }}</p>
          </div>
          <p v-else-if="devHint" class="form-hint" style="margin-top: 8px">{{ devHint }}</p>
        </section>

        <section class="card form-card">
          <div class="step-head">
            <span class="step-no">2</span>
            <div>
              <h2>输入验证码完成绑定</h2>
              <p>验证码 5 分钟内有效，连续输错 5 次需重新获取</p>
            </div>
          </div>
          <div class="field">
            <label for="phone-code">短信验证码</label>
            <input
              id="phone-code"
              class="input code-input num"
              type="text"
              inputmode="numeric"
              autocomplete="one-time-code"
              maxlength="6"
              placeholder="6 位数字验证码"
              :value="code"
              data-testid="phone-code"
              @input="onCodeInput"
            />
          </div>
          <p v-if="error" class="form-error" role="alert" style="margin-top: 12px" data-testid="phone-error">{{ error }}</p>
          <button
            type="button"
            class="btn btn-primary btn-block btn-lg"
            style="margin-top: 14px"
            :disabled="binding"
            data-testid="phone-bind"
            @click="bind"
          >
            <AppIcon name="shield" :size="17" />{{ binding ? '正在验证…' : user?.phone_bound ? '验证并更换手机号' : '验证并绑定手机号' }}
          </button>
        </section>

        <section class="unconfigured-box" style="margin-top: 14px">
          <span class="icon-tile grey"><AppIcon name="info" :size="19" /></span>
          <div class="grow">
            <div class="row wrap" style="gap: 6px">
              <h4>短信适配器状态</h4>
              <span class="tag" :class="smsStatus?.configured ? 'tag-success' : 'tag-unconfigured'">
                {{ smsStatus?.configured ? '本地开发适配器' : '未配置' }}
              </span>
            </div>
            <p>
              {{ smsStatus?.message || '正在读取适配器状态…' }}。绑定前请确认手机号为你本人所有；手机号仅用于登录与安全验证。
            </p>
            <p v-if="smsStatus" class="tiny muted" style="margin-top: 4px">provider: {{ smsStatus.provider }} · mode: {{ smsStatus.mode }}</p>
          </div>
        </section>

        <p class="form-hint" style="margin-top: 14px; padding: 0 4px">
          更换手机号后，原手机号将自动解绑，后续请使用新手机号登录。如遇手机号已被其他账号占用，请先联系该账号处理或使用账号注销功能。
        </p>
      </template>
    </div>
  </main>
</template>

<style scoped>
.current-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 15px;
  border-radius: 22px;
  background:
    radial-gradient(circle at 96% 0%, rgba(240, 187, 102, 0.22), transparent 52%),
    var(--surface);
  box-shadow: var(--shadow-sm);
  border: 1px solid rgba(255, 255, 255, 0.85);
}

.current-number {
  margin-top: 1px;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 0.03em;
  line-height: 1.35;
}

.form-card {
  margin-top: 14px;
}

.step-head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 14px;
}

.step-head h2 {
  font-size: 14.5px;
  font-weight: 700;
  line-height: 1.4;
}

.step-head p {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--muted);
}

.step-no {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--primary-soft);
  color: var(--primary-deep);
  font-size: 12px;
  font-weight: 700;
}

.phone-field {
  position: relative;
}

.phone-field .prefix {
  position: absolute;
  left: 14px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-2);
  padding-right: 9px;
  border-right: 1px solid var(--line);
}

.phone-input {
  padding-left: 62px;
  letter-spacing: 0.04em;
}

.code-input {
  letter-spacing: 0.3em;
  font-size: 18px;
  font-weight: 600;
  text-align: center;
}

.dev-code-box {
  margin-top: 12px;
  padding: 11px 12px;
  border-radius: 15px;
  background: #fbf4e7;
  border: 1px dashed rgba(170, 113, 38, 0.36);
}

.dev-code {
  margin-top: 1px;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: 0.22em;
  color: #89581c;
}
</style>
