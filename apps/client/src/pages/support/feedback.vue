<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import { go, ROUTES } from '@/router/navigation'

interface FeedbackDraft {
  type: string
  content: string
  contact: string
}

const types = ['功能建议', '体验问题', '内容纠错', '账号与数据', '其他']
const draftKey = 'hb_feedback_draft_v1'
const saved = getStorage<FeedbackDraft>(draftKey, { type: '功能建议', content: '', contact: '' })

const form = reactive<FeedbackDraft>({ ...saved })
const errorMsg = ref('')
const submittedTip = ref(false)

const count = computed(() => form.content.trim().length)
const canSubmit = computed(() => form.content.trim().length >= 5 && form.content.trim().length <= 500)

onShow(() => {
  const draft = getStorage<FeedbackDraft>(draftKey, { type: '功能建议', content: '', contact: '' })
  Object.assign(form, draft)
})

function saveDraft(showTip = true) {
  setStorage(draftKey, { ...form })
  if (showTip) uni.showToast({ title: '草稿已保存在本机', icon: 'none' })
}

function submit() {
  errorMsg.value = ''
  submittedTip.value = false
  if (!canSubmit.value) {
    errorMsg.value = '请填写 5 至 500 字的反馈内容'
    return
  }
  saveDraft(false)
  uni.showModal({
    title: '反馈提交接口尚未接入',
    content: '意见反馈的服务端提交与工单跟踪将在后续阶段接入，当前内容已作为草稿保存在本机，不会上传。你可以复制内容后通过其他渠道反馈。',
    confirmText: '复制反馈内容',
    cancelText: '留在本页',
    success: (res) => {
      if (res.confirm) copyContent()
    }
  })
  submittedTip.value = true
}

function copyContent() {
  const text = `【${form.type}】${form.content.trim()}${form.contact.trim() ? `（联系方式：${form.contact.trim()}）` : ''}`
  uni.setClipboardData({
    data: text,
    success: () => uni.showToast({ title: '反馈内容已复制', icon: 'none' })
  })
}

function clearForm() {
  form.type = '功能建议'
  form.content = ''
  form.contact = ''
  errorMsg.value = ''
  submittedTip.value = false
  setStorage(draftKey, { ...form })
}
</script>

<template>
  <HbPage title="意见反馈" :back="true">
    <view class="hb-notice">
      当前阶段意见反馈为本地草稿模式：内容仅保存在本机，不会上传服务器；服务端反馈接口将在后续阶段接入。
    </view>

    <HbCard class="hb-mt-4" padding="16px">
      <text class="hb-label">反馈类型</text>
      <view class="fb-types">
        <view v-for="t in types" :key="t" class="hb-chip" :class="{ 'hb-chip--active': form.type === t }" @click="form.type = t">{{ t }}</view>
      </view>

      <view class="fb-field">
        <view class="hb-between">
          <text class="hb-label">反馈内容</text>
          <text class="hb-muted">{{ count }} / 500</text>
        </view>
        <textarea
          v-model="form.content"
          class="hb-textarea"
          maxlength="500"
          placeholder="请描述你遇到的问题或建议（5-500 字），例如：在某个页面点击某按钮后出现的现象"
          @blur="saveDraft(false)"
        />
      </view>

      <view class="fb-field">
        <text class="hb-label">联系方式（选填）</text>
        <input v-model="form.contact" class="hb-input" maxlength="60" placeholder="手机号或邮箱，便于后续回复" @blur="saveDraft(false)" />
      </view>

      <text v-if="errorMsg" class="fb-error">{{ errorMsg }}</text>
      <text v-if="submittedTip" class="fb-tip">内容已保存在本机草稿，未上传服务器。</text>

      <view class="fb-actions">
        <HbButton size="lg" :disabled="!canSubmit" @click="submit">提交反馈</HbButton>
        <HbButton variant="ghost" size="md" @click="copyContent">复制反馈内容</HbButton>
        <HbButton variant="ghost" size="md" @click="clearForm">清空重填</HbButton>
      </view>
    </HbCard>

    <view class="fb-links">
      <text class="hb-link hb-press" @click="go(ROUTES.help)">查看常见问题</text>
      <text class="hb-link hb-press" @click="go(ROUTES.privacyAuth)">隐私与授权管理</text>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.fb-types {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
}

.fb-field {
  margin-top: 16px;
}

.fb-error {
  display: block;
  margin-top: 12px;
  font-size: 13px;
  color: var(--hb-danger);
}

.fb-tip {
  display: block;
  margin-top: 10px;
  font-size: 12px;
  color: var(--hb-success);
}

.fb-actions {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.fb-links {
  margin-top: 16px;
  display: flex;
  flex-direction: row;
  justify-content: space-around;
  padding: 8px 0;
}
</style>
