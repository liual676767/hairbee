<script setup lang="ts">
import { ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

interface NoticeItem {
  id: number
  title: string
  content: string
  time: string
  read: boolean
  tag: string
}

const appStore = useAppStore()

const demoNotices = ref<NoticeItem[]>([
  { id: 1, title: '欢迎来到发小蜜', content: '演示消息：完成首次发质检测后，可在这里查看报告生成、养护提醒与活动通知。', time: '2026-12-20 20:30', read: false, tag: '演示数据' },
  { id: 2, title: '发质报告已生成', content: '演示消息：你的演示报告已生成，可前往“报告”查看核心结果、分析依据与洗护建议。', time: '2026-12-20 20:31', read: false, tag: '演示数据' },
  { id: 3, title: '今日养护打卡提醒', content: '演示消息：今日养护任务“温和清洁 + 发尾保湿”待完成，打卡可得 5 蜜豆（演示）。', time: '2026-12-23 09:00', read: true, tag: '演示数据' }
])

function markRead(item: NoticeItem) {
  item.read = true
}

function markAllRead() {
  demoNotices.value.forEach((item) => {
    item.read = true
  })
  uni.showToast({ title: '已全部标为已读（演示）', icon: 'none' })
}

ensureSessionForMode()
</script>

<template>
  <HbPage title="消息通知" :back="true">
    <template v-if="appStore.isDemoMode">
      <view class="hb-between">
        <text class="hb-muted">演示数据 · 共 {{ demoNotices.length }} 条消息</text>
        <text class="hb-link hb-press" @click="markAllRead">全部已读</text>
      </view>

      <view class="notice-list">
        <view v-for="item in demoNotices" :key="item.id" class="notice-item hb-press" :class="{ 'notice-item--unread': !item.read }" @click="markRead(item)">
          <view class="notice-item__head">
            <view class="hb-row hb-gap-2">
              <view v-if="!item.read" class="notice-dot" />
              <text class="notice-title">{{ item.title }}</text>
            </view>
            <HbTag variant="gold">{{ item.tag }}</HbTag>
          </view>
          <text class="notice-content">{{ item.content }}</text>
          <text class="notice-time">{{ item.time }}</text>
        </view>
      </view>

      <view class="hb-notice hb-notice--muted hb-mt-4">
        真实消息通知将在服务端站内信与订阅消息模块上线后接入；当前仅为演示消息列表与已读交互。
      </view>

      <view class="notice-links">
        <HbButton variant="ghost" size="md" @click="go(ROUTES.subscribe)">订阅提醒设置</HbButton>
        <HbButton variant="ghost" size="md" @click="goTab('home')">返回首页</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无消息通知"
          desc="报告生成、养护提醒与系统通知将在对应模块上线后展示真实消息。"
          action-text="查看订阅提醒设置"
          @action="go(ROUTES.subscribe)"
        />
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.notice-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.notice-item {
  background: #fff;
  border-radius: 16px;
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
  border-left: 3px solid transparent;
}

.notice-item--unread {
  border-left-color: var(--hb-primary);
}

.notice-item__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.notice-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--hb-primary);
  flex-shrink: 0;
}

.notice-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.notice-content {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.notice-time {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.notice-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
