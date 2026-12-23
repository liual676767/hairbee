<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { NotificationItem, NotificationsPayload } from '../types'
import { formatDateTime, relativeTime } from '../utils/format'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const filter = ref<'all' | 'unread'>('all')
const data = ref<NotificationsPayload | null>(null)
const filterCounts = ref({ all: 0, unread: 0 })
const markingAll = ref(false)
const selected = ref<NotificationItem | null>(null)
const modalOpen = ref(false)
const modalRead = ref(false)

const unreadCount = computed(() => data.value?.unread_count ?? 0)

const categoryMeta: Record<string, { icon: string; tone: string; label: string }> = {
  system: { icon: 'bell', tone: '', label: '系统消息' },
  report: { icon: 'report', tone: 'sage', label: '发质报告' },
  plan: { icon: 'target', tone: '', label: '养护计划' },
  reward: { icon: 'medal', tone: 'coral', label: '积分奖励' },
  coupon: { icon: 'ticket', tone: 'plum', label: '优惠券' },
  invite: { icon: 'gift', tone: 'coral', label: '邀请好友' },
  membership: { icon: 'crown', tone: '', label: '会员权益' },
  account: { icon: 'user', tone: 'blue', label: '账号安全' },
  checkin: { icon: 'check-circle', tone: 'sage', label: '每日打卡' },
}

function meta(category: string) {
  return categoryMeta[category] || categoryMeta.system
}

