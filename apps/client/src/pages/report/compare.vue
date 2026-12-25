<script setup lang="ts">
/**
 * 报告对比
 *
 * 设计依据 PAGE_AUDIT.md §2.14（「两份报告对比为并列卡片，无差异高亮」）：
 *  - 并列卡片保留，但把「两份内容不同」的维度显著高亮（差异条 + 差异标签）；
 *  - 相同的维度弱化，避免用户逐行比对；
 *  - 对比数据来自页面内声明的演示对比数据（明确标注），不涉及真实报告。
 */
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { goTab } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

interface Row {
  label: string
  a: string
  b: string
  /** 是否为可比项：不可比时不判定差异 */
  comparable: boolean
}

const rows = computed<Row[]>(() => [
  { label: '头皮状态倾向', a: '头皮偏油倾向', b: '头皮偏油倾向', comparable: true },
  { label: '发丝特点', a: '发尾偏干、容易扁塌', b: '发尾偏干', comparable: true },
  { label: '自述出油频率', a: '12 至 24 小时', b: '1 至 2 天', comparable: true },
  { label: '自述毛躁情况', a: '发尾存在一定毛躁', b: '发尾毛躁较明显', comparable: true },
  { label: '日常护理习惯', a: '染发后加强发尾保湿', b: '未规律使用护发素', comparable: true },
  { label: '当前洗护需求', a: '温和清洁、发尾保湿', b: '发尾保湿、烫染护理', comparable: true },
  { label: '使用商品反馈', a: '暂无真实使用反馈', b: '暂无真实使用反馈', comparable: false }
])

const diffCount = computed(() => rows.value.filter((r) => r.comparable && r.a !== r.b).length)
const sameCount = computed(() => rows.value.filter((r) => r.comparable && r.a === r.b).length)
</script>

<template>
  <HbPage title="报告对比" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="compare-head">
        <HbTag variant="gold">演示数据</HbTag>
        <text class="compare-head__text">对比维度与可比性提示，不代表真实检测变化</text>
      </view>

      <!-- 两份报告并列 -->
      <view class="picks">
        <view class="pick">
          <text class="pick__tag">报告 A</text>
          <text class="pick__title">2026-12-20</text>
          <text class="pick__meta">问卷 v1.0 · 演示</text>
        </view>
        <view class="pick__vs">VS</view>
        <view class="pick">
          <text class="pick__tag">报告 B</text>
          <text class="pick__title">2026-11-28</text>
          <text class="pick__meta">问卷 v0.9 · 演示</text>
        </view>
      </view>

      <view class="diff-summary">
        <view class="diff-summary__item">
          <text class="diff-summary__num">{{ diffCount }}</text>
          <text class="diff-summary__label">项存在差异</text>
        </view>
        <view class="diff-summary__divider" />
        <view class="diff-summary__item">
          <text class="diff-summary__num diff-summary__num--same">{{ sameCount }}</text>
          <text class="diff-summary__label">项一致</text>
        </view>
        <view class="diff-summary__divider" />
        <view class="diff-summary__item">
          <text class="diff-summary__num diff-summary__num--nocomp">1</text>
          <text class="diff-summary__label">项不可比</text>
        </view>
      </view>

      <view class="compat">
        <uni-icons type="info" size="13" color="#7C5206" />
        <text class="compat__text">
          可比性提示：两份演示报告的问卷版本不同（v1.0 / v0.9），差异仅作界面展示，不构成结论判断；评分变化不代表护理效果。
        </text>
      </view>

      <!-- 对比表：差异项高亮 -->
      <view class="table">
        <view class="table__head">
          <text class="cell cell--label">对比维度</text>
          <text class="cell cell--head">报告 A</text>
          <text class="cell cell--head">报告 B</text>
        </view>
        <view
          v-for="row in rows"
          :key="row.label"
          class="table__row"
          :class="{
            'table__row--diff': row.comparable && row.a !== row.b,
            'table__row--same': row.comparable && row.a === row.b,
            'table__row--nocomp': !row.comparable
          }"
        >
          <view class="cell cell--label">
            <view v-if="row.comparable && row.a !== row.b" class="cell__diff-mark" />
            <text class="cell__label-text">{{ row.label }}</text>
          </view>
          <view class="cell">
            <text class="cell__value">{{ row.a }}</text>
            <text v-if="row.comparable && row.a !== row.b" class="cell__flag">差异</text>
          </view>
          <view class="cell">
            <text class="cell__value">{{ row.b }}</text>
            <text v-if="row.comparable && row.a !== row.b" class="cell__flag">差异</text>
            <text v-else-if="!row.comparable" class="cell__flag cell__flag--nocomp">不可比</text>
          </view>
        </view>
      </view>

      <text class="table-note">带玫红左边线的行表示两份报告在该维度上不同；灰色行表示内容一致或不可比较。</text>

      <view class="compare-actions">
        <HbButton size="lg" @click="goTab('report')">返回我的报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无报告可对比"
          desc="至少需要两份真实发质报告才能进行对比；当前报告生成链路尚未接入。"
          action-text="了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">对比维度</text>
        <text class="compare-desc">
          头皮状态倾向、发丝特点、自述出油频率、自述毛躁情况、日常护理习惯、当前洗护需求、使用商品反馈。不同问卷版本或分析模式会先判断可比性并提示差异。
        </text>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.compare-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.compare-head__text {
  flex: 1;
  font-size: 11px;
  color: var(--hb-text-2);
}

