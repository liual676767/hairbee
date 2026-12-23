<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { ConsentItem, ConsentsPayload } from '../types'
import { formatDateCN, formatDateTime } from '../utils/format'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref<ConsentsPayload | null>(null)
const updating = ref('')

const consentIcons: Record<string, string> = {
  privacy_policy: 'shield',
  terms_of_service: 'report',
  sensitive_personal_info: 'lock',
  marketing_messages: 'message',
  analytics_cookies: 'trend',
}

const total = computed(() => data.value?.items.length || 0)
const granted = computed(() => data.value?.granted_count || 0)

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.consents()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function toggle(item: ConsentItem) {
  if (updating.value) return
  updating.value = item.type
  const next = !item.granted
  try {
    const res = await ucApi.updateConsent(item.type, next)
    data.value = res.summary
    toast(next ? `已开启「${item.title}」授权` : `已关闭「${item.title}」授权`)
  } catch (e) {
    toast(errorText(e), 'error')
  } finally {
    updating.value = ''
  }
}

function timeNote(item: ConsentItem): string {
  if (item.granted && item.granted_at) return `${formatDateCN(item.granted_at)} 开启 · 版本 ${item.version}`
  if (!item.granted && item.revoked_at) return `${formatDateTime(item.revoked_at)} 关闭`
  return `尚未授权 · 当前版本 ${item.current_version}`
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="隐私授权管理" subtitle="你可以随时开启或关闭可选授权，必需协议不可撤回" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="4" />
      <ErrorBlock v-else-if="error || !data" :message="error || '加载失败'" @retry="load" />
      <template v-else>
        <section class="privacy-summary">
          <div class="between" style="align-items: flex-start">
            <div>
              <div class="tiny" style="color: rgba(255, 236, 208, 0.68)">已开启授权</div>
              <div class="granted-line">
                <span class="num" data-testid="privacy-granted-count">{{ granted }}</span>
                <span class="granted-total">/ {{ total }} 项</span>
              </div>
              <div class="tiny" style="color: rgba(255, 236, 208, 0.68)">
                必需协议：{{ data.required_granted ? '均已同意' : '有待确认项' }}
              </div>
            </div>
            <span class="shield-badge"><AppIcon name="shield" :size="27" /></span>
          </div>
          <div class="summary-note">
            <AppIcon name="info" :size="15" />
            <span>敏感个人信息、营销消息与匿名统计为可选授权，关闭后不影响基础打卡、积分与报告查看。</span>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>授权项</h2><span class="tiny muted">共 {{ total }} 项</span></div>
          <div class="stack-sm">
            <article v-for="item in data.items" :key="item.type" class="consent-card" :class="{ on: item.granted }" :data-testid="`consent-card-${item.type}`">
              <div class="row-top">
                <span class="icon-tile" :class="item.granted ? '' : 'grey'">
                  <AppIcon :name="consentIcons[item.type] || 'shield'" :size="19" />
                </span>
                <div class="grow">
                  <div class="row wrap" style="gap: 6px">
                    <h3>{{ item.title }}</h3>
                    <span class="tag" :class="item.required ? 'tag-primary' : 'tag-muted'">{{ item.required ? '必需' : '可选' }}</span>
                    <span class="tag" :class="item.granted ? 'tag-success' : 'tag-warn'" :data-testid="`consent-status-${item.type}`">
                      {{ item.granted ? '已开启' : '未开启' }}
                    </span>
                  </div>
                  <p class="consent-desc">{{ item.description }}</p>
                  <div class="consent-time">{{ timeNote(item) }}</div>
                </div>
                <button
                  type="button"
                  class="switch"
                  :class="{ on: item.granted }"
                  role="switch"
                  :aria-checked="item.granted"
                  :aria-label="`${item.granted ? '关闭' : '开启'}${item.title}`"
                  :disabled="updating === item.type"
                  :data-testid="`consent-toggle-${item.type}`"
                  @click="toggle(item)"
                />
              </div>
              <div v-if="item.required" class="required-note">
                <AppIcon name="lock" :size="13" />使用发小蜜所必需，点击关闭会被服务端拒绝
              </div>
            </article>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>数据与账号</h2></div>
          <div class="list-card">
            <button type="button" class="list-row" data-testid="privacy-data-deletion-link" @click="router.push('/data-deletion')">
              <span class="icon-tile grey"><AppIcon name="trash" :size="19" /></span>
              <span class="grow">
                <span class="row-title">数据删除</span>
                <span class="row-sub" style="display: block">按类别立即删除报告、收藏、打卡、通知或反馈</span>
              </span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="privacy-account-delete-link" @click="router.push('/account-delete')">
              <span class="icon-tile coral"><AppIcon name="alert" :size="19" /></span>
              <span class="grow">
                <span class="row-title" style="color: var(--danger)">账号注销</span>
                <span class="row-sub" style="display: block">永久删除账号及全部个人数据，不可恢复</span>
              </span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
          </div>
        </section>

        <p class="form-hint" style="margin-top: 14px; padding: 0 4px">
          授权状态会实时保存到数据库。当前隐私政策与用户协议版本为 2026-12-01；版本更新后，旧版本授权将需要重新确认。
        </p>
      </template>
    </div>
  </main>
</template>

<style scoped>
.privacy-summary {
  padding: 17px 16px 15px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 6%, rgba(190, 224, 171, 0.34), transparent 42%),
    linear-gradient(148deg, #2f3528, #4c5a3e);
  color: #f8f6e8;
  box-shadow: var(--shadow-md);
}

.granted-line {
  display: flex;
  align-items: baseline;
  gap: 5px;
  margin: 2px 0 3px;
}

.granted-line .num {
  font-size: 42px;
  font-weight: 700;
  line-height: 1.1;
  color: #e6f5d5;
}

.granted-total {
  font-size: 13px;
  color: rgba(244, 246, 232, 0.7);
}

.shield-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  border-radius: 17px;
  background: rgba(234, 246, 222, 0.14);
  border: 1px solid rgba(228, 242, 212, 0.22);
  color: #e6f5d5;
}

.summary-note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 13px;
  padding: 9px 10px;
  border-radius: 13px;
  background: rgba(244, 248, 232, 0.1);
  font-size: 11.5px;
  line-height: 1.6;
  color: rgba(244, 246, 232, 0.86);
}

.consent-card {
  padding: 14px;
  border-radius: 21px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.consent-card.on {
  border-color: rgba(128, 167, 120, 0.28);
}

.consent-card h3 {
  font-size: 14px;
  font-weight: 700;
  line-height: 1.45;
}

.consent-desc {
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.68;
  color: var(--ink-2);
}

.consent-time {
  margin-top: 5px;
  font-size: 10.5px;
  color: var(--muted);
}

.required-note {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 10px;
  padding-top: 9px;
  border-top: 1px dashed var(--line);
  font-size: 10.5px;
  color: var(--muted);
}
</style>
