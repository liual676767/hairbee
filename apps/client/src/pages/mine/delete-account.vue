<script setup lang="ts">
import { reactive, ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import { useUserStore } from '@/stores/user'
import { deleteAccountApi } from '@/api/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { describeError } from '@/utils/errors'

const userStore = useUserStore()
const submitting = ref(false)
const errorMsg = ref('')

const form = reactive({
  confirmText: '',
  password: '',
  reason: ''
})

const isDemoAccount = userStore.isDemoAccount
const hasPassword = Boolean(userStore.user?.email)

async function submit() {
  if (submitting.value) return
  errorMsg.value = ''
  if (form.confirmText.trim() !== '确认注销') {
    errorMsg.value = '请在输入框中准确输入“确认注销”'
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
          confirmText: '返回首页',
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
          desc="演示账号用于展示产品流程，与正式用户数据完全隔离。你可以切换到正式模式后登录正式账号进行注销。"
          action-text="前往设置切换模式"
          @action="go(ROUTES.settings)"
        />
      </HbCard>
    </template>

    <template v-else>
      <HbCard variant="warm" padding="16px">
        <text class="hb-card-title">注销前请了解</text>
        <view class="warn-item">1. 注销后账号状态将变为已注销，无法再次登录，所有登录凭证立即失效。</view>
        <view class="warn-item">2. 手机号、邮箱、密码等登录信息会被立即清除，昵称将匿名化处理。</view>
        <view class="warn-item">3. 账号注销不可恢复；后续若需使用服务需重新注册。</view>
        <view class="warn-item">4. 报告、照片、聊天记录等业务数据清理将在对应模块上线后按数据留存规则执行。</view>
      </HbCard>

      <HbCard class="hb-mt-4" padding="16px">
        <view class="form-item">
          <text class="hb-label">请输入“确认注销”以继续</text>
          <input v-model="form.confirmText" class="hb-input" maxlength="10" placeholder="确认注销" />
        </view>
        <view v-if="hasPassword" class="form-item">
          <text class="hb-label">当前登录密码</text>
          <input v-model="form.password" class="hb-input" password maxlength="64" placeholder="请输入当前密码验证身份" />
        </view>
        <view class="form-item">
          <text class="hb-label">注销原因（选填）</text>
          <textarea v-model="form.reason" class="hb-textarea" maxlength="200" placeholder="你的反馈会帮助我们改进服务" />
        </view>
        <text v-if="errorMsg" class="delete-error">{{ errorMsg }}</text>
        <HbButton variant="danger" size="lg" :loading="submitting" @click="submit">提交账号注销</HbButton>
        <HbButton variant="ghost" size="md" class="hb-mt-3" @click="goTab('mine')">暂不注销，返回我的</HbButton>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.warn-item {
  margin-top: 7px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.form-item {
  margin-top: 14px;
}

.form-item:first-child {
  margin-top: 0;
}

.delete-error {
  display: block;
  margin: 12px 0;
  font-size: 13px;
  color: var(--hb-danger);
  line-height: 1.5;
}
</style>
