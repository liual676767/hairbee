<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { DataSummaryPayload } from '../types'

const loading = ref(true)
const error = ref('')
const data = ref<DataSummaryPayload | null>(null)
const selected = ref<string[]>([])
const confirmOpen = ref(false)
const deleting = ref(false)
const deleteError = ref('')
const result = ref<{ message: string; request_id: string; deleted_counts: Record<string, number> } | null>(null)

const scopeIcons: Record<string, string> = {
  reports: 'report',
  favorites: 'heart',
  checkins: 'check-circle',
  notifications: 'bell',
  feedback: 'message',
}
const countLabels: Record<string, string> = {
  reports: '份报告',
  favorites: '条收藏',
  checkins: '天打卡',
  notifications: '条通知',
  feedback: '条反馈',
  plans: '个计划',
}

const items = computed(() => data.value?.items || [])
const allSelected = computed(() => items.value.length > 0 && selected.value.length === items.value.length)
const selectedCount = computed(() => items.value.filter((item) => selected.value.includes(item.key)).reduce((sum, item) => sum + item.count, 0))
const selectedLabels = computed(() => items.value.filter((item) => selected.value.includes(item.key)).map((item) => item.label))

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.dataSummary()
    selected.value = selected.value.filter((key) => data.value?.items.some((item) => item.key === key))
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function toggle(key: string) {
  if (selected.value.includes(key)) selected.value = selected.value.filter((item) => item !== key)
  else selected.value = [...selected.value, key]
  result.value = null
}

function toggleAll() {
  if (allSelected.value) selected.value = []
  else selected.value = items.value.map((item) => item.key)
  result.value = null
}

function openConfirm() {
  if (!selected.value.length) return
  deleteError.value = ''
  confirmOpen.value = true
}

