<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import HbSectionHead from '@/components/HbSectionHead.vue'
import HbBarChart from '@/components/HbBarChart.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()
const demo = computed(() => appStore.demoOverview)
const report = computed(() => demo.value?.report || null)

onShow(() => {
  ensureSessionForMode()
})

const evidenceGroups = computed(() => {
  if (!report.value) return []
  const ev = report.value.evidence
  return [
    { key: 'questionnaire', title: '来自你的问卷', icon: 'compose', items: ev.questionnaire, tag: '用户自述' },
    { key: 'image', title: '来自照片的可见表现', icon: 'image', items: ev.image, tag: '照片观察' },
    { key: 'knowledge', title: '来自洗护知识库', icon: 'folder-add', items: ev.knowledge, tag: '知识库建议' },
    { key: 'unknown', title: '尚无法确认的信息', icon: 'help', items: ev.unknown, tag: '信息边界' }
  ]
})

const adviceList = computed(() => {
  if (!report.value) return []
  const a = report.value.care_advice
  return [
    { label: '推荐清洁方式', value: a.cleansing },
    { label: '护发素使用建议', value: a.conditioner },
    { label: '发尾护理建议', value: a.ends_care },
    { label: '日常护理习惯', value: a.daily_habits },
    { label: '需要避免的误区', value: a.avoid }
  ]
})

const shortcuts = [
  { label: '深度洗护建议', icon: 'font', url: ROUTES.deepCare },
  { label: '历史报告', icon: 'list', url: ROUTES.history },
  { label: '报告对比', icon: 'tune', url: ROUTES.reportCompare },
  { label: '发质趋势', icon: 'up', url: ROUTES.trend },
  { label: 'AI 洗护顾问', icon: 'chat', url: ROUTES.advisor },
  { label: '分享海报', icon: 'paperplane', url: ROUTES.poster }
]

function retry() {
  appStore.loadDemoOverview(true).catch(() => null)
}
</script>

