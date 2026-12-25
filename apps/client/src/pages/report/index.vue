<script setup lang="ts">
/**
 * 发质报告（演示态）
 *
 * 设计依据 PAGE_AUDIT.md §2.9：
 *  1. 修掉加载态死锁：原条件 `demoLoading || (!demoError && !report)` 在后端不可达且
 *     demoError 未赋值时永久 loading。改为三态互斥：
 *       demoLoading → 骨架；无 report → HbEmpty + 重试（不论 demoError 是否有值）；
 *       有 report → 内容。
 *  2. 封面用 HbScoreRing：数据只取 `report.features` 里真实存在的相对特征值，
 *     明确标注「演示相对特征值 · 非综合评分」，没有评分字段就不编造综合分。
 *  3. 发质特征改为横向条形 + 数值 + 等级标签。
 *  4. 分析依据 4 组改为时间线。
 *  5. 新增「风险提示与信息边界」：只来自 evidence.unknown 与 care_advice.avoid。
 *  6. 快捷入口 6 个改为横向滚动卡，与 mine 页工具网格区分。
 */
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import HbSectionHead from '@/components/HbSectionHead.vue'
import HbBarChart from '@/components/HbBarChart.vue'
import HbScoreRing from '@/components/HbScoreRing.vue'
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

/** 有数据的最强特征（value 最高），用于封面主标题与环形展示 */
const strongestFeature = computed(() => {
  if (!report.value) return null
  const scored = report.value.features.filter((f) => typeof f.score === 'number' && f.score !== null) as Array<{
    key: string
    label: string
    score: number
    note: string
  }>
  if (!scored.length) return null
  return [...scored].sort((a, b) => b.score - a.score)[0]
})

const emptyFeatureCount = computed(
  () => report.value?.features.filter((f) => f.score === null || f.score === undefined).length || 0
)

/** 特征等级：仅描述「相对强弱」，不是临床分级 */
const FEATURE_LEVELS = ['偏低', '中低', '中等', '偏高', '较高']
const featureItems = computed(() =>
  (report.value?.features || []).map((f) => ({
    key: f.key,
    label: f.label,
    score: f.score,
    tone: f.score === null || f.score === undefined ? ('muted' as const) : ('brand' as const)
  }))
)

const evidenceGroups = computed(() => {
  if (!report.value) return []
  const ev = report.value.evidence
  return [
    { key: 'questionnaire', title: '来自你的问卷', caption: '用户自述', items: ev.questionnaire },
    { key: 'image', title: '照片可见表现', caption: '照片观察', items: ev.image },
    { key: 'knowledge', title: '洗护知识库', caption: '知识库建议', items: ev.knowledge },
    { key: 'unknown', title: '尚无法确认', caption: '信息边界', items: ev.unknown }
  ]
})

const adviceList = computed(() => {
  if (!report.value) return []
  const a = report.value.care_advice
  return [
    { label: '清洁方式', value: a.cleansing },
    { label: '护发素', value: a.conditioner },
    { label: '发尾护理', value: a.ends_care },
    { label: '日常习惯', value: a.daily_habits }
  ]
})

/** 风险提示：只聚合既有数据，不新增判断 */
const risks = computed(() => {
  if (!report.value) return []
  const avoid = report.value.care_advice.avoid
  return [
    ...(avoid ? [{ kind: 'avoid' as const, text: avoid }] : []),
    ...report.value.evidence.unknown.map((text) => ({ kind: 'unknown' as const, text }))
  ]
})

const shortcuts = [
  { label: '深度洗护', desc: '分清洁 / 护理 / 避雷', icon: 'font', url: ROUTES.deepCare },
  { label: '历史报告', desc: '按时间分组查看', icon: 'list', url: ROUTES.history },
  { label: '报告对比', desc: '并列高亮差异', icon: 'tune', url: ROUTES.reportCompare },
  { label: '发质趋势', desc: '变化曲线', icon: 'up', url: ROUTES.trend },
  { label: '洗护顾问', desc: '规则回复演示', icon: 'chat', url: ROUTES.advisor },
  { label: '分享海报', desc: '预览与文案', icon: 'paperplane', url: ROUTES.poster }
]

