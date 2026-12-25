<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import { useUserStore } from '@/stores/user'
import { getConsentsApi, postConsentApi } from '@/api/user'
import { go, ROUTES } from '@/router/navigation'
import { describeError, showError } from '@/utils/errors'
import { formatDateTime } from '@/utils/format'
import type { UserConsent } from '@/types'

const userStore = useUserStore()
const consents = ref<UserConsent[]>([])
const loading = ref(false)
const errorMsg = ref('')
const changing = ref('')

const labels: Record<string, { title: string; desc: string; optional: boolean }> = {
  privacy_policy: { title: '隐私政策', desc: '收集与使用个人数据的基础授权，撤回需注销账号', optional: false },
  terms_of_service: { title: '用户协议', desc: '使用发小蜜服务的基础协议，撤回需注销账号', optional: false },
  photo_processing: { title: '照片分析处理授权', desc: '允许上传头发照片用于本次发质分析', optional: true },
  photo_retention: { title: '照片保存授权', desc: '允许在分析结束后保留原始照片（默认不保存）', optional: true },
  personalized_recommendation: { title: '个性化推荐授权', desc: '允许基于发质档案与偏好生成个性化商品推荐', optional: true },
  data_sharing: { title: '第三方数据共享授权', desc: '允许向合作方提供去标识化数据（默认关闭）', optional: true },
  marketing: { title: '营销信息授权', desc: '允许发送活动与优惠信息（默认关闭）', optional: true }
}

const rows = computed(() =>
  Object.keys(labels).map((type) => {
    const record = consents.value.find((c) => c.consent_type === type)
    return {
      type,
      ...labels[type],
      record,
      granted: Boolean(record?.granted && !record?.revoked_at)
    }
  })
)

async function loadConsents() {
  if (!userStore.isLoggedIn) return
  loading.value = true
  errorMsg.value = ''
  try {
    consents.value = await getConsentsApi()
  } catch (e) {
    errorMsg.value = describeError(e)
  } finally {
    loading.value = false
  }
}

onShow(() => {
  loadConsents()
})

function toggle(item: { type: string; title: string; granted: boolean; optional: boolean }) {
  if (!item.optional) {
    uni.showModal({
      title: item.title,
      content: '该授权是使用服务的基础授权，暂不支持单独撤回。如需撤回全部授权，可前往账号注销页面申请注销账号。',
      confirmText: '了解注销',
      cancelText: '取消',
      success: (res) => {
        if (res.confirm) go(ROUTES.deleteAccount)
      }
    })
    return
  }
  const next = !item.granted
  uni.showModal({
    title: next ? `开启「${item.title}」` : `撤回「${item.title}」`,
    content: next ? '开启后将记录授权时间，仅用于对应场景。' : '撤回后，对应能力将停止使用你的相关数据。',
    confirmText: next ? '确认开启' : '确认撤回',
    cancelText: '取消',
    success: async (res) => {
      if (!res.confirm) return
      changing.value = item.type
      try {
        await postConsentApi({ consent_type: item.type, version: '1.0', granted: next, source: 'privacy_page' })
        await loadConsents()
        uni.showToast({ title: next ? '授权已开启' : '授权已撤回', icon: 'none' })
      } catch (e) {
        showError(e)
      } finally {
        changing.value = ''
      }
    }
  })
}
</script>

<template>
  <HbPage title="隐私与授权管理" :back="true">
    <HbCard variant="warm" padding="16px">
      <text class="hb-card-title">你的数据，你来决定</text>
      <text class="hb-body privacy-desc">你可以随时查看、开启或撤回可选授权。所有授权变更都会记录授权版本、时间与来源，并写入审计日志。</text>
    </HbCard>

    <template v-if="userStore.isLoggedIn">
      <view v-if="errorMsg" class="hb-notice hb-notice--info hb-mt-4">
        {{ errorMsg }}
        <text class="hb-link hb-press" @click="loadConsents"> 重新加载</text>
      </view>

      <view class="hb-between hb-mt-5">
        <text class="hb-card-title">授权列表</text>
        <text class="hb-muted">{{ loading ? '加载中…' : `共 ${consents.length} 条记录` }}</text>
      </view>

      <view class="consent-list">
        <view v-for="item in rows" :key="item.type" class="consent-row">
          <view class="consent-row__main">
            <view class="consent-row__head">
              <text class="consent-title">{{ item.title }}</text>
              <HbChip :label="item.granted ? '已授权' : '未授权'" size="sm" :active="item.granted" />
              <HbChip v-if="!item.optional" label="基础" size="sm" />
            </view>
            <text class="consent-desc">{{ item.desc }}</text>
            <text v-if="item.record" class="consent-time">
              版本 {{ item.record.version }} · 更新于 {{ formatDateTime(item.record.revoked_at || item.record.granted_at) }}
            </text>
          </view>
          <HbButton
            :variant="item.granted && item.optional ? 'ghost' : 'soft'"
            size="sm"
            :block="false"
            :loading="changing === item.type"
            @click="toggle(item)"
          >
            {{ !item.optional ? '查看' : item.granted ? '撤回' : '开启' }}
          </HbButton>
        </view>
      </view>

      <view class="hb-notice hb-notice--muted hb-mt-4">
        照片与聊天记录管理、数据导出与删除能力将在对应业务模块上线后接入。账号注销入口已开放，可在“我的 → 账号注销”提交。
      </view>

      <view class="privacy-links">
        <HbButton variant="ghost" size="md" @click="go(ROUTES.deleteAccount)">账号注销</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.profile)">返回个人资料</HbButton>
      </view>
    </template>

    <HbCard v-else class="hb-mt-4">
      <HbEmpty title="登录后查看授权记录" desc="授权记录与账号绑定保存，登录后可查看并撤回可选授权。" action-text="去登录" @action="go(ROUTES.login)" />
    </HbCard>
  </HbPage>
</template>

<style lang="scss" scoped>
.privacy-desc {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.consent-list {
  margin-top: 10px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 2px 14px;
}

.consent-row {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 10px;
  padding: 13px 0;
  border-bottom: 1px solid var(--hb-line);
}

.consent-row:last-child {
  border-bottom: none;
}

.consent-row__main {
  flex: 1;
  min-width: 0;
}

.consent-row__head {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.consent-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.consent-desc {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.consent-time {
  display: block;
  margin-top: 5px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.privacy-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