<template>
  <HbPage title="发质报告" tab="report">
    <HbModeBanner />

    <template v-if="appStore.isDemoMode">
      <template v-if="report && demo">
        <view class="report-cover">
          <view class="hb-row hb-gap-2">
            <HbTag variant="gold">演示数据</HbTag>
            <text class="hb-muted">报告版本 {{ report.version }}</text>
          </view>
          <text class="report-cover__title">{{ report.title }}</text>
          <text class="report-cover__no">报告编号 {{ report.report_no }}</text>
          <view class="report-cover__meta">
            <view class="report-meta"><text class="report-meta__v">{{ report.generated_at }}</text><text class="report-meta__k">生成时间</text></view>
            <view class="report-meta"><text class="report-meta__v">{{ report.image_count }} 张</text><text class="report-meta__k">示例照片</text></view>
            <view class="report-meta"><text class="report-meta__v">{{ report.questionnaire_version }}</text><text class="report-meta__k">问卷版本</text></view>
          </view>
          <view class="report-cover__ai">
            <uni-icons type="info" size="14" color="#8A5A00" />
            <text class="report-cover__ai-text">{{ report.ai_generated_label }} · {{ report.analysis_mode }}</text>
          </view>
        </view>

        <!-- 核心结果 -->
        <view class="hb-mt-5">
          <HbSectionHead title="核心结果" />
          <HbCard>
            <text class="report-summary">{{ report.core_summary }}</text>
            <view class="report-tags">
              <HbTag v-for="tag in report.tags" :key="tag">{{ tag }}</HbTag>
            </view>
          </HbCard>
        </view>

        <!-- 发质特征图表 -->
        <view class="hb-mt-5">
          <HbSectionHead title="发质特征图表" subtitle="演示相对特征评分" />
          <HbCard>
            <HbBarChart :items="report.features" />
            <text class="hb-muted chart-note">评分为问卷规则与可观察特征的相对展示值，不是医学检测数值；“暂无数据”维度不会自动补齐。</text>
          </HbCard>
        </view>

        <!-- 分析依据 -->
        <view class="hb-mt-5">
          <HbSectionHead title="分析依据" subtitle="区分信息来源" />
          <view class="evidence-list">
            <HbCard v-for="group in evidenceGroups" :key="group.key" padding="14px 16px">
              <view class="hb-between">
                <view class="hb-row hb-gap-2">
                  <uni-icons :type="group.icon" size="17" color="#C84262" />
                  <text class="evidence-title">{{ group.title }}</text>
                </view>
                <HbTag variant="gray">{{ group.tag }}</HbTag>
              </view>
              <view v-for="(item, index) in group.items" :key="index" class="evidence-item">
                <view class="evidence-dot" />
                <text class="evidence-text">{{ item }}</text>
              </view>
            </HbCard>
          </view>
        </view>

        <!-- 个性化洗护建议 -->
        <view class="hb-mt-5">
          <HbSectionHead title="个性化洗护建议" action-text="深度建议" @action="go(ROUTES.deepCare)" />
          <HbCard>
            <view v-for="(item, index) in adviceList" :key="item.label" class="advice-row" :class="{ 'advice-row--last': index === adviceList.length - 1 }">
              <text class="advice-row__label">{{ item.label }}</text>
              <text class="advice-row__value">{{ item.value }}</text>
            </view>
          </HbCard>
        </view>

        <!-- 成分关注清单 -->
        <view class="hb-mt-5">
          <HbSectionHead title="成分关注清单" action-text="成分查询" @action="go(ROUTES.ingredients)" />
          <HbCard>
            <view v-for="(item, index) in report.ingredient_focus" :key="index" class="ingredient-row">
              <text class="ingredient-row__name">{{ item.name }}</text>
              <text class="ingredient-row__reason">{{ item.reason }}</text>
            </view>
          </HbCard>
          <text class="hb-muted chart-note">成分说明仅用于洗护参考，不会将常规化妆品成分简单认定为有害。</text>
        </view>

        <!-- 推荐洗发水 Top3 -->
        <view class="hb-mt-5">
          <HbSectionHead title="推荐洗发水 Top3" subtitle="演示商品" action-text="全部推荐" @action="goTab('recommend')" />
          <view class="top-list">
            <view v-for="item in demo.recommendations" :key="item.rank" class="top-item hb-press" @click="go(`${ROUTES.productDetail}?id=demo-${item.rank}`)">
              <view class="top-item__rank">TOP {{ item.rank }}</view>
              <view class="hb-flex-1">
                <view class="hb-row hb-gap-2">
                  <text class="top-item__brand">{{ item.brand }}</text>
                  <HbTag variant="gold">演示商品</HbTag>
                </view>
                <text class="top-item__name">{{ item.name }}</text>
                <text class="top-item__reason">{{ item.reason }}</text>
                <view class="top-item__foot">
                  <text class="top-item__price">{{ formatPrice(item.price_cents) }} / {{ item.spec }}</text>
                  <text class="top-item__score">{{ item.match_label }} {{ item.match_score }}</text>
                </view>
              </view>
            </view>
          </view>
        </view>

        <!-- 下一步操作 -->
        <view class="hb-mt-5">
          <HbSectionHead title="下一步操作" />
          <view class="shortcut-grid">
            <view v-for="item in shortcuts" :key="item.label" class="shortcut hb-press" @click="go(item.url)">
              <view class="shortcut__icon"><uni-icons :type="item.icon" size="19" color="#C84262" /></view>
              <text class="shortcut__label">{{ item.label }}</text>
            </view>
          </view>
        </view>

        <view class="hb-notice hb-notice--muted hb-mt-5">
          <text class="disclaimer-title">结果说明</text>
          <text class="disclaimer-text">{{ report.disclaimer }}</text>
        </view>
      </template>

      <HbCard v-else-if="appStore.demoLoading || (!appStore.demoError && !report)" class="hb-mt-4">
        <text class="hb-body">正在加载演示报告…</text>
      </HbCard>
      <HbCard v-else class="hb-mt-4">
        <HbEmpty title="演示报告暂时无法加载" :desc="appStore.demoError || '请确认本地后端服务已启动'" action-text="重新加载" @action="retry" />
      </HbCard>
    </template>

    <template v-else>
      <HbCard class="hb-mt-4">
        <HbEmpty
          v-if="userStore.isLoggedIn"
          title="还没有发质报告"
          desc="完成 AI 拍照检测与发质问卷后，你的专属报告会显示在这里。报告生成能力将在第二阶段接入。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
        <HbEmpty
          v-else
          title="登录后查看你的发质报告"
          desc="登录后同步检测记录与历史报告。"
          action-text="去登录"
          @action="go(ROUTES.login)"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">报告中心包含什么</text>
        <view class="formal-feature"><text class="formal-feature__t">历史报告与筛选</text><text class="formal-feature__d">按时间查看每次检测报告，支持删除与对比两份报告。</text></view>
        <view class="formal-feature"><text class="formal-feature__t">发质趋势</text><text class="formal-feature__d">仅展示真实记录的变化，不同问卷版本会提示可比性差异。</text></view>
        <view class="formal-feature"><text class="formal-feature__t">分享海报</text><text class="formal-feature__d">默认隐藏手机号等身份信息，不展示医疗诊断式结论。</text></view>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.report-cover {
  border-radius: 22px;
  padding: 20px 18px;
  background: linear-gradient(155deg, #fff1f3 0%, #ffe9e0 55%, #fff4e3 100%);
  border: 1px solid rgba(239, 98, 125, 0.1);
}

.report-cover__title {
  display: block;
  margin-top: 12px;
  font-size: 25px;
  line-height: 1.35;
  font-weight: 700;
  color: var(--hb-text);
}

.report-cover__no {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  color: var(--hb-text-3);
}

.report-cover__meta {
  display: flex;
  flex-direction: row;
  margin-top: 16px;
  padding: 12px 4px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.72);
}

