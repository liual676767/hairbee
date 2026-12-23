<script setup lang="ts">
import { computed, ref } from 'vue'
import type { ReportResponse } from '@/types'
import {
  AGENT_LABELS,
  CATEGORY_LABELS,
  DANDRUFF_LABELS,
  DENSITY_LABELS,
  HAIR_TYPE_LABELS,
  QUALITY_LABELS,
  RISK_LABELS,
  SCALP_TYPE_LABELS,
  TIMING_LABELS,
  VISIBILITY_LABELS,
  formatDateTime,
  formatMoney,
  formatTokens,
  labelOf,
} from '@/constants'

const props = defineProps<{
  report: ReportResponse
}>()

const emit = defineEmits<{
  (e: 'export', format: 'md' | 'json'): void
  (e: 'new-analysis'): void
}>()

const showTrace = ref(false)

const content = computed(() => props.report.content)
const plan = computed(() => content.value.plan)
const vision = computed(() => content.value.vision)
const profile = computed(() => content.value.hair_profile)
const rec = computed(() => content.value.recommendations)
const contentBlock = computed(() => content.value.content)
const retrieval = computed(() => content.value.retrieval)
const trace = computed(() => content.value.ai_trace.agents)
const cost = computed(() => content.value.cost)
const isDegraded = computed(() => props.report.status === 'degraded' || content.value.degraded)

const routineSorted = computed(() => [...rec.value.routine].sort((a, b) => a.order - b.order))
const daysSorted = computed(() => (contentBlock.value ? [...contentBlock.value.seven_day_plan].sort((a, b) => a.day - b.day) : []))
const oilinessDots = computed(() => [1, 2, 3, 4, 5])

const riskTone = computed(() => {
  const map: Record<string, string> = { low: 'sage', moderate: 'amber', high: 'danger' }
  return map[profile.value.hair_loss_risk] || 'neutral'
})

const scorePercent = computed(() => Math.round(Math.max(0, Math.min(1, profile.value.confidence)) * 100))
const visionConfidence = computed(() => Math.round(Math.max(0, Math.min(1, vision.value.confidence)) * 100))

const retrievalModeLabel = computed(() =>
  retrieval.value.degraded ? '本地关键词检索（降级）' : 'pgvector 语义检索',
)

const reportBadge = computed(() => (isDegraded.value ? '降级完成 · 核心结果已保留' : '完整报告 · 已保存'))

function sourceLabel(score: number): string {
  if (retrieval.value.mode === 'embedding') return `相似度 ${(score * 100).toFixed(0)}%`
  return `关键词分 ${score.toFixed(2)}`
}

function photoQualityLabel(q: string): string {
  return q === 'good' ? '质量好' : q === 'acceptable' ? '可用' : '质量差'
}

function photoQualityTone(q: string): string {
  return q === 'good' ? 'sage' : q === 'acceptable' ? 'amber' : 'danger'
}

function agentStatusLabel(status: string): string {
  const map: Record<string, string> = { success: '成功', degraded: '已降级', failed: '失败' }
  return map[status] || status
}

function agentStatusTone(status: string): string {
  const map: Record<string, string> = { success: 'sage', degraded: 'blue', failed: 'danger' }
  return map[status] || 'neutral'
}

function traceCost(item: { cost_cny: number }): string {
  return formatMoney(item.cost_cny)
}
</script>

