<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { clearAuth } from '../stores/auth'
import type { Overview } from '../types'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const overview = ref<Overview | null>(null)
const modalOpen = ref(false)
const deleting = ref(false)
const formError = ref('')
const deleteError = ref('')
const success = ref<{ message: string; request_id: string; deleted_counts: Record<string, number> } | null>(null)

const form = reactive({
  ack1: false,
  ack2: false,
  ack3: false,
  password: '',
  confirmation: '',
})

const stats = computed(() => overview.value?.stats)
const allAcked = computed(() => form.ack1 && form.ack2 && form.ack3)
const canSubmit = computed(() => allAcked.value && form.password.length > 0 && form.confirmation.trim() === '确认注销')

function validate(): string {
  if (!form.ack1 || !form.ack2 || !form.ack3) return '请逐项勾选确认，了解账号注销的后果'
  if (!form.password) return '请输入当前登录密码以验证身份'
  if (form.confirmation.trim() !== '确认注销') return '请输入「确认注销」四个字以确认操作'
  return ''
}

function openFinal() {
  formError.value = validate()
  if (formError.value) return
  deleteError.value = ''
  modalOpen.value = true
}

async function finalDelete() {
  if (deleting.value) return
  deleting.value = true
  deleteError.value = ''
  try {
    const res = await ucApi.deleteAccount(form.password, form.confirmation.trim())
    success.value = { message: res.message, request_id: res.request_id, deleted_counts: res.deleted_counts }
    modalOpen.value = false
    clearAuth()
  } catch (e) {
    deleteError.value = errorText(e)
  } finally {
    deleting.value = false
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    overview.value = await ucApi.overview()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="账号注销" subtitle="永久删除账号与全部个人数据" />

    <div class="body-pad">
      <!-- 注销成功结果页 -->
      <template v-if="success">
        <section class="success-card" data-testid="account-delete-success">
          <span class="success-icon"><AppIcon name="check" :size="30" :stroke="2.2" /></span>
          <h1 class="display-title">账号已注销</h1>
          <p>{{ success.message }}</p>
          <div class="success-meta">
            <div class="kv"><span class="k">请求编号</span><span class="v num" style="font-size: 11px">{{ success.request_id }}</span></div>
            <div class="kv"><span class="k">删除数据表记录</span><span class="v num">{{ Object.values(success.deleted_counts).reduce((a, b) => a + b, 0) }} 条</span></div>
            <div class="kv"><span class="k">当前登录状态</span><span class="v">已退出并失效</span></div>
          </div>
          <p class="small muted" style="margin-top: 12px; line-height: 1.7">
            你的账号资料、手机号、报告、收藏、打卡、计划、蜜豆、优惠券、会员、通知、反馈与邀请记录均已删除。邀请人名下关于你的记录已匿名化为「已注销用户」。
          </p>
          <button type="button" class="btn btn-dark btn-block btn-lg" style="margin-top: 16px" data-testid="account-delete-back-login" @click="router.replace('/login')">
            返回登录页
          </button>
        </section>
      </template>

      <template v-else>
        <ErrorBlock v-if="error" :message="error" @retry="load" />
        <LoadingBlock v-else-if="loading" :rows="3" />
        <template v-else-if="overview && stats">
          <section class="danger-hero">
            <div class="row-top">
              <span class="danger-icon"><AppIcon name="alert" :size="24" /></span>
              <div>
                <h1 class="display-title">注销后，一切都将清零</h1>
                <p>这不是退出登录。账号注销会永久删除你的账号及全部个人数据，操作立即生效且无法恢复。</p>
              </div>
            </div>
            <div class="danger-stats">
              <div><span class="num">{{ stats.reports }}</span><small>份报告</small></div>
              <div><span class="num">{{ stats.favorites }}</span><small>条收藏</small></div>
              <div><span class="num">{{ stats.checkin_days }}</span><small>天打卡</small></div>
              <div><span class="num">{{ stats.points_balance }}</span><small>蜜豆</small></div>
              <div><span class="num">{{ stats.coupons_usable }}</span><small>张可用券</small></div>
            </div>
          </section>

          <section class="card" style="margin-top: 14px">
            <h2 class="block-title">注销后将发生什么</h2>
            <ul class="consequence-list">
              <li>
                <span class="icon-tile coral"><AppIcon name="user" :size="18" /></span>
                <div><strong>账号与登录方式</strong><p>用户名、密码、手机号绑定全部删除，当前登录令牌立即失效，无法再登录或找回账号。</p></div>
              </li>
              <li>
                <span class="icon-tile"><AppIcon name="report" :size="18" /></span>
                <div><strong>全部业务数据</strong><p>{{ stats.reports }} 份发质报告、{{ stats.favorites }} 条收藏、{{ stats.checkin_days }} 天打卡与养护计划、通知、反馈和隐私授权记录全部删除。</p></div>
              </li>
              <li>
                <span class="icon-tile sage"><AppIcon name="coin" :size="18" /></span>
                <div><strong>资产与权益</strong><p>{{ stats.points_balance }} 蜜豆、{{ stats.coupons_usable }} 张可用优惠券、连续打卡奖励与会员权益全部作废，不会折算或退还。</p></div>
              </li>
              <li>
                <span class="icon-tile blue"><AppIcon name="gift" :size="18" /></span>
                <div><strong>邀请关系</strong><p>你邀请好友的记录将被删除；若你是被邀请人，邀请人名下关于你的记录会匿名显示为「已注销用户」。</p></div>
              </li>
            </ul>
          </section>

          <section class="card" style="margin-top: 14px">
            <h2 class="block-title">请逐项确认</h2>
            <div class="stack-sm">
              <label class="ack-row">
                <input v-model="form.ack1" type="checkbox" data-testid="delete-ack-1" />
                <span>我了解注销后无法再用该账号登录，也无法找回。</span>
              </label>
              <label class="ack-row">
                <input v-model="form.ack2" type="checkbox" data-testid="delete-ack-2" />
                <span>我了解账号下的全部个人数据将被永久删除，无法恢复。</span>
              </label>
              <label class="ack-row">
                <input v-model="form.ack3" type="checkbox" data-testid="delete-ack-3" />
                <span>我了解蜜豆、优惠券、打卡奖励与会员权益将一并作废。</span>
              </label>
            </div>

            <div class="divider" />

            <div class="stack">
              <div class="field">
                <label for="delete-password">当前登录密码</label>
                <input
                  id="delete-password"
                  v-model="form.password"
                  class="input"
                  type="password"
                  autocomplete="current-password"
                  placeholder="请输入密码以验证身份"
                  data-testid="delete-password"
                />
              </div>
              <div class="field">
                <label for="delete-confirm-input">输入「确认注销」以继续</label>
                <input
                  id="delete-confirm-input"
                  v-model="form.confirmation"
                  class="input"
                  placeholder="确认注销"
                  autocomplete="off"
                  data-testid="delete-confirm-input"
                />
              </div>
            </div>
            <p v-if="formError" class="form-error" role="alert" style="margin-top: 11px" data-testid="delete-form-error">{{ formError }}</p>
            <button
              type="button"
              class="btn btn-danger btn-lg btn-block"
              :class="{ 'is-ready': canSubmit }"
              style="margin-top: 14px"
              data-testid="delete-submit"
              @click="openFinal"
            >
              <AppIcon name="trash" :size="17" />永久注销我的账号
            </button>
            <p class="form-hint center" style="margin-top: 10px">如果只是想暂时离开，可以直接退出登录，数据会完整保留。</p>
          </section>
        </template>
      </template>
    </div>

    <AppModal v-model="modalOpen" title="最后一次确认" subtitle="点击确认后，账号与全部数据将立即永久删除">
      <div class="danger-hero" style="padding: 14px">
        <div class="row-top">
          <span class="danger-icon" style="width: 38px; height: 38px; border-radius: 13px"><AppIcon name="alert" :size="20" /></span>
          <div>
            <h3 style="font-size: 14px; font-weight: 700">此操作不可撤销</h3>
            <p style="margin-top: 3px">你将删除 {{ stats?.reports }} 份报告、{{ stats?.favorites }} 条收藏、{{ stats?.checkin_days }} 天打卡与全部账号数据。</p>
          </div>
        </div>
      </div>
      <p v-if="deleteError" class="form-error" role="alert" style="margin-top: 12px" data-testid="delete-error">{{ deleteError }}</p>
      <template #footer>
        <button type="button" class="btn btn-outline" :disabled="deleting" @click="modalOpen = false">再想想</button>
        <button type="button" class="btn btn-danger" :disabled="deleting" data-testid="delete-final-confirm" @click="finalDelete">
          {{ deleting ? '正在注销…' : '确认注销账号' }}
        </button>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.danger-hero {
  padding: 18px 16px 15px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 6%, rgba(226, 120, 95, 0.35), transparent 42%),
    linear-gradient(148deg, #3a211d, #5a2f27);
  color: #fff0e8;
  box-shadow: var(--shadow-md);
}

.danger-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  flex-shrink: 0;
  border-radius: 16px;
  background: rgba(255, 230, 218, 0.14);
  border: 1px solid rgba(255, 210, 194, 0.24);
  color: #ffd4c2;
}

.danger-hero h1 {
  font-size: 21px;
  font-weight: 700;
  line-height: 1.35;
}

.danger-hero p {
  margin-top: 6px;
  font-size: 12.5px;
  line-height: 1.7;
  color: rgba(255, 227, 213, 0.82);
}

.danger-stats {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 5px;
  margin-top: 15px;
  padding-top: 13px;
  border-top: 1px dashed rgba(255, 214, 197, 0.22);
}

.danger-stats > div {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
}

.danger-stats .num {
  font-size: 19px;
  font-weight: 700;
  color: #ffd7c3;
  line-height: 1.2;
}

.danger-stats small {
  font-size: 9.5px;
  color: rgba(255, 226, 212, 0.66);
}

.block-title {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 11px;
}

.consequence-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.consequence-list li {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.consequence-list strong {
  font-size: 13.5px;
}

.consequence-list p {
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.68;
  color: var(--ink-2);
}

.ack-row {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 11px;
  border-radius: 14px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ink-2);
}

.ack-row input {
  width: 16px;
  height: 16px;
  margin-top: 2px;
  flex-shrink: 0;
  accent-color: var(--danger);
}

.success-card {
  margin-top: 10px;
  padding: 26px 18px 22px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 4%, rgba(187, 219, 168, 0.34), transparent 42%),
    var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-md);
  text-align: center;
}

.success-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 66px;
  height: 66px;
  border-radius: 50%;
  background: linear-gradient(140deg, #a9c99e, #6f956b);
  color: #fff;
  box-shadow: 0 10px 22px rgba(92, 130, 90, 0.28);
  margin-bottom: 13px;
}

.success-card h1 {
  font-size: 24px;
  font-weight: 700;
}

.success-card > p {
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--ink-2);
}

.success-meta {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 16px;
  padding: 13px;
  border-radius: 16px;
  background: var(--surface-2);
  text-align: left;
}
</style>
