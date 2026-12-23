<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const filter = ref<'all' | 'recent' | 'earlier'>('all')
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const demoReports = computed(() => {
  if (!demo.value) return []
  return [
    {
      id: 'demo-1',
      no: demo.value.report.report_no,
      date: '2026-12-20 20:31',
      title: '我的专属发质分析报告',
      summary: demo.value.report.core_summary,
      tags: demo.value.report.tags.slice(0, 3),
      current: true
    },
    {
      id: 'demo-2',
      no: 'DEMO-RPT-20261128-001',
      date: '2026-11-28 21:05',
      title: '我的专属发质分析报告（演示历史）',
      summary: '演示历史记录：用于展示历史报告列表、筛选与对比界面，非真实检测结果。',
      tags: ['演示历史记录', '问卷版本 v0.9'],
      current: false
    }
  ]
})

const filtered = computed(() => {
  if (filter.value === 'recent') return demoReports.value.filter((item) => item.current)
  if (filter.value === 'earlier') return demoReports.value.filter((item) => !item.current)
  return demoReports.value
})

function viewReport(item: { id: string }) {
  if (item.id === 'demo-1') {
    goTab('report')
  } else {
    uni.showToast({ title: '演示历史报告仅用于展示列表结构', icon: 'none' })
  }
}

function removeReport(item: { id: string; title: string }) {
  uni.showModal({
    title: '删除报告',
    content: appStore.isDemoMode
      ? '演示模式下不会删除演示数据。正式环境的报告删除接口将在报告模块上线后启用。'
      : '报告删除接口将在报告模块上线后启用，当前没有可删除的真实报告。',
    showCancel: false,
    confirmText: '我知道了'
  })
}
</script>

<template>
  <HbPage title="历史报告" :back="true">
    <template v-if="appStore.isDemoMode">
      <view class="hb-notice hb-notice--info">
        演示数据：以下历史记录为演示内容，用于展示报告中心列表、筛选、删除与对比入口。
      </view>

      <view class="filter-row">
        <view class="hb-chip" :class="{ 'hb-chip--active': filter === 'all' }" @click="filter = 'all'">全部</view>
        <view class="hb-chip" :class="{ 'hb-chip--active': filter === 'recent' }" @click="filter = 'recent'">最近 30 天</view>
        <view class="hb-chip" :class="{ 'hb-chip--active': filter === 'earlier' }" @click="filter = 'earlier'">更早</view>
      </view>

      <view v-if="filtered.length" class="history-list">
        <HbCard v-for="item in filtered" :key="item.id" padding="16px">
          <view class="hb-between">
            <view class="hb-row hb-gap-2">
              <HbTag variant="gold">演示数据</HbTag>
              <text class="hb-muted">{{ item.date }}</text>
            </view>
            <HbTag v-if="item.current" variant="green">最近一次</HbTag>
          </view>
          <text class="history-title">{{ item.title }}</text>
          <text class="hb-body history-summary">{{ item.summary }}</text>
          <view class="history-tags">
            <HbTag v-for="tag in item.tags" :key="tag" variant="gray">{{ tag }}</HbTag>
          </view>
          <text class="hb-muted history-no">报告编号 {{ item.no }}</text>
          <view class="history-actions">
            <HbButton variant="soft" size="md" :block="false" @click="viewReport(item)">查看报告</HbButton>
            <HbButton variant="ghost" size="md" :block="false" @click="removeReport(item)">删除</HbButton>
          </view>
        </HbCard>
      </view>
      <HbCard v-else class="hb-mt-4">
        <HbEmpty compact title="该筛选条件下暂无演示记录" action-text="查看全部" @action="filter = 'all'" />
      </HbCard>

      <view class="history-tools">
        <HbButton variant="secondary" size="md" icon="tune" @click="go(ROUTES.reportCompare)">对比两份报告</HbButton>
        <HbButton variant="ghost" size="md" icon="up" @click="go(ROUTES.trend)">查看发质趋势</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无历史报告"
          desc="完成真实检测后，每次报告都会保存在这里，支持筛选、删除、两份报告对比与趋势查看。"
          action-text="去检测"
          @action="goTab('detect')"
        />
      </HbCard>
      <view class="hb-notice hb-notice--muted hb-mt-4">
        趋势图表仅展示真实记录；不同问卷版本或分析模式下的结果会先进行可比性判断并提示差异，不会把评分变化宣传为治疗效果。
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.filter-row {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.history-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.history-title {
  display: block;
  margin-top: 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--hb-text);
}

.history-summary {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.history-tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.history-no {
  display: block;
  margin-top: 10px;
}

.history-actions {
  display: flex;
  flex-direction: row;
  gap: 10px;
  margin-top: 12px;
}

.history-tools {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 18px;
}
</style>