.picks {
  display: flex;
  flex-direction: row;
  align-items: stretch;
  gap: 8px;
  margin-top: 14px;
}

.pick {
  flex: 1;
  min-width: 0;
  padding: 12px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
  display: flex;
  flex-direction: column;
}

.pick__tag {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--hb-primary-dark);
}

.pick__title {
  display: block;
  margin-top: 3px;
  font-size: 15px;
  font-weight: 600;
  color: var(--hb-text);
  font-variant-numeric: tabular-nums;
}

.pick__meta {
  display: block;
  margin-top: 3px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.pick__vs {
  align-self: center;
  flex-shrink: 0;
  padding: 5px 8px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary-soft);
  font-size: 11px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}

.diff-summary {
  display: flex;
  flex-direction: row;
  align-items: center;
  margin-top: 14px;
  padding: 12px 8px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.diff-summary__item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.diff-summary__num {
  font-family: var(--hb-font-num);
  font-size: 20px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--hb-primary-dark);
}

.diff-summary__num--same {
  color: var(--hb-success);
}

.diff-summary__num--nocomp {
  color: var(--hb-text-3);
}

.diff-summary__label {
  font-size: 11px;
  color: var(--hb-text-3);
}

.diff-summary__divider {
  width: 1px;
  height: 24px;
  background: var(--hb-line);
}

.compat {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 6px;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
}

.compat__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.65;
  color: var(--hb-warning-ink);
}

.table {
  margin-top: 16px;
  border-radius: var(--hb-radius-card);
  overflow: hidden;
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.table__head {
  display: flex;
  flex-direction: row;
  background: var(--hb-neutral-soft);
}

.table__row {
  display: flex;
  flex-direction: row;
  border-top: 1px solid var(--hb-line);
}

.table__row--diff {
  background: var(--hb-primary-soft);
}

.table__row--same {
  background: var(--hb-surface);
}

.table__row--nocomp {
  background: var(--hb-bg);
}

.cell {
  flex: 1;
  min-width: 0;
  padding: 10px 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.cell--label {
  flex: 0 0 88px;
  flex-direction: row;
  align-items: flex-start;
  gap: 5px;
  background: rgba(247, 242, 239, 0.6);
}

.cell--head {
  font-size: 11px;
  font-weight: 600;
  color: var(--hb-text-2);
}

.cell__label-text {
  flex: 1;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--hb-text);
}

.cell__diff-mark {
  width: 2px;
  height: 14px;
  margin-top: 2px;
  border-radius: 1px;
  background: var(--hb-primary);
  flex-shrink: 0;
}

.cell__value {
  font-size: 11px;
  line-height: 1.55;
  color: var(--hb-text-2);
  word-break: break-word;
}

.table__row--diff .cell__value {
  color: var(--hb-text);
  font-weight: 500;
}

.cell__flag {
  align-self: flex-start;
  padding: 1px 5px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-primary);
  font-size: 11px;
  font-weight: 600;
  line-height: 1.4;
  color: #ffffff;
}

.cell__flag--nocomp {
  background: var(--hb-neutral-soft);
  color: var(--hb-text-3);
}

.table-note {
  display: block;
  margin-top: 9px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-3);
}

.compare-actions {
  margin-top: 20px;
}

.compare-desc {
  display: block;
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

@media (max-width: 340px) {
  .cell--label {
    flex: 0 0 74px;
  }
}
</style>