<template>
  <view class="hb-report hb-fade-in">
    <!-- Hero -->
    <view class="hb-card hb-report-hero">
      <view class="hb-hero__deco hb-hero__deco--a" />
      <view class="hb-hero__deco hb-hero__deco--b" />
      <view class="hb-report-hero__top">
        <view class="hb-report-hero__left">
          <text class="hb-eyebrow">Your Hair Report</text>
          <text class="hb-report-hero__title">{{ content.title }}</text>
          <view class="hb-report-hero__meta">
            <text class="hb-report-hero__subject">{{ content.subject.nickname }}</text>
            <text class="hb-dot-sep">·</text>
            <text>生成于 {{ formatDateTime(content.subject.generated_at) }}</text>
            <text class="hb-dot-sep">·</text>
            <text>第 {{ report.version }} 版</text>
          </view>
        </view>
        <view class="hb-report-hero__stamp" :class="{ 'is-degraded': isDegraded }">
          <text class="hb-stamp__big">{{ isDegraded ? '降级完成' : '分析完成' }}</text>
          <text class="hb-stamp__small">HairBee AI Report</text>
        </view>
      </view>

      <view v-if="isDegraded" class="hb-alert hb-alert--warn hb-report-hero__alert">
        <text class="hb-alert__mark">!</text>
        <view class="hb-degrade-list">
          <text class="hb-degrade-list__title">本次报告为降级完成，核心档案与建议仍然真实有效：</text>
          <text v-for="(note, idx) in content.degradation_notes" :key="idx" class="hb-degrade-list__item">· {{ note }}</text>
        </view>
      </view>

      <text class="hb-report-hero__summary">{{ profile.summary }}</text>

      <view class="hb-stat-grid">
        <view class="hb-stat">
          <text class="hb-stat__label">发质类型</text>
          <text class="hb-stat__value">{{ labelOf(HAIR_TYPE_LABELS, profile.hair_type_assessment) }}</text>
        </view>
        <view class="hb-stat">
          <text class="hb-stat__label">头皮类型</text>
          <text class="hb-stat__value">{{ labelOf(SCALP_TYPE_LABELS, profile.scalp_type) }}</text>
        </view>
        <view class="hb-stat">
          <text class="hb-stat__label">出油评分</text>
          <view class="hb-oil">
            <view v-for="n in oilinessDots" :key="n" class="hb-oil__dot" :class="{ 'is-on': n <= profile.oiliness_score }" />
            <text class="hb-stat__value hb-stat__value--sm">{{ profile.oiliness_score }} / 5</text>
          </view>
        </view>
        <view class="hb-stat">
          <text class="hb-stat__label">头屑等级</text>
          <text class="hb-stat__value">{{ labelOf(DANDRUFF_LABELS, profile.dandruff_level) }}</text>
        </view>
        <view class="hb-stat">
          <text class="hb-stat__label">掉发风险</text>
          <view class="hb-stat__pill-row">
            <text class="hb-pill" :class="`hb-pill--${riskTone}`">{{ labelOf(RISK_LABELS, profile.hair_loss_risk) }}</text>
          </view>
        </view>
        <view class="hb-stat">
          <text class="hb-stat__label">发丝状态</text>
          <text class="hb-stat__value">{{ labelOf(QUALITY_LABELS, profile.hair_quality) }}</text>
        </view>
        <view class="hb-stat">
          <text class="hb-stat__label">档案置信度</text>
          <view class="hb-confidence">
            <view class="hb-confidence__bar"><view class="hb-confidence__fill" :style="{ width: scorePercent + '%' }" /></view>
            <text class="hb-stat__value hb-stat__value--sm">{{ scorePercent }}%</text>
          </view>
        </view>
        <view class="hb-stat">
          <text class="hb-stat__label">专业评估建议</text>
          <view class="hb-stat__pill-row">
            <text class="hb-pill" :class="profile.professional_advice_needed ? 'hb-pill--danger' : 'hb-pill--sage'">
              {{ profile.professional_advice_needed ? '建议咨询医生 / 皮肤科' : '暂未发现升级信号' }}
            </text>
          </view>
        </view>
      </view>

      <view class="hb-report-hero__actions">
        <view class="hb-btn hb-btn--primary" @click="emit('export', 'md')">导出 Markdown 报告</view>
        <view class="hb-btn hb-btn--ghost" @click="emit('export', 'json')">导出 JSON</view>
        <view class="hb-btn hb-btn--ghost" @click="emit('new-analysis')">再测一次</view>
        <text class="hb-report-hero__saved">报告已保存至服务端数据库，可随时重新读取</text>
      </view>
    </view>

    <!-- 评估重点 & 发现 -->
    <view class="hb-report-grid hb-mt-20">
      <view class="hb-card hb-section">
        <text class="hb-eyebrow">Key Findings</text>
        <text class="hb-h3 hb-mt-8">发质档案关键发现</text>
        <view class="hb-finding-list">
          <view v-for="(item, idx) in profile.key_findings" :key="idx" class="hb-finding">
            <text class="hb-finding__idx">{{ String(idx + 1).padStart(2, '0') }}</text>
            <text class="hb-finding__text">{{ item }}</text>
          </view>
        </view>
        <view class="hb-subblock">
          <text class="hb-subblock__title">可能的影响因素</text>
          <view class="hb-tag-wrap">
            <text v-for="(item, idx) in profile.contributing_factors" :key="idx" class="hb-soft-tag">{{ item }}</text>
          </view>
        </view>
        <view v-if="profile.information_gaps.length" class="hb-subblock">
          <text class="hb-subblock__title">仍在了解的信息</text>
          <view class="hb-tag-wrap">
            <text v-for="(item, idx) in profile.information_gaps" :key="idx" class="hb-soft-tag hb-soft-tag--dash">{{ item }}</text>
          </view>
        </view>
      </view>

      <view class="hb-card hb-section">
        <text class="hb-eyebrow">This Session</text>
        <text class="hb-h3 hb-mt-8">本次分析的优先关注</text>
        <view class="hb-priority-list">
          <view v-for="(item, idx) in plan.priority_focus" :key="idx" class="hb-priority">
            <text class="hb-priority__num">{{ idx + 1 }}</text>
            <text class="hb-priority__text">{{ item }}</text>
          </view>
        </view>
        <view v-if="plan.risk_alerts.length" class="hb-alert hb-alert--danger hb-mt-16">
          <text class="hb-alert__mark">!</text>
          <view class="hb-risk-list">
            <text v-for="(alert, idx) in plan.risk_alerts" :key="idx">· {{ alert }}</text>
          </view>
        </view>
        <view class="hb-subblock">
          <text class="hb-subblock__title">协同安全边界</text>
          <view class="hb-tag-wrap">
            <text v-for="(item, idx) in plan.safety_notes" :key="idx" class="hb-soft-tag">{{ item }}</text>
          </view>
        </view>
      </view>
    </view>

    <!-- 拍照观察 -->
    <view class="hb-card hb-section hb-mt-20">
      <view class="hb-section-head">
        <view>
          <text class="hb-eyebrow">Vision Notes</text>
          <text class="hb-h3 hb-mt-8">照片里看见了什么</text>
        </view>
        <view class="hb-head-badges">
          <text class="hb-pill" :class="vision.overall_usable ? 'hb-pill--sage' : 'hb-pill--amber'">
            {{ vision.overall_usable ? '照片整体可用' : '照片可用性有限' }}
          </text>
          <text class="hb-pill hb-pill--neutral">视觉置信度 {{ visionConfidence }}%</text>
        </view>
      </view>
      <view class="hb-vision-layout">
        <view class="hb-vision-main">
          <view class="hb-vision-facts">
            <view class="hb-vfact">
              <text class="hb-vfact__label">头皮可见度</text>
              <text class="hb-vfact__value">{{ labelOf(VISIBILITY_LABELS, vision.scalp_visibility) }}</text>
            </view>
            <view class="hb-vfact">
              <text class="hb-vfact__label">发量观感</text>
              <text class="hb-vfact__value">{{ labelOf(DENSITY_LABELS, vision.hair_density_appearance) }}</text>
            </view>
            <view class="hb-vfact hb-vfact--wide">
              <text class="hb-vfact__label">发际线观感</text>
              <text class="hb-vfact__value hb-vfact__value--text">{{ vision.hairline_appearance }}</text>
            </view>
          </view>
          <view class="hb-vision-cols">
            <view>
              <text class="hb-subblock__title">头皮观察</text>
              <view class="hb-bullet-list">
                <text v-for="(item, idx) in vision.scalp_notes" :key="idx" class="hb-bullet-item">· {{ item }}</text>
              </view>
            </view>
            <view>
              <text class="hb-subblock__title">发丝观察</text>
              <view class="hb-bullet-list">
                <text v-for="(item, idx) in vision.hair_shaft_notes" :key="idx" class="hb-bullet-item">· {{ item }}</text>
              </view>
            </view>
          </view>
          <view class="hb-subblock">
            <text class="hb-subblock__title">综合视觉信号</text>
            <view class="hb-tag-wrap">
              <text v-for="(item, idx) in vision.visual_signals" :key="idx" class="hb-soft-tag">{{ item }}</text>
            </view>
          </view>
        </view>
        <view class="hb-vision-side">
          <text class="hb-subblock__title">逐张照片记录</text>
          <view v-for="(p, idx) in vision.photos" :key="p.photo_id" class="hb-vphoto">
            <view class="hb-vphoto__head">
              <text class="hb-vphoto__title">照片 {{ idx + 1 }} · {{ p.photo_id.slice(0, 8) }}</text>
              <text class="hb-pill" :class="`hb-pill--${photoQualityTone(p.quality)}`">
                {{ p.usable ? photoQualityLabel(p.quality) : '不可用' }}
              </text>
            </view>
            <text v-for="(ob, oi) in p.observations" :key="oi" class="hb-vphoto__ob">· {{ ob }}</text>
            <text v-if="!p.view_matches" class="hb-vphoto__warn">照片角度与标注不一致，已降低参考权重。</text>
          </view>
          <view class="hb-vision-limit">
            <text class="hb-vision-limit__title">观察局限</text>
            <text v-for="(item, idx) in vision.limitations" :key="idx" class="hb-vision-limit__item">· {{ item }}</text>
          </view>
        </view>
      </view>
    </view>

    <!-- 护理建议 -->
    <view class="hb-card hb-section hb-mt-20">
      <text class="hb-eyebrow">Care Plan</text>
      <text class="hb-h3 hb-mt-8">你的日常护理方案</text>
      <text class="hb-report-lead">{{ rec.strategy_summary }}</text>

      <view class="hb-subblock hb-mt-20">
        <text class="hb-subblock__title">护理流程</text>
        <view class="hb-routine-grid">
          <view v-for="step in routineSorted" :key="step.order" class="hb-routine-card">
            <view class="hb-routine-card__head">
              <text class="hb-routine-card__order">{{ String(step.order).padStart(2, '0') }}</text>
              <view class="hb-routine-card__titles">
                <text class="hb-routine-card__title">{{ step.title }}</text>
                <view class="hb-routine-card__tags">
                  <text class="hb-pill hb-pill--honey">{{ labelOf(TIMING_LABELS, step.timing) }}</text>
                  <text class="hb-pill hb-pill--neutral">{{ labelOf(CATEGORY_LABELS, step.category) }}</text>
                  <text class="hb-routine-card__freq">{{ step.frequency }}</text>
                </view>
              </view>
            </view>
            <view class="hb-steps-list">
              <text v-for="(how, hi) in step.how_to" :key="hi" class="hb-step-line">
                <text class="hb-step-line__dot" />{{ how }}
              </text>
            </view>
            <view v-if="step.cautions.length" class="hb-caution-box">
              <text v-for="(c, ci) in step.cautions" :key="ci" class="hb-caution-line">注意：{{ c }}</text>
            </view>
          </view>
        </view>
      </view>

      <view class="hb-subblock hb-mt-20">
        <text class="hb-subblock__title">成分选择方向</text>
        <view class="hb-ingredient-grid">
          <view v-for="(item, idx) in rec.ingredient_guidance" :key="idx" class="hb-ingredient-card">
            <text class="hb-ingredient-card__goal">{{ item.goal }}</text>
            <view class="hb-ingredient-card__row">
              <text class="hb-ingredient-card__key hb-ingredient-card__key--good">可以关注</text>
              <view class="hb-tag-wrap">
                <text v-for="(t, ti) in item.look_for" :key="ti" class="hb-soft-tag hb-soft-tag--sage">{{ t }}</text>
              </view>
            </view>
            <view v-if="item.avoid_or_limit.length" class="hb-ingredient-card__row">
              <text class="hb-ingredient-card__key hb-ingredient-card__key--limit">避免 / 限制</text>
              <view class="hb-tag-wrap">
                <text v-for="(t, ti) in item.avoid_or_limit" :key="ti" class="hb-soft-tag hb-soft-tag--clay">{{ t }}</text>
              </view>
            </view>
            <text class="hb-ingredient-card__note">{{ item.note }}</text>
          </view>
        </view>
      </view>

      <view class="hb-care-cols hb-mt-20">
        <view class="hb-care-col">
          <text class="hb-subblock__title">生活习惯</text>
          <view class="hb-bullet-list">
            <text v-for="(item, idx) in rec.lifestyle_habits" :key="idx" class="hb-bullet-item">· {{ item }}</text>
          </view>
        </view>
        <view class="hb-care-col">
          <text class="hb-subblock__title">这些做法建议避开</text>
          <view class="hb-bullet-list">
            <text v-for="(item, idx) in rec.avoid_list" :key="idx" class="hb-bullet-item hb-bullet-item--avoid">· {{ item }}</text>
          </view>
        </view>
      </view>

      <view class="hb-escalation">
        <view class="hb-escalation__icon">!</view>
        <view class="hb-escalation__body">
          <text class="hb-escalation__title">什么时候需要专业帮助</text>
          <text v-for="(item, idx) in rec.professional_escalation" :key="idx" class="hb-escalation__item">· {{ item }}</text>
        </view>
      </view>
    </view>

    <!-- 7 日养护 -->
    <view class="hb-card hb-section hb-mt-20">
      <text class="hb-eyebrow">7-Day Ritual · 7 日养护</text>
      <template v-if="contentBlock">
        <text class="hb-h2 hb-mt-8">{{ contentBlock.headline }}</text>
        <text class="hb-report-lead">{{ contentBlock.intro }}</text>
        <view class="hb-day-list">
          <view v-for="day in daysSorted" :key="day.day" class="hb-day-card">
            <view class="hb-day-card__left">
              <text class="hb-day-card__label">DAY</text>
              <text class="hb-day-card__num">{{ day.day }}</text>
            </view>
            <view class="hb-day-card__body">
              <text class="hb-day-card__theme">{{ day.theme }}</text>
              <view class="hb-steps-list">
                <text v-for="(act, ai) in day.actions" :key="ai" class="hb-step-line">
                  <text class="hb-step-line__dot" />{{ act }}
                </text>
              </view>
              <text class="hb-day-card__reminder">{{ day.reminder }}</text>
            </view>
          </view>
        </view>

        <view class="hb-care-cols hb-mt-20">
          <view class="hb-care-col">
            <text class="hb-subblock__title">常见误区澄清</text>
            <view v-for="(item, idx) in contentBlock.myth_busters" :key="idx" class="hb-myth-card">
              <text class="hb-myth-card__myth">误区：{{ item.myth }}</text>
              <text class="hb-myth-card__truth">事实：{{ item.truth }}</text>
            </view>
          </view>
          <view class="hb-care-col">
            <text class="hb-subblock__title">可以截图保存的要点</text>
            <view class="hb-takeaway-list">
              <view v-for="(item, idx) in contentBlock.key_takeaways" :key="idx" class="hb-takeaway">
                <text class="hb-takeaway__num">{{ idx + 1 }}</text>
                <text class="hb-takeaway__text">{{ item }}</text>
              </view>
            </view>
            <view class="hb-share-card">
              <text class="hb-share-card__label">分享 / 收藏文案</text>
              <text class="hb-share-card__text">{{ contentBlock.share_caption }}</text>
            </view>
          </view>
        </view>
      </template>
      <view v-else class="hb-alert hb-alert--warn hb-mt-16">
        <text class="hb-alert__mark">!</text>
        <text>本次未能生成 7 日养护内容（ContentAgent 调用失败），但核心发质档案与护理建议已正常保存。你可以稍后重试，或先按上方护理方案执行。</text>
      </view>
    </view>

    <!-- 依据与可追溯 -->
    <view class="hb-card hb-section hb-mt-20">
      <view class="hb-section-head">
        <view>
          <text class="hb-eyebrow">Evidence &amp; Trace</text>
          <text class="hb-h3 hb-mt-8">依据、AI 协同记录与费用</text>
        </view>
        <view class="hb-head-badges">
          <text class="hb-pill" :class="retrieval.degraded ? 'hb-pill--amber' : 'hb-pill--sage'">{{ retrievalModeLabel }}</text>
          <text class="hb-pill hb-pill--neutral">{{ cost.calls }} 次模型调用 · {{ formatTokens(cost.total_tokens) }} tokens</text>
          <text class="hb-pill hb-pill--honey">{{ formatMoney(cost.cny) }}</text>
        </view>
      </view>

      <view class="hb-evidence-grid">
        <view>
          <text class="hb-subblock__title">本次参考的护理知识</text>
          <view class="hb-source-list">
            <view v-for="(s, idx) in retrieval.sources" :key="s.id" class="hb-source">
              <view class="hb-source__main">
                <text class="hb-source__idx">{{ String(idx + 1).padStart(2, '0') }}</text>
                <view>
                  <text class="hb-source__title">{{ s.title }}</text>
                  <text class="hb-source__id">{{ s.id }}</text>
                </view>
              </view>
              <text class="hb-source__score">{{ sourceLabel(s.score) }}</text>
            </view>
          </view>
          <view v-if="retrieval.degraded" class="hb-alert hb-alert--warn hb-mt-12">
            <text class="hb-alert__mark">!</text>
            <text>Embedding 检索不可用，以上条目由本地关键词匹配产生，报告中已如实标注降级原因：{{ retrieval.fallback_reason }}</text>
          </view>
          <view class="hb-cost-box">
            <view class="hb-cost-box__row">
              <text class="hb-cost-box__label">模型调用</text>
              <text class="hb-cost-box__value">{{ cost.calls }} 次</text>
            </view>
            <view class="hb-cost-box__row">
              <text class="hb-cost-box__label">Token 合计</text>
              <text class="hb-cost-box__value">{{ formatTokens(cost.total_tokens) }}</text>
            </view>
            <view class="hb-cost-box__row">
              <text class="hb-cost-box__label">本次费用估算</text>
              <text class="hb-cost-box__value">{{ formatMoney(cost.cny) }}</text>
            </view>
            <text class="hb-cost-box__note">
              {{ cost.all_calls_priced ? '费用按服务端配置的模型单价估算，请以厂商账单为准。' : '部分模型未配置单价，对应调用费用记为 0；Token 用量仍按服务端返回统计。' }}
            </text>
          </view>
        </view>

        <view>
          <text class="hb-subblock__title">五个智能体的协同轨迹</text>
          <view class="hb-trace-list">
            <view v-for="item in trace" :key="item.agent" class="hb-trace-item">
              <view class="hb-trace-item__head">
                <text class="hb-trace-item__agent">{{ AGENT_LABELS[item.agent] || item.agent }}</text>
                <text class="hb-pill" :class="`hb-pill--${agentStatusTone(item.status)}`">{{ agentStatusLabel(item.status) }}</text>
              </view>
              <text class="hb-trace-item__code">{{ item.agent }}</text>
              <view class="hb-trace-item__meta">
                <text>模型 {{ item.model || '—' }}</text>
                <text>耗时 {{ item.latency_ms }} ms</text>
                <text>tokens {{ formatTokens(item.total_tokens) }}</text>
                <text>费用 {{ traceCost(item) }}</text>
                <text v-if="item.repairs">结构修复 {{ item.repairs }} 次</text>
                <text v-if="item.fallback">已切换备用模型</text>
              </view>
              <text v-if="item.error_message" class="hb-trace-item__error">{{ item.error_code }}：{{ item.error_message }}</text>
            </view>
          </view>
          <view class="hb-btn hb-btn--ghost hb-btn--sm hb-mt-12" @click="showTrace = !showTrace">
            {{ showTrace ? '收起技术明细' : '查看模型与降级说明' }}
          </view>
          <view v-if="showTrace" class="hb-trace-detail hb-fade-in">
            <text class="hb-trace-detail__line">· 所有智能体均通过统一 AI Gateway 调用真实模型；未配置的模型不会生成替代结果。</text>
            <text class="hb-trace-detail__line">· 每次模型 HTTP 尝试（含重试、超时、失败）都写入服务端调用日志，并带 request_id 便于排查。</text>
            <text class="hb-trace-detail__line">· 视觉观察只描述可见外观，不做疾病诊断；健康问题请以医生面诊为准。</text>
            <text class="hb-trace-detail__line">· 知识检索模式：{{ retrieval.mode }}；检索降级：{{ retrieval.degraded ? '是' : '否' }}。</text>
          </view>
        </view>
      </view>
    </view>

    <!-- 免责声明 -->
    <view class="hb-disclaimer">
      <text class="hb-disclaimer__title">免责声明</text>
      <text class="hb-disclaimer__text">{{ content.disclaimer }}</text>
    </view>
  </view>
