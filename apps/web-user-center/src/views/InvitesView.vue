<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import UnconfiguredModal from '../components/UnconfiguredModal.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { InvitePayload } from '../types'
import { formatDateCN } from '../utils/format'

const loading = ref(true)
const error = ref('')
const data = ref<InvitePayload | null>(null)
const claiming = ref(false)
const rewardOpen = ref(false)
const copied = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.invites()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function copyText(text: string, label: string) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text)
    } else {
      const area = document.createElement('textarea')
      area.value = text
      area.style.position = 'fixed'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      document.execCommand('copy')
      document.body.removeChild(area)
    }
    copied.value = label
    toast(label === 'code' ? '邀请码已复制' : '邀请文案已复制')
  } catch {
    toast('复制失败，请手动长按选择邀请码复制', 'error')
  }
}

function copyCode() {
  if (data.value) copyText(data.value.invite_code, 'code')
}

function copyInviteText() {
  if (!data.value) return
  const link = `${window.location.origin}/login?invite=${data.value.invite_code}`
  const text = `我正在用发小蜜记录发质变化、坚持 21 天养护打卡。用我的邀请码 ${data.value.invite_code} 注册，一起养成护发好习惯：${link}`
  copyText(text, 'text')
}

async function claimReward() {
  if (claiming.value || !data.value) return
  claiming.value = true
  try {
    const res = await ucApi.claimInviteReward()
    toast(res.message)
    await load()
  } catch (e) {
    if ((e as { code?: string }).code === 'INVITE_REWARD_NOT_CONFIGURED') {
      rewardOpen.value = true
    } else {
      toast(errorText(e), 'error')
    }
  } finally {
    claiming.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="邀请记录" subtitle="邀请好友一起打卡，记录每一份真实邀请" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error || !data" :message="error || '加载失败'" @retry="load" />
      <template v-else>
        <section class="invite-hero">
          <div class="between" style="align-items: flex-start">
            <div>
              <div class="tiny" style="color: rgba(255, 236, 208, 0.68)">我的专属邀请码</div>
              <div class="code-text num" data-testid="invite-code">{{ data.invite_code }}</div>
            </div>
            <span class="gift-icon"><AppIcon name="gift" :size="26" /></span>
          </div>
          <div class="row" style="gap: 8px; margin-top: 14px">
            <button type="button" class="btn btn-white btn-sm grow" data-testid="invite-copy-btn" @click="copyCode">
              <AppIcon name="copy" :size="15" />{{ copied === 'code' ? '已复制邀请码' : '复制邀请码' }}
            </button>
            <button type="button" class="btn btn-sm grow ghost-btn" data-testid="invite-copy-text-btn" @click="copyInviteText">
              <AppIcon name="invite" :size="15" />复制邀请文案
            </button>
          </div>
          <div class="invite-stats">
            <div>
              <span class="num">{{ data.invite_count }}</span>
              <small>累计邀请</small>
            </div>
            <span class="v-line" />
            <div>
              <span class="num">{{ data.registered_count }}</span>
              <small>已注册好友</small>
            </div>
            <span class="v-line" />
            <div>
              <span class="num">0</span>
              <small>已发放奖励</small>
            </div>
          </div>
        </section>

        <section class="unconfigured-box" style="margin-top: 14px" data-testid="invite-reward-banner">
          <span class="icon-tile grey"><AppIcon name="wifi" :size="19" /></span>
          <div class="grow">
            <div class="row wrap" style="gap: 6px">
              <h4>邀请奖励服务未配置</h4>
              <span class="tag tag-unconfigured">未接入</span>
            </div>
            <p>{{ data.reward.message }}。邀请记录会真实保存，但不会产生或发放任何奖励蜜豆。</p>
            <div class="row wrap" style="gap: 6px; margin-top: 8px">
              <span class="tag tag-muted">configured: {{ data.reward.configured }}</span>
              <span class="tag tag-muted">status: {{ data.reward.status }}</span>
              <span class="tag tag-muted">{{ data.reward.code }}</span>
            </div>
            <button
              type="button"
              class="btn btn-outline btn-sm"
              style="margin-top: 11px"
              :disabled="claiming"
              data-testid="invite-claim-btn"
              @click="claimReward"
            >
              <AppIcon name="gift" :size="15" />{{ claiming ? '正在检查奖励状态…' : '尝试领取邀请奖励' }}
            </button>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>邀请记录</h2><span class="tiny muted">共 {{ data.invite_count }} 条</span></div>
          <div v-if="data.records.length === 0" class="card empty" data-testid="invite-empty">
            <span class="empty-icon"><AppIcon name="invite" :size="26" /></span>
            <h3>还没有邀请记录</h3>
            <p>复制上方邀请码或邀请文案分享给好友，好友注册时填写邀请码，记录会实时出现在这里。</p>
            <button type="button" class="btn btn-primary btn-sm" style="margin-top: 6px" @click="copyInviteText">复制邀请文案</button>
          </div>
          <div v-else class="list-card">
            <div v-for="record in data.records" :key="record.id" class="list-row" :data-testid="`invite-record-${record.id}`">
              <span class="icon-tile sage"><AppIcon name="user" :size="19" /></span>
              <span class="grow">
                <span class="row-title">{{ record.invitee_label }}</span>
                <span class="row-sub" style="display: block">{{ formatDateCN(record.created_at) }} 注册 · {{ record.status_label }}</span>
              </span>
              <span class="reward-col">
                <span class="tag tag-unconfigured">{{ record.reward_status_label }}</span>
                <span class="tiny muted">+{{ record.reward_points }} 蜜豆</span>
              </span>
            </div>
          </div>
        </section>

        <section class="how-card">
          <h4>邀请说明</h4>
          <ol>
            <li><b>1</b><span>复制邀请文案或邀请码，通过微信等渠道分享给好友。</span></li>
            <li><b>2</b><span>好友注册时填写你的邀请码，系统会真实记录邀请关系并通知你。</span></li>
            <li><b>3</b><span>邀请奖励服务尚未接入，当前不承诺任何奖励；接入后将在此展示奖励规则与发放结果。</span></li>
          </ol>
        </section>
      </template>
    </div>

    <UnconfiguredModal v-model="rewardOpen" :status="data?.reward || null" />
  </main>
</template>

<style scoped>
.invite-hero {
  padding: 18px 16px 15px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 6%, rgba(245, 190, 100, 0.46), transparent 42%),
    linear-gradient(148deg, #3b2920, #5b3a27);
  color: #fff4e3;
  box-shadow: var(--shadow-md);
}

.code-text {
  margin-top: 4px;
  font-size: 34px;
  font-weight: 700;
  letter-spacing: 0.12em;
  line-height: 1.2;
  color: #ffe1a6;
}

.gift-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 50px;
  height: 50px;
  border-radius: 17px;
  background: rgba(255, 241, 219, 0.13);
  border: 1px solid rgba(255, 229, 188, 0.22);
  color: #ffe1a6;
}

.ghost-btn {
  background: rgba(255, 244, 228, 0.12);
  color: #fff0d9;
  border: 1px solid rgba(255, 229, 188, 0.25);
}

.invite-stats {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 15px;
  padding-top: 13px;
  border-top: 1px dashed rgba(255, 231, 195, 0.22);
}

.invite-stats > div {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
}

.invite-stats .num {
  font-size: 21px;
  font-weight: 700;
  color: #ffe5bb;
  line-height: 1.2;
}

.invite-stats small {
  font-size: 10.5px;
  color: rgba(255, 236, 209, 0.64);
}

.reward-col {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  flex-shrink: 0;
}

.how-card {
  margin-top: 16px;
  padding: 15px;
  border-radius: 20px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.how-card h4 {
  font-size: 13.5px;
  font-weight: 700;
  margin-bottom: 9px;
}

.how-card ol {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.how-card li {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--ink-2);
}

.how-card b {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 19px;
  height: 19px;
  flex-shrink: 0;
  margin-top: 1px;
  border-radius: 50%;
  background: var(--primary-soft);
  color: var(--primary-deep);
  font-size: 10.5px;
}
</style>