async function load(showLoading = true) {
  if (showLoading) loading.value = true
  error.value = ''
  try {
    const res = await ucApi.notifications(filter.value)
    data.value = res
    filterCounts.value.unread = res.unread_count
    if (filter.value === 'all') filterCounts.value.all = res.total
    else {
      // 未读筛选列表长度 + 已读数量未知时，仅更新 unread；总数在切回全部时刷新
      filterCounts.value.all = Math.max(filterCounts.value.all, res.total)
    }
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function switchFilter(next: 'all' | 'unread') {
  if (filter.value === next) return
  filter.value = next
  load()
}

async function markAllRead() {
  if (markingAll.value || unreadCount.value === 0) return
  markingAll.value = true
  try {
    const res = await ucApi.readAllNotifications()
    toast(res.updated > 0 ? `已将 ${res.updated} 条通知标为已读` : '没有未读通知')
    await load(false)
    if (filter.value === 'all' && data.value) filterCounts.value.all = data.value.total
  } catch (e) {
    toast(errorText(e), 'error')
  } finally {
    markingAll.value = false
  }
}

async function openItem(item: NotificationItem) {
  selected.value = item
  modalOpen.value = true
  modalRead.value = false
  if (!item.is_read) {
    try {
      const res = await ucApi.readNotification(item.id)
      item.is_read = true
      item.read_at = res.notification?.read_at || new Date().toISOString()
      modalRead.value = true
      if (data.value) data.value.unread_count = res.unread_count
      filterCounts.value.unread = res.unread_count
    } catch (e) {
      toast(errorText(e), 'error')
    }
  }
}

function closeModal() {
  modalOpen.value = false
  if (filter.value === 'unread') load(false)
}

function goLink() {
  const link = selected.value?.link
  modalOpen.value = false
  if (link && link.startsWith('/') && !link.startsWith('//')) {
    router.push(link)
  } else if (filter.value === 'unread') {
    load(false)
  }
}

watch(modalOpen, (value) => {
  if (!value) closeModal()
})

onMounted(() => load())
</script>

<template>
  <main class="page">
    <PageHeader title="通知提醒" :subtitle="unreadCount ? `有 ${unreadCount} 条未读通知` : '所有通知均已阅读'">
      <template #right>
        <button
          type="button"
          class="btn btn-soft btn-sm"
          :disabled="unreadCount === 0 || markingAll"
          data-testid="notif-read-all"
          @click="markAllRead"
        >
          <AppIcon name="check" :size="14" />{{ markingAll ? '处理中…' : '全部已读' }}
        </button>
      </template>
    </PageHeader>

    <div class="body-pad">
      <div class="between" style="margin-bottom: 12px">
        <div class="pill-tabs">
          <button type="button" :class="{ active: filter === 'all' }" data-testid="notif-filter-all" @click="switchFilter('all')">
            全部
          </button>
          <button type="button" :class="{ active: filter === 'unread' }" data-testid="notif-filter-unread" @click="switchFilter('unread')">
            未读{{ unreadCount ? `（${unreadCount}）` : '' }}
          </button>
        </div>
        <span class="tiny muted">{{ loading ? '加载中…' : `共 ${data?.items.length || 0} 条` }}</span>
      </div>

      <LoadingBlock v-if="loading" variant="list" :rows="4" />
      <ErrorBlock v-else-if="error" :message="error" @retry="load()" />
      <div v-else-if="!data || data.items.length === 0" class="card empty" data-testid="notifications-empty">
        <span class="empty-icon"><AppIcon :name="filter === 'unread' ? 'check-circle' : 'bell'" :size="26" /></span>
        <h3>{{ filter === 'unread' ? '没有未读通知' : '暂时没有通知' }}</h3>
        <p>{{ filter === 'unread' ? '所有消息都已阅读，新的打卡奖励、报告与活动提醒会出现在这里。' : '打卡、领取奖励、收到报告或邀请好友注册时，会在这里收到提醒。' }}</p>
      </div>
      <div v-else class="stack-sm">
        <article
          v-for="item in data.items"
          :key="item.id"
          class="notif-card"
          :class="{ unread: !item.is_read }"
          :data-testid="`notif-item-${item.id}`"
        >
          <button type="button" class="notif-body" @click="openItem(item)">
            <span class="icon-tile" :class="meta(item.category).tone" style="width: 40px; height: 40px; border-radius: 14px">
              <AppIcon :name="meta(item.category).icon" :size="19" />
            </span>
            <span class="grow" style="text-align: left">
              <span class="row" style="gap: 6px; align-items: flex-start">
                <span class="notif-title grow">{{ item.title }}</span>
                <span v-if="!item.is_read" class="unread-dot" aria-label="未读" />
              </span>
              <span class="notif-body-text">{{ item.body }}</span>
              <span class="row" style="gap: 6px; margin-top: 5px">
                <span class="tag tag-muted">{{ meta(item.category).label }}</span>
                <span class="tiny muted">{{ relativeTime(item.created_at) }}</span>
                <span v-if="item.link" class="tiny" style="color: var(--primary-deep); margin-left: auto">查看详情 ›</span>
              </span>
            </span>
          </button>
        </article>
      </div>
      <p class="form-hint center" style="margin-top: 14px">通知数据与未读数实时读取自数据库，点击任意一条会标记已读并展示完整内容。</p>
    </div>

    <AppModal
      :model-value="modalOpen"
      :title="selected?.title || '通知详情'"
      :subtitle="selected ? `${meta(selected.category).label} · ${formatDateTime(selected.created_at)}` : ''"
      @update:model-value="modalOpen = $event"
    >
      <template v-if="selected">
        <div class="row" style="gap: 6px; margin-bottom: 10px">
          <span class="tag" :class="selected.is_read ? 'tag-success' : 'tag-danger'">{{ selected.is_read ? '已读' : '未读' }}</span>
          <span v-if="modalRead" class="tag tag-muted">刚刚标记为已读</span>
        </div>
        <p style="font-size: 13.5px; line-height: 1.8; color: var(--ink-2)">{{ selected.body }}</p>
      </template>
      <template #footer>
        <button type="button" class="btn btn-outline" @click="modalOpen = false">关闭</button>
        <button v-if="selected?.link" type="button" class="btn btn-dark" data-testid="notif-modal-link" @click="goLink">
          前往查看 <AppIcon name="chevron-right" :size="14" />
        </button>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.notif-card {
  border-radius: 19px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
  overflow: hidden;
}

.notif-card.unread {
  background:
    radial-gradient(circle at 100% 0%, rgba(242, 187, 98, 0.17), transparent 44%),
    var(--surface);
  border-color: rgba(219, 171, 97, 0.34);
}

.notif-body {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  width: 100%;
  padding: 13px;
  border: none;
  background: transparent;
}

.notif-body:active {
  background: rgba(251, 245, 236, 0.7);
}

.notif-title {
  font-size: 14px;
  font-weight: 700;
  line-height: 1.45;
  color: var(--ink);
}

.notif-card:not(.unread) .notif-title {
  font-weight: 600;
  color: var(--ink-2);
}

.unread-dot {
  width: 8px;
  height: 8px;
  flex-shrink: 0;
  margin-top: 6px;
  border-radius: 50%;
  background: #dd6252;
  box-shadow: 0 0 0 3px rgba(221, 98, 82, 0.14);
}

.notif-body-text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  margin-top: 3px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--muted);
}
</style>