function retry() {
  appStore.loadDemoOverview(true).catch(() => null)
}
</script>

<template>
  <HbPage title="发质报告" tab="report">
    <HbModeBanner />

    <!-- 正式模式：无真实报告链路，保持诚实空态 -->
    <template v-if="!appStore.isDemoMode">
      <HbCard class="hb-mt-4">
        <HbEmpty
          v-if="userStore.isLoggedIn"
          title="还没有发质报告"
          desc="当前尚未接入 AI 分析任务，因此不会生成报告。检测流程与问卷草稿已可用，可先了解报告结构。"
          action-text="了解检测流程"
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
        <view class="formal-feature">
          <text class="formal-feature__t">历史报告与筛选</text>
          <text class="formal-feature__d">按时间分组查看每次检测报告，支持删除与对比两份报告。</text>
        </view>
        <view class="formal-feature">
          <text class="formal-feature__t">发质趋势</text>
          <text class="formal-feature__d">仅展示真实记录的变化，不同问卷版本会提示可比性差异。</text>
        </view>
        <view class="formal-feature">
          <text class="formal-feature__t">分享海报</text>
          <text class="formal-feature__d">默认隐藏手机号等身份信息，不展示医疗诊断式结论。</text>
        </view>
      </HbCard>
    </template>

    <template v-else>
      <!-- 加载中：骨架 -->
      <view v-if="appStore.demoLoading" class="skeleton hb-mt-4">
        <view class="skeleton__hero" />
        <view class="skeleton__line" />
        <view class="skeleton__line skeleton__line--short" />
        <view class="skeleton__block" />
      </view>

      <!-- 加载结束且无数据：不论 demoError 是否有值都进入空态 -->
      <HbCard v-else-if="!report" class="hb-mt-4">
        <HbEmpty
          title="演示报告暂时无法加载"
          :desc="appStore.demoError || '演示数据服务未响应。报告内容依赖本地后端返回的演示快照。'"
          action-text="重新加载"
          @action="retry"
        />
      </HbCard>

      <!-- 有数据 -->
      <template v-else>
        <!-- 封面 -->
        <view class="cover">
          <view class="cover__top">
            <HbTag variant="gold">演示数据</HbTag>
            <text class="cover__version">报告 {{ report.version }}</text>
          </view>
          <text class="cover__title">{{ report.title }}</text>
          <text class="cover__no">{{ report.report_no }} · {{ report.generated_at }}</text>

          <view class="cover__main">
            <HbScoreRing
              v-if="strongestFeature"
              :score="strongestFeature.score"
              :size="112"
              :thickness="9"
              tone="gold"
              :label="strongestFeature.label"
              :suffix="'相对值'"
              hole-bg="rgba(255, 255, 255, 0.86)"
            />
            <view class="cover__aside">
              <template v-if="strongestFeature">
                <text class="cover__aside-kicker">最显著特征</text>
                <text class="cover__aside-title">{{ strongestFeature.label }}</text>
                <text class="cover__aside-desc">
                  该维度在演示数据中相对值最高（{{ strongestFeature.score }} / 100），因此作为封面主指标。
                </text>
                <text class="cover__aside-caption">演示相对特征值 · 非综合评分 · 规则推导</text>
              </template>
              <template v-else>
                <text class="cover__aside-kicker">综合状态</text>
                <text class="cover__aside-title">需检测</text>
                <text class="cover__aside-desc">演示数据中没有任何可用的特征分值，因此不显示评分。</text>
              </template>
            </view>
          </view>

          <text class="cover__summary">{{ report.core_summary }}</text>

          <view class="cover__tags">
            <HbTag v-for="tag in report.tags" :key="tag" variant="gray">{{ tag }}</HbTag>
          </view>

          <view class="cover__meta">
            <view class="meta">
              <text class="meta__v">{{ report.image_count }} 张</text>
              <text class="meta__k">示例照片</text>
            </view>
            <view class="meta">
              <text class="meta__v">{{ report.questionnaire_version }}</text>
              <text class="meta__k">问卷版本</text>
            </view>
            <view class="meta">
              <text class="meta__v">{{ emptyFeatureCount }} 项</text>
              <text class="meta__k">暂无数据维度</text>
            </view>
          </view>

          <view class="cover__note">
            <uni-icons type="info" size="13" color="#7C5206" />
            <text class="cover__note-text">{{ report.ai_generated_label }} · {{ report.analysis_mode }}</text>
          </view>
        </view>

        <!-- 发质特征：横向条形 + 数值 + 等级 -->
        <view class="hb-mt-5">
          <HbSectionHead title="发质特征" subtitle="演示相对特征值，非医学检测数值" />
          <HbCard>
            <HbBarChart
              :items="featureItems"
              layout="horizontal"
              tone="brand"
              show-value
              show-level
              :level-labels="FEATURE_LEVELS"
              note="等级按相对值分档（偏低 → 较高），只描述强弱，不代表临床严重程度。「暂无数据」维度不会自动补齐。"
            />
          </HbCard>
        </view>

        <!-- 分析依据：时间线 -->
        <view class="hb-mt-5">
          <HbSectionHead title="分析依据" subtitle="按信息来源分离，可追溯" />
          <HbCard padding="16px 16px 8px">
            <view class="timeline">
              <view v-for="(group, gi) in evidenceGroups" :key="group.key" class="tl-item">
                <view class="tl-rail">
                  <view class="tl-dot" :class="{ 'tl-dot--last': gi === evidenceGroups.length - 1 }" />
                  <view v-if="gi < evidenceGroups.length - 1" class="tl-line" />
                </view>
                <view class="tl-body">
                  <view class="tl-head">
                    <text class="tl-title">{{ group.title }}</text>
                    <HbTag :variant="group.key === 'unknown' ? 'gray' : 'brand'">{{ group.caption }}</HbTag>
                  </view>
                  <view v-for="(item, index) in group.items" :key="index" class="tl-text-row">
                    <text class="tl-text">{{ item }}</text>
                  </view>
                  <text v-if="!group.items.length" class="tl-empty">该来源暂无可用信息</text>
                </view>
              </view>
            </view>
          </HbCard>
        </view>

        <!-- 风险提示与信息边界 -->
        <view v-if="risks.length" class="hb-mt-5">
          <HbSectionHead title="风险提示与信息边界" subtitle="来自报告的避雷建议与无法确认项" />
          <view class="risk-list">
            <view v-for="(risk, index) in risks" :key="index" class="risk" :class="`risk--${risk.kind}`">
              <view class="risk__icon">
                <uni-icons :type="risk.kind === 'avoid' ? 'clear' : 'help'" size="15" :color="risk.kind === 'avoid' ? '#AA6B12' : '#8D837C'" />
              </view>
              <view class="hb-flex-1">
                <text class="risk__tag">{{ risk.kind === 'avoid' ? '需要避免' : '无法确认' }}</text>
                <text class="risk__text">{{ risk.text }}</text>
              </view>
            </view>
          </view>
          <text class="risk-note">以上内容取自报告既有字段，未新增判断。若头皮出现明显红斑、破损、渗液或突然大量脱发，请直接就医。</text>
        </view>

        <!-- 洗护建议 -->
        <view class="hb-mt-5">
          <HbSectionHead title="洗护建议" action-text="展开详情" @action="go(ROUTES.deepCare)" />
          <HbCard>
            <view class="advice-grid">
              <view v-for="item in adviceList" :key="item.label" class="advice">
                <text class="advice__label">{{ item.label }}</text>
                <text class="advice__value">{{ item.value }}</text>
              </view>
            </view>
          </HbCard>
        </view>

        <!-- 成分关注 -->
        <view class="hb-mt-5">
          <HbSectionHead title="成分关注清单" action-text="成分查询" @action="go(ROUTES.ingredients)" />
          <HbCard>
            <view v-for="(item, index) in report.ingredient_focus" :key="index" class="ingredient">
              <text class="ingredient__name">{{ item.name }}</text>
              <text class="ingredient__reason">{{ item.reason }}</text>
            </view>
          </HbCard>
          <text class="risk-note">成分说明仅用于洗护参考，不会将常规化妆品成分简单认定为有害。</text>
        </view>

        <!-- 推荐 Top3 -->
        <view class="hb-mt-5">
          <HbSectionHead title="推荐洗发水 Top3" subtitle="演示商品" action-text="全部推荐" @action="goTab('recommend')" />
          <view class="top-list">
            <view
              v-for="item in demo?.recommendations || []"
              :key="item.rank"
              class="top-item hb-press"
              @click="go(`${ROUTES.productDetail}?id=demo-${item.rank}`)"
            >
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
                  <text class="top-item__score">{{ item.match_label }} {{ item.match_score }} · 规则推导</text>
                </view>
              </view>
            </view>
          </view>
        </view>

        <!-- 快捷入口：横向滚动卡（与 mine 页网格区分） -->
        <view class="hb-mt-5">
          <HbSectionHead title="下一步" />
          <scroll-view class="shortcut-scroll" scroll-x :show-scrollbar="false">
            <view class="shortcut-row">
              <view v-for="item in shortcuts" :key="item.label" class="shortcut hb-press" @click="go(item.url)">
                <view class="shortcut__icon">
                  <uni-icons :type="item.icon" size="18" color="#C84262" />
                </view>
                <text class="shortcut__label">{{ item.label }}</text>
                <text class="shortcut__desc">{{ item.desc }}</text>
              </view>
            </view>
          </scroll-view>
        </view>

        <view class="disclaimer hb-mt-5">
          <text class="disclaimer__title">结果说明</text>
          <text class="disclaimer__text">{{ report.disclaimer }}</text>
        </view>
      </template>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
