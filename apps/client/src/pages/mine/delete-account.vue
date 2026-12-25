<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { deleteAccountApi } from '@/api/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { describeError } from '@/utils/errors'

const appStore = useAppStore()
const userStore = useUserStore()
const submitting = ref(false)
const errorMsg = ref('')

const form = reactive({
  confirmText: '',
  password: '',
  reason: ''
})

const isDemoAccount = computed(() => userStore.isDemoAccount && appStore.isDemoMode)
const hasPassword = Boolean(userStore.user?.email)

const confirmReady = computed(() => form.confirmText.trim() === '确认注销')

async function submit() {
  if (submitting.value) return
  errorMsg.value = ''
  if (!confirmReady.value) {
    errorMsg.value = '请在输入框中准确输入「确认注销」'
    return
  }
  if (hasPassword && !form.password) {
    errorMsg.value = '请输入当前登录密码以验证身份'
    return
  }
  uni.showModal({
    title: '再次确认注销账号',
    content: '注销后账号将无法登录，登录凭证立即失效，手机号与邮箱将被清除。该操作不可恢复。',
    confirmText: '确认注销',
    confirmColor: '#C93D4F',
    cancelText: '取消',
    success: async (res) => {
      if (!res.confirm) return
      submitting.value = true
      try {
        await deleteAccountApi({
          confirm_text: form.confirmText.trim(),
          password: form.password || undefined,
          reason: form.reason.trim() || undefined
        })
        userStore.resetAuth()
        uni.showModal({
          title: '账号已注销',
          content: '你的账号已注销，登录凭证已全部失效。感谢你曾经使用发小蜜。',
          showCancel: false,
          confirmText: '返回登录页',
          success: () => uni.reLaunch({ url: ROUTES.login })
        })
      } catch (e) {
        errorMsg.value = describeError(e)
      } finally {
        submitting.value = false
      }
    }
  })
}
</script>

<template>
  <HbPage title="账号注销" :back="true">
    <template v-if="!userStore.isLoggedIn">
      <HbCard class="hb-mt-3">
        <HbEmpty title="当前未登录" desc="登录后可在此提交账号注销申请。" action-text="去登录" @action="go(ROUTES.login)" />
      </HbCard>
    </template>

    <template v-else-if="isDemoAccount">
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="演示账号不支持注销"
          desc="演示账号用于展示产品流程，与正式用户数据完全隔离。切换到正式模式后登录正式账号才能注销。"
          action-text="前往设置切换模式"
          @action="go(ROUTES.settings)"
        />
      </HbCard>
    </template>

    <template v-else>
      <!-- 说明区（普通信息） -->
      <view class="del-info">
        <view class="del-info__head">
          <text class="del-info__title">注销前请了解</text>
          <HbTag variant="gray">不可恢复</HbTag>
        </view>
        <view class="del-info__item">
          <text class="del-info__num">01</text>
          <text class="del-info__text">注销后账号状态将变为已注销，无法再次登录，所有登录凭证立即失效。</text>
        </view>
        <view class="del-info__item">
          <text class="del-info__num">02</text>
          <text class="del-info__text">手机号、邮箱、密码等登录信息会被立即清除，昵称将匿名化处理。</text>
        </view>
        <view class="del-info__item">
          <text class="del-info__num">03</text>
          <text class="del-info__text">账号注销不可恢复；后续若需使用服务需重新注册。</text>
        </view>
        <view class="del-info__item">
          <text class="del-info__num">04</text>
          <text class="del-info__text">报告、照片、聊天记录等业务数据清理将在对应模块上线后按数据留存规则执行。</text>
        </view>
      </view>

      <!-- 危险操作区：与上方普通说明有明显视觉区分（danger 边框 + 浅底 + 标题色） -->
      <view class="del-danger">
        <view class="del-danger__head">
          <uni-icons type="info-filled" size="16" color="#C93D4F" />
          <text class="del-danger__title">危险操作区</text>
        </view>
        <text class="del-danger__desc">以下提交会立即注销账号并清除登录信息，且无法撤销。请确认你已备份需要保留的资料。</text>

        <view class="del-field">
          <text class="del-field__label">输入「确认注销」以继续</text>
          <input v-model="form.confirmText" class="del-field__input" maxlength="10" placeholder="确认注销" />
        </view>
        <view v-if="hasPassword" class="del-field">
          <text class="del-field__label">当前登录密码</text>
          <input v-model="form.password" class="del-field__input" password maxlength="64" placeholder="用于验证身份" />
        </view>
        <view class="del-field">
          <text class="del-field__label">注销原因（选填）</text>
          <textarea v-model="form.reason" class="del-field__textarea" maxlength="200" placeholder="你的反馈会帮助我们改进服务" />
        </view>

        <text v-if="errorMsg" class="del-error">{{ errorMsg }}</text>

        <view class="del-confirm-note" :class="{ 'del-confirm-note--ready': confirmReady }">
          <uni-icons :type="confirmReady ? 'checkmarkempty' : 'info'" size="13" :color="confirmReady ? '#C93D4F' : '#8D837C'" />
          <text class="del-confirm-note__text">
            {{ confirmReady ? '已输入确认文字，点击下方按钮后还会再弹一次确认框。' : '需要手动输入确认文字，并再确认一次才会提交。' }}
          </text>
        </view>

        <HbButton variant="danger" size="lg" class="hb-mt-3" :loading="submitting" :disabled="!confirmReady" @click="submit">
          提交账号注销
        </HbButton>
        <HbButton variant="ghost" size="md" class="hb-mt-3" @click="goTab('mine')">暂不注销，返回我的</HbButton>
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.del-info {
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 16px;
}

.del-info__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.del-info__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.del-info__item {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  margin-top: 10px;
}

.del-info__num {
  font-size: var(--hb-font-xs);
  font-weight: 700;
  color: var(--hb-text-3);
  line-height: 19px;
  flex-shrink: 0;
}

.del-info__text {
  flex: 1;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.del-danger {
  margin-top: 16px;
  padding: 16px;
  border-radius: var(--hb-radius-card);
  border: 1px solid var(--hb-danger);
  background: rgba(201, 61, 79, 0.04);
}

.del-danger__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.del-danger__title {
  font-size: var(--hb-font-lg);
  font-weight: 700;
  color: var(--hb-danger);
}

.del-danger__desc {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.del-field {
  margin-top: 14px;
}

.del-field__label {
  display: block;
  margin-bottom: 6px;
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-text-2);
}

.del-field__input {
  height: 46px;
  padding: 0 14px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
  font-size: var(--hb-font-base);
  color: var(--hb-text);
}

.del-field__textarea {
  width: 100%;
  min-height: 88px;
  padding: 12px 14px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
  font-size: var(--hb-font-base);
  line-height: 1.6;
  color: var(--hb-text);
}

.del-error {
  display: block;
  margin-top: 12px;
  font-size: var(--hb-font-sm);
  line-height: 1.5;
  color: var(--hb-danger);
}

.del-confirm-note {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 5px;
  margin-top: 12px;
  padding: 8px 10px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-surface);
  border: 1px dashed var(--hb-line);
}

.del-confirm-note--ready {
  border-color: rgba(201, 61, 79, 0.4);
  background: rgba(201, 61, 79, 0.06);
}

.del-confirm-note__text {
  flex: 1;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-2);
}
</style>