async function confirmDelete() {
  if (deleting.value || !selected.value.length) return
  deleting.value = true
  deleteError.value = ''
  try {
    const scopes = allSelected.value ? ['all'] : [...selected.value]
    const res = await ucApi.deleteData(scopes)
    result.value = { message: res.message, request_id: res.request_id, deleted_counts: res.deleted_counts }
    selected.value = []
    confirmOpen.value = false
    toast('所选数据已删除')
    await load()
  } catch (e) {
    deleteError.value = errorText(e)
  } finally {
    deleting.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="数据删除" subtitle="按类别立即删除你的个人数据，操作不可恢复" />

    <div class="body-pad">
      <LoadingBlock v-if="loading && !data" :rows="4" />
      <ErrorBlock v-else-if="error && !data" :message="error" @retry="load" />
      <template v-else-if="data">
        <section class="warning-card">
          <div class="row-top">
            <span class="icon-tile coral" style="background: #fbe6e1; color: #b34f42"><AppIcon name="alert" :size="20" /></span>
            <div>
              <h2>删除立即生效，且无法恢复</h2>
              <p>{{ data.note }}</p>
            </div>
          </div>
        </section>

        <section v-if="result" class="result-card" data-testid="data-delete-result">
          <div class="row-top">
            <span class="icon-tile sage"><AppIcon name="check-circle" :size="20" /></span>
            <div class="grow">
              <h3>{{ result.message }}</h3>
              <p class="small muted" style="margin-top: 3px">请求编号：{{ result.request_id }}</p>
              <div class="row wrap" style="gap: 6px; margin-top: 8px">
                <span v-for="(count, key) in result.deleted_counts" :key="key" class="tag tag-muted num">
                  {{ key }}: {{ count }}
                </span>
              </div>
            </div>
            <button type="button" class="btn btn-ghost btn-xs" @click="result = null">关闭</button>
          </div>
        </section>

        <section class="section">
          <div class="section-head">
            <h2>选择要删除的数据</h2>
            <button type="button" class="text-link" data-testid="scope-select-all" @click="toggleAll">
              {{ allSelected ? '取消全选' : '全选' }}
            </button>
          </div>
          <div class="stack-sm">
            <button
              v-for="item in data.items"
              :key="item.key"
              type="button"
              class="scope-card"
              :class="{ selected: selected.includes(item.key) }"
              role="checkbox"
              :aria-checked="selected.includes(item.key)"
              :data-testid="`scope-toggle-${item.key}`"
              @click="toggle(item.key)"
            >
              <span class="checkbox" :class="{ checked: selected.includes(item.key) }">
                <AppIcon v-if="selected.includes(item.key)" name="check" :size="14" :stroke="2.6" />
              </span>
              <span class="icon-tile" :class="selected.includes(item.key) ? '' : 'grey'"><AppIcon :name="scopeIcons[item.key] || 'trash'" :size="19" /></span>
              <span class="grow" style="text-align: left">
                <span class="row wrap" style="gap: 6px">
                  <strong style="font-size: 14px">{{ item.label }}</strong>
                  <span class="count-pill num" :data-testid="`scope-count-${item.key}`">{{ item.count }} {{ countLabels[item.key] || '条' }}</span>
                </span>
                <span class="small muted" style="display: block; margin-top: 3px; line-height: 1.6">{{ item.description }}</span>
              </span>
            </button>
          </div>
        </section>

        <section class="keep-card">
          <div class="row" style="gap: 8px; align-items: flex-start">
            <AppIcon name="shield" :size="17" style="margin-top: 2px; color: var(--sage)" />
            <div>
              <strong style="font-size: 13px">以下数据不在本页删除范围</strong>
              <p class="small muted" style="margin-top: 3px; line-height: 1.65">
                蜜豆积分与流水、已领取的连续打卡奖励、优惠券、会员权益与账号本身会被保留。如需彻底删除账号及全部数据，请前往「账号注销」。
              </p>
              <button type="button" class="text-link" style="margin-top: 5px" @click="$router.push('/account-delete')">前往账号注销 ›</button>
            </div>
          </div>
        </section>

        <div class="delete-bar">
          <div class="grow">
            <div class="small strong">已选择 {{ selected.length }} 类 · 共 {{ selectedCount }} 条</div>
            <div class="tiny muted">{{ selected.length ? selectedLabels.join('、') : '请选择至少一类数据' }}</div>
          </div>
          <button type="button" class="btn btn-danger" :disabled="!selected.length" data-testid="data-delete-submit" @click="openConfirm">
            <AppIcon name="trash" :size="16" />删除所选数据
          </button>
        </div>
      </template>
    </div>

    <AppModal v-model="confirmOpen" title="确认删除所选数据？" subtitle="删除后无法恢复，请再次确认">
      <div class="warning-card" style="padding: 13px">
        <div class="row-top">
          <span class="icon-tile coral" style="background: #fbe6e1; color: #b34f42"><AppIcon name="alert" :size="19" /></span>
          <div>
            <h3 style="font-size: 13.5px; font-weight: 700">即将永久删除</h3>
            <p class="small ink-2" style="margin-top: 4px; line-height: 1.65">{{ selectedLabels.join('、') }}，共 {{ selectedCount }} 条记录。</p>
            <p class="tiny muted" style="margin-top: 4px">删除后报告对比、发质趋势、打卡日历等相关内容会同步消失，且无法找回。</p>
          </div>
        </div>
      </div>
      <p v-if="deleteError" class="form-error" role="alert" style="margin-top: 10px">{{ deleteError }}</p>
      <template #footer>
        <button type="button" class="btn btn-outline" :disabled="deleting" @click="confirmOpen = false">取消</button>
        <button type="button" class="btn btn-danger" :disabled="deleting" data-testid="data-delete-confirm" @click="confirmDelete">
          {{ deleting ? '正在删除…' : '确认永久删除' }}
        </button>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.warning-card {
  padding: 14px;
  border-radius: 21px;
  background: #fdf3ef;
  border: 1px solid rgba(201, 105, 89, 0.24);
}

.warning-card h2 {
  font-size: 14.5px;
  font-weight: 700;
  color: #8f3f35;
}

.warning-card p {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.68;
  color: #8a5a52;
}

.result-card {
  margin-top: 14px;
  padding: 14px;
  border-radius: 21px;
  background: #edf5e9;
  border: 1px solid rgba(128, 167, 120, 0.3);
}

.result-card h3 {
  font-size: 14px;
  font-weight: 700;
  color: #3d6a48;
}

.scope-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 13px;
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.85);
  background: var(--surface);
  box-shadow: var(--shadow-sm);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.scope-card.selected {
  border-color: rgba(201, 122, 73, 0.55);
  background: #fffaf3;
  box-shadow: 0 0 0 1px rgba(201, 122, 73, 0.24), var(--shadow-sm);
}

.checkbox {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 21px;
  height: 21px;
  flex-shrink: 0;
  margin-top: 9px;
  border-radius: 7px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: #fff;
}

.checkbox.checked {
  border-color: transparent;
  background: linear-gradient(140deg, #dd9b38, #c17727);
}

.count-pill {
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-2);
}

.keep-card {
  margin-top: 14px;
  padding: 14px;
  border-radius: 20px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.delete-bar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 18px;
  padding: 12px 13px;
  border-radius: 19px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-md);
}
</style>