/* ---------- 骨架 ---------- */
.skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.skeleton__hero {
  height: 210px;
  border-radius: var(--hb-radius-lg);
  background: var(--hb-neutral-soft);
}

.skeleton__line {
  height: 14px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
}

.skeleton__line--short {
  width: 62%;
}

.skeleton__block {
  height: 120px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-neutral-soft);
}

/* ---------- 封面 ---------- */
.cover {
  padding: 18px 16px 16px;
  border-radius: var(--hb-radius-lg);
  background: var(--hb-gradient-warm);
}

.cover__top {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.cover__version {
  font-size: 11px;
  color: var(--hb-text-2);
}

.cover__title {
  display: block;
  margin-top: 12px;
  font-family: var(--hb-font-serif);
  font-size: 22px;
  line-height: 1.36;
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 0.01em;
}

.cover__no {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
}

.cover__main {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 14px;
  margin-top: 16px;
}

.cover__aside {
  flex: 1;
  min-width: 0;
}

.cover__aside-kicker {
  display: block;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--hb-gold-ink);
}

.cover__aside-title {
  display: block;
  margin-top: 4px;
  font-size: 17px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--hb-text);
}

.cover__aside-desc {
  display: block;
  margin-top: 5px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.cover__aside-caption {
  display: block;
  margin-top: 5px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
}

.cover__summary {
  display: block;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid rgba(239, 98, 125, 0.14);
  font-size: 14px;
  line-height: 1.75;
  color: var(--hb-text);
}

.cover__tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.cover__meta {
  display: flex;
  flex-direction: row;
  margin-top: 14px;
  padding: 10px 2px;
  border-radius: var(--hb-radius-md);
  background: rgba(255, 255, 255, 0.7);
}

.meta {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.meta__v {
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-text);
  white-space: nowrap;
}

.meta__k {
  font-size: 11px;
  color: var(--hb-text-3);
}

.cover__note {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 5px;
  margin-top: 12px;
}

.cover__note-text {
  flex: 1;
  font-size: 11px;
  line-height: 1.55;
  color: var(--hb-warning-ink);
}

/* ---------- 时间线 ---------- */
.timeline {
  display: flex;
  flex-direction: column;
}

.tl-item {
  display: flex;
  flex-direction: row;
  align-items: stretch;
  gap: 10px;
}

.tl-rail {
  width: 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  flex-shrink: 0;
}

.tl-dot {
  width: 7px;
  height: 7px;
  margin-top: 7px;
  border-radius: 50%;
  background: var(--hb-primary);
  flex-shrink: 0;
}

.tl-dot--last {
  background: var(--hb-text-3);
}

.tl-line {
  width: 1px;
  flex: 1;
  min-height: 16px;
  background: var(--hb-line);
}

.tl-body {
  flex: 1;
  min-width: 0;
  padding-bottom: 16px;
}

.tl-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.tl-title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--hb-text);
}