</template>

<style scoped>
.hb-report-hero {
  position: relative;
  overflow: hidden;
  padding: 34px 36px 30px;
  background:
    radial-gradient(circle at 88% 8%, rgba(217, 154, 61, 0.22), transparent 34%),
    linear-gradient(160deg, #fffdf8 0%, #fdf6ea 70%, #f8ecd9 100%);
}
.hb-hero__deco { position: absolute; border-radius: 50%; pointer-events: none; }
.hb-hero__deco--a { width: 220px; height: 220px; right: -90px; top: -100px; border: 1px solid rgba(180, 116, 32, 0.18); }
.hb-hero__deco--b { width: 150px; height: 150px; right: -30px; top: -40px; border: 1px dashed rgba(180, 116, 32, 0.2); }
.hb-report-hero__top { position: relative; display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; }
.hb-report-hero__left { display: flex; flex-direction: column; align-items: flex-start; min-width: 0; }
.hb-report-hero__title { font-family: var(--hb-font-serif); font-size: 34px; font-weight: 700; line-height: 1.3; color: var(--hb-ink); margin-top: 10px; }
.hb-report-hero__meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-top: 10px; font-size: 12.5px; color: var(--hb-muted); }
.hb-report-hero__subject { font-weight: 700; color: var(--hb-ink-soft); }
.hb-dot-sep { opacity: 0.5; }
.hb-report-hero__stamp {
  flex-shrink: 0;
  width: 118px;
  height: 118px;
  border-radius: 50%;
  border: 1.5px solid rgba(180, 116, 32, 0.45);
  background: rgba(255, 250, 242, 0.72);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  transform: rotate(5deg);
  box-shadow: 0 10px 24px rgba(120, 76, 24, 0.08);
}
.hb-report-hero__stamp.is-degraded { border-color: rgba(154, 100, 24, 0.55); background: #fff8ea; }
.hb-stamp__big { font-family: var(--hb-font-serif); font-size: 17px; font-weight: 700; color: #8b5617; letter-spacing: 0.04em; }
.hb-stamp__small { font-size: 8.5px; letter-spacing: 0.12em; color: #a17f51; text-transform: uppercase; }
.hb-report-hero__alert { position: relative; margin-top: 18px; }
.hb-degrade-list { display: flex; flex-direction: column; gap: 4px; }
.hb-degrade-list__title { font-weight: 800; }
.hb-degrade-list__item { line-height: 1.65; }
.hb-report-hero__summary { position: relative; display: block; margin-top: 18px; font-size: 15.5px; line-height: 1.85; color: var(--hb-ink-soft); max-width: 900px; }

.hb-stat-grid { position: relative; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-top: 22px; }
.hb-stat { background: rgba(255, 255, 255, 0.64); border: 1px solid var(--hb-line); border-radius: 16px; padding: 13px 14px; display: flex; flex-direction: column; gap: 6px; min-height: 82px; }
.hb-stat__label { font-size: 11.5px; color: var(--hb-muted); letter-spacing: 0.04em; }
.hb-stat__value { font-size: 16px; font-weight: 800; color: var(--hb-ink); line-height: 1.35; }
.hb-stat__value--sm { font-size: 13px; }
.hb-stat__pill-row { display: flex; align-items: center; min-height: 26px; }
.hb-oil { display: flex; align-items: center; gap: 5px; min-height: 26px; flex-wrap: wrap; }
.hb-oil__dot { width: 9px; height: 9px; border-radius: 50%; background: rgba(74, 52, 30, 0.14); }
.hb-oil__dot.is-on { background: linear-gradient(140deg, #d69038, #b4552f); }
.hb-oil .hb-stat__value { margin-left: 4px; }
.hb-confidence { display: flex; align-items: center; gap: 9px; min-height: 26px; }
.hb-confidence__bar { flex: 1; height: 7px; border-radius: 999px; background: rgba(74, 52, 30, 0.1); overflow: hidden; min-width: 50px; }
.hb-confidence__fill { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #e2ae5d, #b97924); }

.hb-report-hero__actions { position: relative; display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-top: 24px; }
.hb-report-hero__saved { font-size: 12px; color: var(--hb-muted); margin-left: 4px; }

.hb-report-grid { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 20px; }
.hb-finding-list { display: flex; flex-direction: column; gap: 11px; margin-top: 10px; }
.hb-finding { display: flex; gap: 11px; align-items: flex-start; }
.hb-finding__idx { font-family: var(--hb-font-serif); font-size: 14px; font-weight: 700; color: var(--hb-honey-deep); line-height: 1.7; flex-shrink: 0; }
.hb-finding__text { font-size: 14.5px; line-height: 1.75; color: var(--hb-ink-soft); }
.hb-subblock { margin-top: 18px; }
.hb-subblock__title { display: block; font-size: 13px; font-weight: 800; color: var(--hb-ink); letter-spacing: 0.03em; margin-bottom: 9px; }
.hb-tag-wrap { display: flex; flex-wrap: wrap; gap: 7px; }
.hb-soft-tag { display: inline-block; padding: 6px 11px; border-radius: 10px; background: rgba(74, 52, 30, 0.055); color: var(--hb-ink-soft); font-size: 12.5px; line-height: 1.55; }
.hb-soft-tag--dash { background: transparent; border: 1px dashed var(--hb-line-strong); color: var(--hb-muted); }
.hb-soft-tag--sage { background: var(--hb-sage-soft); color: #3f5a46; }
.hb-soft-tag--clay { background: var(--hb-clay-soft); color: #8c3e20; }
.hb-priority-list { display: flex; flex-direction: column; gap: 9px; margin-top: 10px; }
.hb-priority { display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px; border-radius: 13px; background: rgba(255, 255, 255, 0.6); border: 1px solid var(--hb-line); }
.hb-priority__num { width: 22px; height: 22px; border-radius: 50%; background: var(--hb-honey-soft); color: #875314; font-size: 12px; font-weight: 800; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 1px; }
.hb-priority__text { font-size: 13.5px; line-height: 1.65; color: var(--hb-ink-soft); }
.hb-risk-list { display: flex; flex-direction: column; gap: 3px; line-height: 1.65; }

.hb-section-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-bottom: 18px; }
.hb-section-head > view:first-child { display: flex; flex-direction: column; align-items: flex-start; }
.hb-head-badges { display: flex; flex-wrap: wrap; gap: 7px; justify-content: flex-end; }

.hb-vision-layout { display: grid; grid-template-columns: 1.25fr 0.75fr; gap: 22px; }
.hb-vision-facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.hb-vfact { background: rgba(255, 255, 255, 0.6); border: 1px solid var(--hb-line); border-radius: 14px; padding: 11px 13px; display: flex; flex-direction: column; gap: 4px; }
.hb-vfact--wide { grid-column: 1 / -1; }
.hb-vfact__label { font-size: 11.5px; color: var(--hb-muted); }
.hb-vfact__value { font-size: 15px; font-weight: 800; color: var(--hb-ink); }
.hb-vfact__value--text { font-size: 13.5px; font-weight: 600; line-height: 1.7; color: var(--hb-ink-soft); }
.hb-vision-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 18px; }
.hb-bullet-list { display: flex; flex-direction: column; gap: 6px; }
.hb-bullet-item { font-size: 13px; line-height: 1.7; color: var(--hb-ink-soft); }
.hb-bullet-item--avoid { color: #7b4030; }
.hb-vision-side { border-left: 1px dashed var(--hb-line); padding-left: 22px; }
.hb-vphoto { padding: 11px 12px; border-radius: 13px; background: rgba(255, 255, 255, 0.58); border: 1px solid var(--hb-line); margin-bottom: 9px; }
.hb-vphoto__head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 5px; }
.hb-vphoto__title { font-family: 'SFMono-Regular', Consolas, monospace; font-size: 11px; color: var(--hb-muted); }
.hb-vphoto__ob { display: block; font-size: 12.5px; line-height: 1.65; color: var(--hb-ink-soft); margin-top: 3px; }
.hb-vphoto__warn { display: block; margin-top: 5px; font-size: 11.5px; color: var(--hb-danger); }
.hb-vision-limit { margin-top: 12px; padding: 12px 13px; border-radius: 13px; background: rgba(74, 52, 30, 0.04); }
.hb-vision-limit__title { display: block; font-size: 12px; font-weight: 800; color: var(--hb-muted); margin-bottom: 5px; }
.hb-vision-limit__item { display: block; font-size: 12px; line-height: 1.65; color: var(--hb-muted); }

.hb-report-lead { display: block; font-size: 14.5px; line-height: 1.85; color: var(--hb-ink-soft); max-width: 920px; margin-top: 4px; }
.hb-routine-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.hb-routine-card { border: 1px solid var(--hb-line); border-radius: 18px; padding: 16px 17px; background: rgba(255, 255, 255, 0.6); }
.hb-routine-card__head { display: flex; gap: 10px; align-items: flex-start; }
.hb-routine-card__order { font-family: var(--hb-font-serif); font-size: 22px; font-weight: 700; color: var(--hb-honey-deep); line-height: 1.2; flex-shrink: 0; }
.hb-routine-card__titles { min-width: 0; }
.hb-routine-card__title { display: block; font-size: 15px; font-weight: 800; color: var(--hb-ink); line-height: 1.45; }
.hb-routine-card__tags { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 6px; }
.hb-routine-card__tags .hb-pill { padding: 3px 8px; font-size: 10.5px; }
.hb-routine-card__freq { font-size: 11.5px; color: var(--hb-muted); }
.hb-steps-list { display: flex; flex-direction: column; gap: 6px; margin-top: 11px; }
.hb-step-line { font-size: 13px; line-height: 1.7; color: var(--hb-ink-soft); display: flex; gap: 7px; align-items: flex-start; }
.hb-step-line__dot { width: 5px; height: 5px; border-radius: 50%; background: var(--hb-honey); flex-shrink: 0; margin-top: 8px; }
.hb-caution-box { margin-top: 10px; padding: 8px 10px; border-radius: 10px; background: var(--hb-amber-soft); }
.hb-caution-line { display: block; font-size: 12px; line-height: 1.65; color: #6d4711; }

.hb-ingredient-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.hb-ingredient-card { border: 1px solid var(--hb-line); border-radius: 18px; padding: 15px 16px; background: rgba(255, 255, 255, 0.55); }
.hb-ingredient-card__goal { display: block; font-family: var(--hb-font-serif); font-size: 17px; font-weight: 700; color: var(--hb-ink); margin-bottom: 9px; }
.hb-ingredient-card__row { display: flex; gap: 9px; margin-top: 7px; align-items: flex-start; }
.hb-ingredient-card__key { font-size: 11.5px; font-weight: 800; line-height: 1.9; white-space: nowrap; flex-shrink: 0; }
.hb-ingredient-card__key--good { color: #3f5a46; }
.hb-ingredient-card__key--limit { color: #8c3e20; }
.hb-ingredient-card__note { display: block; font-size: 12.5px; line-height: 1.7; color: var(--hb-muted); margin-top: 9px; padding-top: 9px; border-top: 1px dashed var(--hb-line); }

.hb-care-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }
.hb-escalation { display: flex; gap: 12px; margin-top: 20px; padding: 16px 17px; border-radius: 18px; background: #fbf0e4; border: 1px solid rgba(180, 85, 47, 0.2); }
.hb-escalation__icon { width: 28px; height: 28px; border-radius: 10px; background: var(--hb-clay-soft); color: #8c3e20; font-weight: 800; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.hb-escalation__body { display: flex; flex-direction: column; gap: 4px; }
.hb-escalation__title { font-size: 13.5px; font-weight: 800; color: #7a371c; margin-bottom: 2px; }
.hb-escalation__item { font-size: 13px; line-height: 1.7; color: #6f3a22; }

.hb-day-list { display: flex; flex-direction: column; gap: 10px; margin-top: 20px; }
.hb-day-card { display: flex; gap: 16px; padding: 15px 17px; border-radius: 18px; border: 1px solid var(--hb-line); background: rgba(255, 255, 255, 0.58); }
.hb-day-card__left { width: 54px; flex-shrink: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; border-right: 1px dashed var(--hb-line); padding-right: 14px; }
.hb-day-card__label { font-size: 9px; letter-spacing: 0.14em; color: var(--hb-muted); font-weight: 700; }
.hb-day-card__num { font-family: var(--hb-font-serif); font-size: 34px; font-weight: 700; color: var(--hb-honey-deep); line-height: 1.1; }
.hb-day-card__body { flex: 1; min-width: 0; }
.hb-day-card__theme { display: block; font-size: 15px; font-weight: 800; color: var(--hb-ink); line-height: 1.45; }
.hb-day-card__reminder { display: inline-block; margin-top: 9px; padding: 5px 10px; border-radius: 9px; background: var(--hb-honey-soft); color: #7a4a11; font-size: 12px; line-height: 1.55; }
.hb-myth-card { padding: 12px 13px; border-radius: 14px; background: rgba(255, 255, 255, 0.58); border: 1px solid var(--hb-line); margin-bottom: 9px; }
.hb-myth-card__myth { display: block; font-size: 13px; font-weight: 800; color: #8c3e20; line-height: 1.65; }
.hb-myth-card__truth { display: block; margin-top: 4px; font-size: 12.8px; line-height: 1.7; color: var(--hb-ink-soft); }
.hb-takeaway-list { display: flex; flex-direction: column; gap: 8px; }
.hb-takeaway { display: flex; gap: 9px; align-items: flex-start; }
.hb-takeaway__num { width: 21px; height: 21px; border-radius: 50%; background: var(--hb-sage-soft); color: #3f5a46; font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 2px; }
.hb-takeaway__text { font-size: 13px; line-height: 1.7; color: var(--hb-ink-soft); }
.hb-share-card { margin-top: 14px; padding: 14px 16px; border-radius: 16px; background: linear-gradient(140deg, #fdf1dc, #f8e4c5); border: 1px solid rgba(180, 116, 32, 0.2); }
.hb-share-card__label { display: block; font-size: 11px; font-weight: 800; letter-spacing: 0.08em; color: #8b5617; margin-bottom: 5px; }
.hb-share-card__text { font-size: 13px; line-height: 1.75; color: #5b3a16; }

.hb-evidence-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 26px; }
.hb-source-list { display: flex; flex-direction: column; gap: 8px; }
.hb-source { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 12px; border-radius: 13px; background: rgba(255, 255, 255, 0.58); border: 1px solid var(--hb-line); }
.hb-source__main { display: flex; align-items: center; gap: 10px; min-width: 0; }
.hb-source__idx { font-family: var(--hb-font-serif); font-size: 15px; font-weight: 700; color: var(--hb-honey-deep); }
.hb-source__title { display: block; font-size: 13.5px; font-weight: 700; color: var(--hb-ink); line-height: 1.4; }
.hb-source__id { display: block; font-family: 'SFMono-Regular', Consolas, monospace; font-size: 10.5px; color: var(--hb-muted); margin-top: 2px; }
.hb-source__score { font-size: 11.5px; font-weight: 700; color: var(--hb-muted); white-space: nowrap; }
.hb-cost-box { margin-top: 14px; padding: 14px 16px; border-radius: 16px; background: rgba(74, 52, 30, 0.045); }
.hb-cost-box__row { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 4px 0; }
.hb-cost-box__label { font-size: 12.5px; color: var(--hb-muted); }
.hb-cost-box__value { font-size: 13.5px; font-weight: 800; color: var(--hb-ink); }
.hb-cost-box__note { display: block; margin-top: 7px; font-size: 11px; line-height: 1.65; color: var(--hb-muted); }

.hb-trace-list { display: flex; flex-direction: column; gap: 9px; }
.hb-trace-item { padding: 11px 13px; border-radius: 14px; background: rgba(255, 255, 255, 0.58); border: 1px solid var(--hb-line); }
.hb-trace-item__head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.hb-trace-item__agent { font-size: 13.5px; font-weight: 800; color: var(--hb-ink); }
.hb-trace-item__code { display: block; font-family: 'SFMono-Regular', Consolas, monospace; font-size: 10.5px; color: var(--hb-muted); margin-top: 1px; }
.hb-trace-item__meta { display: flex; flex-wrap: wrap; gap: 5px 12px; margin-top: 7px; font-size: 11.5px; color: var(--hb-ink-soft); }
.hb-trace-item__error { display: block; margin-top: 6px; font-size: 11.5px; line-height: 1.6; color: var(--hb-danger); }
.hb-trace-detail { margin-top: 12px; padding: 13px 15px; border-radius: 14px; background: rgba(74, 52, 30, 0.045); }
.hb-trace-detail__line { display: block; font-size: 12px; line-height: 1.75; color: var(--hb-muted); }

.hb-disclaimer { margin-top: 22px; padding: 18px 22px; border-top: 1px solid var(--hb-line); }
.hb-disclaimer__title { display: block; font-size: 12px; font-weight: 800; letter-spacing: 0.08em; color: var(--hb-muted); margin-bottom: 5px; }
.hb-disclaimer__text { display: block; font-size: 12px; line-height: 1.75; color: var(--hb-muted); max-width: 960px; }

@media (max-width: 960px) {
  .hb-stat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hb-vision-layout { grid-template-columns: 1fr; }
  .hb-vision-side { border-left: none; border-top: 1px dashed var(--hb-line); padding-left: 0; padding-top: 18px; }
  .hb-evidence-grid { grid-template-columns: 1fr; }
}
@media (max-width: 760px) {
  .hb-report-hero { padding: 24px 18px 22px; }
  .hb-report-hero__title { font-size: 26px; }
  .hb-report-hero__stamp { width: 86px; height: 86px; }
  .hb-stamp__big { font-size: 13px; }
  .hb-stamp__small { font-size: 7px; }
  .hb-stat-grid { grid-template-columns: 1fr 1fr; gap: 9px; }
  .hb-report-grid, .hb-care-cols, .hb-routine-grid, .hb-ingredient-grid { grid-template-columns: 1fr; }
  .hb-vision-cols { grid-template-columns: 1fr; }
  .hb-section-head { flex-direction: column; }
  .hb-head-badges { justify-content: flex-start; }
  .hb-day-card { gap: 11px; padding: 13px 12px; }
  .hb-day-card__left { width: 40px; padding-right: 10px; }
  .hb-day-card__num { font-size: 27px; }
  .hb-report-hero__actions .hb-btn { flex: 1; min-width: 130px; }
  .hb-report-hero__saved { flex-basis: 100%; margin-left: 0; }
}
</style>