.report-meta {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.report-meta__v {
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-text);
  white-space: nowrap;
}

.report-meta__k {
  font-size: 10px;
  color: var(--hb-text-3);
}

.report-cover__ai {
  margin-top: 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.report-cover__ai-text {
  font-size: 11px;
  color: #8a5a00;
  line-height: 1.5;
}

.report-summary {
  display: block;
  font-size: 15px;
  line-height: 1.8;
  color: var(--hb-text);
}

.report-tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 14px;
}

.chart-note {
  display: block;
  margin-top: 12px;
  line-height: 1.6;
}

.evidence-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.evidence-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.evidence-item {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  margin-top: 9px;
}

.evidence-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--hb-secondary);
  margin-top: 7px;
  flex-shrink: 0;
}

.evidence-text {
  flex: 1;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.advice-row {
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--hb-line);
}

.advice-row--last {
  padding-bottom: 0;
  margin-bottom: 0;
  border-bottom: none;
}

.advice-row__label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.advice-row__value {
  display: block;
  margin-top: 4px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.ingredient-row {
  padding: 10px 0;
  border-bottom: 1px solid var(--hb-line);
}

.ingredient-row:first-child {
  padding-top: 0;
}

.ingredient-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.ingredient-row__name {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.ingredient-row__reason {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.top-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.top-item {
  display: flex;
  flex-direction: row;
  gap: 12px;
  background: #fff;
  border-radius: 18px;
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
}

.top-item__rank {
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: linear-gradient(150deg, #fff1f3 0%, #fde9d6 100%);
  color: var(--hb-primary-dark);
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.top-item__brand {
  font-size: 11px;
  color: var(--hb-text-3);
}

.top-item__name {
  display: block;
  margin-top: 2px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.top-item__reason {
  display: block;
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.top-item__foot {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

.top-item__price {
  font-size: 13px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.top-item__score {
  font-size: 11px;
  color: var(--hb-text-3);
}

.shortcut-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.shortcut {
  background: #fff;
  border-radius: 16px;
  padding: 13px 6px 11px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  box-shadow: var(--hb-shadow-card);
}

.shortcut__icon {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: rgba(239, 98, 125, 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
}

.shortcut__label {
  font-size: 12px;
  color: var(--hb-text);
  font-weight: 500;
}

.disclaimer-title {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--hb-text-2);
  margin-bottom: 4px;
}

.disclaimer-text {
  display: block;
  font-size: 12px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.formal-feature {
  padding: 10px 0;
  border-bottom: 1px solid var(--hb-line);
}

.formal-feature:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.formal-feature__t {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.formal-feature__d {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}
</style>