.tl-text-row {
  margin-top: 6px;
}

.tl-text {
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.tl-empty {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  color: var(--hb-text-3);
}

/* ---------- 风险提示 ---------- */
.risk-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.risk {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 12px;
  border-radius: var(--hb-radius-md);
}

.risk--avoid {
  background: var(--hb-warning-soft);
}

.risk--unknown {
  background: var(--hb-neutral-soft);
}

.risk__icon {
  width: 26px;
  height: 26px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-surface);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.risk__tag {
  display: block;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--hb-warning-ink);
}

.risk--unknown .risk__tag {
  color: var(--hb-text-2);
}

.risk__text {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text);
}

.risk-note {
  display: block;
  margin-top: 8px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-3);
}

/* ---------- 建议 ---------- */
.advice-grid {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.advice__label {
  display: block;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--hb-primary-dark);
}

.advice__value {
  display: block;
  margin-top: 3px;
  font-size: 13px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

/* ---------- 成分 ---------- */
.ingredient {
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
}

.ingredient:first-child {
  padding-top: 0;
}

.ingredient:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.ingredient__name {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.ingredient__reason {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

/* ---------- Top3 ---------- */
.top-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.top-item {
  display: flex;
  flex-direction: row;
  gap: 12px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
}

.top-item__rank {
  width: 44px;
  height: 44px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-accent-soft);
  color: var(--hb-gold-ink);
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
  gap: 8px;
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
  text-align: right;
}

/* ---------- 快捷入口横向卡 ---------- */
.shortcut-scroll {
  width: 100%;
  white-space: nowrap;
}

.shortcut-row {
  display: flex;
  flex-direction: row;
  gap: 10px;
  padding-bottom: 2px;
}

.shortcut {
  width: 118px;
  flex-shrink: 0;
  padding: 12px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
  display: flex;
  flex-direction: column;
}

.shortcut__icon {
  width: 34px;
  height: 34px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-primary-soft);
  display: flex;
  align-items: center;
  justify-content: center;
}

.shortcut__label {
  display: block;
  margin-top: 9px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.shortcut__desc {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
  white-space: normal;
}

/* ---------- 说明 ---------- */
.disclaimer {
  padding: 12px 14px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.disclaimer__title {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-text-2);
  margin-bottom: 4px;
}

.disclaimer__text {
  display: block;
  font-size: 11px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

/* ---------- 正式态 ---------- */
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

@media (max-width: 340px) {
  .cover__title {
    font-size: 20px;
  }

  .cover__main {
    gap: 10px;
  }

  .shortcut {
    width: 108px;
  }
}
</style>
