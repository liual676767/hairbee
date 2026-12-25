<script setup lang="ts">
/**
 * 历史报告
 *
 * 设计依据 PAGE_AUDIT.md §2.14（「演示态 2 条，无分页、无筛选」）：
 *  - 按时间分组（本月 / 更早），组头显示数量；
 *  - 筛选保留「全部 / 最近 30 天 / 更早」，并给出每档计数；
 *  - 空状态统一用 HbEmpty。
 */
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

interface HistoryItem {
  id: string
  no: string
  date: string
  /** 分组用：month = 本月，earlier = 更早 */
  bucket: 'month' | 'earlier'
  title: string
  summary: string
  tags: string[]
  current: boolean
}

const appStore = useAppStore()
const filter = ref<'all' | 'month' | 'earlier'>('all')
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const allReports = computed<HistoryItem[]>(() => {
  if (!demo.value) return []
  return [
    {
      id: 'demo-1',
      no: demo.value.report.report_no,
      date: '2026-12-20 20:31',
      bucket: 'month',
      title: '我的专属发质分析报告',
      summary: demo.value.report.core_summary,
      tags: demo.value.report.tags.slice(0, 3),
      current: true
    },
    {
      id: 'demo-2',
      no: 'DEMO-RPT-20261128-001',
      date: '2026-11-28 21:05',
      bucket: 'earlier',
      title: '我的专属发质分析报告（演示历史）',
      summary: '演示历史记录：用于展示历史报告列表、时间分组与对比入口，非真实检测结果。',
      tags: ['演示历史记录', '问卷版本 v0.9'],
      current: false
    }
  ]
})

const counts = computed(() => ({
  all: allReports.value.length,
  month: allReports.value.filter((i) => i.bucket === 'month').length,
  earlier: allReports.value.filter((i) => i.bucket === 'earlier').length
}))

const filtered = computed(() => {
  if (filter.value === 'month') return allReports.value.filter((i) => i.bucket === 'month')
  if (filter.value === 'earlier') return allReports.value.filter((i) => i.bucket === 'earlier')
  return allReports.value
})

/** 时间分组：本月 / 更早 */
const groups = computed(() => {
  const order: Array<{ key: 'month' | 'earlier'; title: string; desc: string }> = [
    { key: 'month', title: '本月', desc: '最近 30 天内的记录' },
    { key: 'earlier', title: '更早', desc: '30 天以前的记录' }
  ]
  return order
    .map((g) => ({ ...g, items: filtered.value.filter((i) => i.bucket === g.key) }))
    .filter((g) => g.items.length > 0)
})

function viewReport(item: HistoryItem) {
  if (item.id === 'demo-1') {
    goTab('report')
  } else {
    uni.showToast({ title: '演示历史报告仅用于展示列表结构', icon: 'none' })
  }
}

function removeReport() {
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
      <view class="history-head">
        <HbTag variant="gold">演示数据</HbTag>
        <text class="history-head__text">用于展示时间分组、筛选与对比入口</text>
      </view>

      <view class="filters">
        <view class="hb-chip" :class="{ 'hb-chip--active': filter === 'all' }" @click="filter = 'all'">
          全部 {{ counts.all }}
        </view>
        <view class="hb-chip" :class="{ 'hb-chip--active': filter === 'month' }" @click="filter = 'month'">
          本月 {{ counts.month }}
        </view>
        <view class="hb-chip" :class="{ 'hb-chip--active': filter === 'earlier' }" @click="filter = 'earlier'">
          更早 {{ counts.earlier }}
        </view>
      </view>

      <view v-if="groups.length" class="groups">
        <view v-for="group in groups" :key="group.key" class="group">
          <view class="group__head">
            <text class="group__title">{{ group.title }}</text>
            <text class="group__meta">{{ group.items.length }} 份 · {{ group.desc }}</text>
          </view>

          <view class="group__list">
            <HbCard v-for="item in group.items" :key="item.id" padding="15px 16px">
              <view class="hb-between">
                <view class="hb-row hb-gap-2">
                  <HbTag variant="gold">演示数据</HbTag>
                  <text class="item-date">{{ item.date }}</text>
                </view>
                <HbTag v-if="item.current" variant="green">最近一次</HbTag>
              </view>
              <text class="item-title">{{ item.title }}</text>
              <text class="item-summary">{{ item.summary }}</text>
              <view class="item-tags">
                <HbTag v-for="tag in item.tags" :key="tag" variant="gray">{{ tag }}</HbTag>
              </view>
              <text class="item-no">编号 {{ item.no }}</text>
              <view class="item-actions">
                <HbButton variant="soft" size="md" :block="false" @click="viewReport(item)">查看报告</HbButton>
                <HbButton variant="ghost" size="md" :block="false" @click="removeReport">删除</HbButton>
              </view>
            </HbCard>
          </view>
        </view>
      </view>

      <HbCard v-else class="hb-mt-4">
        <HbEmpty
          compact
          title="该筛选条件下暂无记录"
          desc="切换到「全部」可以看到所有演示记录。"
          action-text="查看全部"
          @action="filter = 'all'"
        />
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
          desc="完成真实检测后，每次报告都会保存在这里，支持按时间分组、筛选、删除、两份报告对比与趋势查看。"
          action-text="去检测"
          @action="goTab('detect')"
        />
      </HbCard>
      <view class="history-note">
        <text class="history-note__text">
          趋势图表仅展示真实记录；不同问卷版本或分析模式下的结果会先进行可比性判断并提示差异，不会把评分变化宣传为治疗效果。
        </text>
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.history-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.history-head__text {
  flex: 1;
  font-size: 11px;
  color: var(--hb-text-2);
}

.filters {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.groups {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.group__head {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 9px;
}

.group__title {
  font-size: 17px;
  font-weight: 600;
  color: var(--hb-text);
}

.group__meta {
  font-size: 11px;
  color: var(--hb-text-3);
  text-align: right;
}

.group__list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.item-date {
  font-size: 11px;
  color: var(--hb-text-3);
  font-variant-numeric: tabular-nums;
}

.item-title {
  display: block;
  margin-top: 8px;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--hb-text);
}

.item-summary {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.item-tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.item-no {
  display: block;
  margin-top: 10px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.item-actions {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 12px;
}

.history-tools {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 20px;
}

.history-note {
  margin-top: 16px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.history-note__text {
  font-size: 11px;
  line-height: 1.65;
  color: var(--hb-text-2);
}
</style>
