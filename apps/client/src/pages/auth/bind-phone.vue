<script setup lang="ts">
import { computed, ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, ROUTES } from '@/router/navigation'
import { maskPhone } from '@/utils/format'

const appStore = useAppStore()
const userStore = useUserStore()
const phone = ref('')
const code = ref('')
const sending = ref(false)
const countdown = ref(0)

const boundPhone = computed(() => userStore.user?.phone || '')
const isDemo = computed(() => appStore.isDemoMode && userStore.isDemoAccount)

let timer: ReturnType<typeof setInterval> | null = null

function sendCode() {
  if (countdown.value > 0) return
  if (!/^1[3-9]\d{9}$/.test(phone.value.trim())) {
    uni.showToast({ title: '请输入正确的 11 位手机号', icon: 'none' })
    return
  }
  // 第一阶段尚未接入短信服务商：明确提示未接入，不伪造验证码已发送
  uni.showModal({
    title: '短信服务尚未接入',
    content: '第一阶段未接入短信验证码服务，暂无法发送验证码。正式上线需配置短信服务商后启用手机号绑定。',
    showCancel: false,
    confirmText: '我知道了'
  })
}

function submit() {
  if (!code.value.trim()) {
    uni.showToast({ title: '请输入验证码', icon: 'none' })
    return
  }
  uni.showModal({
    title: '绑定服务尚未接入',
    content: '手机号绑定接口将在后续阶段接入。当前不会保存你输入的手机号与验证码。',
    showCancel: false,
    confirmText: '我知道了'
  })
}

function toHelp() {
  go(ROUTES.help)
}
</script>

<template>
  <HbPage title="绑定手机号" :back="true">
    <view class="hb-card hb-mt-3">
      <view class="bind-status">
        <view class="bind-status__icon">
          <uni-icons type="phone" size="22" color="#C84262" />
        </view>
        <view class="hb-flex-1">
          <text class="hb-card-title">{{ boundPhone ? '已绑定手机号' : '尚未绑定手机号' }}</text>
          <text class="hb-muted bind-status__sub">
            {{ boundPhone ? maskPhone(boundPhone) : isDemo ? '演示账号：演示手机号 138****8000（演示数据）' : '绑定后可接收报告与养护提醒' }}
          </text>
        </view>
      </view>
    </view>

    <view v-if="isDemo" class="hb-notice hb-mt-4">
      当前为演示模式：以下表单仅展示交互与校验，不会真实发送短信，也不会保存任何手机号。
    </view>

    <view class="hb-card hb-mt-4 bind-form">
      <view>
        <text class="hb-label">手机号</text>
        <input v-model="phone" class="hb-input" type="number" maxlength="11" placeholder="请输入 11 位手机号" />
      </view>
      <view>
        <text class="hb-label">短信验证码</text>
        <view class="bind-code">
          <input v-model="code" class="hb-input bind-code__input" type="number" maxlength="6" placeholder="6 位验证码" />
          <HbButton variant="soft" size="sm" :disabled="countdown > 0" :block="false" @click="sendCode">
            {{ countdown > 0 ? `${countdown}s 后重试` : '获取验证码' }}
          </HbButton>
        </view>
      </view>
      <HbButton size="lg" @click="submit">确认绑定</HbButton>
      <text class="hb-muted">短信服务需在服务端配置服务商参数后启用；小程序内也可使用微信手机号快速验证能力。</text>
    </view>

    <view class="bind-footer">
      <HbButton variant="ghost" size="md" @click="toHelp">查看帮助与客服</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.bind-status {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
}

.bind-status__icon {
  width: 46px;
  height: 46px;
  border-radius: 50%;
  background: rgba(239, 98, 125, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.bind-status__sub {
  display: block;
  margin-top: 3px;
}

.bind-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.bind-code {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
}

.bind-code__input {
  flex: 1;
}

.bind-footer {
  margin-top: 20px;
}
</style>
