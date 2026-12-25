<script setup lang="ts">
/**
 * 发质问卷（9 步）
 *
 * 设计依据 PAGE_AUDIT.md §2.7 + DESIGN_BASELINE §6：
 *  1. 步骤指示器：9 步可点击回跳，已答 / 当前 / 未答三态；
 *  2. 选项卡片选中态：border 1.5px solid #EF627D + bg #FDECEF + 右侧 check；
 *  3. 保留草稿持久化、上一步、多选上限 4；
 *  4. 提交保持诚实：草稿已保存，AI 分析任务尚未接入，不改文案为「正在分析」。
 *  字段未做「字段对齐」，仍为本地草稿（见 PAGE_AUDIT §2.7 第 1 条硬阻塞）。
 */
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbTag from '@/components/HbTag.vue'
import { useDetectStore } from '@/stores/detect'
import { useAppStore } from '@/stores/app'
import { FRAGRANCE_OPTIONS, QUESTIONS, QUESTIONNAIRE_VERSION, type QuestionDef } from '@/constants/questionnaire'
import { goTab } from '@/router/navigation'
import { formatDateTime } from '@/utils/format'

const detectStore = useDetectStore()
const appStore = useAppStore()

const step = ref(0)
const totalSteps = QUESTIONS.length + 1
const restored = ref(false)

onShow(() => {
  detectStore.loadDraft()
  if (detectStore.updatedAt) restored.value = true
})

const isExtraStep = computed(() => step.value === QUESTIONS.length)
const question = computed(() => (isExtraStep.value ? null : QUESTIONS[step.value]))
const progress = computed(() => Math.round(((step.value + 1) / totalSteps) * 100))

/** 步骤三态：current / answered / empty */
type StepState = 'current' | 'answered' | 'empty'

function isAnswered(def: QuestionDef | null, index: number): boolean {
  if (index === QUESTIONS.length) {
    const a = detectStore.answers
    return Boolean(a.fragrance || a.excluded_ingredients || a.other_needs)
  }
  if (!def) return false
  const value = detectStore.answers[def.key]
  if (def.type === 'multi') return Array.isArray(value) && value.length > 0
  return typeof value === 'string' && value.length > 0
}

const stepStates = computed<StepState[]>(() =>
  Array.from({ length: totalSteps }, (_, index) => {
    if (index === step.value) return 'current'
    return isAnswered(QUESTIONS[index] || null, index) ? 'answered' : 'empty'
  })
)

const answeredCount = computed(() => stepStates.value.filter((s) => s === 'answered' || s === 'current').length)

const currentValue = computed(() => {
  if (!question.value) return ''
  const value = detectStore.answers[question.value.key]
  return typeof value === 'string' ? value : ''
})

const currentMulti = computed<string[]>(() => {
  if (!question.value || question.value.type !== 'multi') return []
  const value = detectStore.answers[question.value.key]
  return Array.isArray(value) ? value : []
})

const canNext = computed(() => {
  if (isExtraStep.value) return true
  const q = question.value
  if (!q) return false
  if (q.type === 'multi') return currentMulti.value.length > 0
  return Boolean(currentValue.value)
})

function isChosen(value: string): boolean {
  if (!question.value) return false
  return question.value.type === 'multi' ? currentMulti.value.includes(value) : currentValue.value === value
}

function choose(value: string) {
  const q = question.value
  if (!q) return
  if (q.type === 'single') {
    detectStore.setAnswer(q.key, value as any)
    return
  }
  const list = currentMulti.value
  if (list.includes(value)) {
    detectStore.setAnswer(q.key, list.filter((item) => item !== value) as any)
  } else if (list.length < 4) {
    detectStore.setAnswer(q.key, [...list, value] as any)
  } else {
    uni.showToast({ title: '最多选择 4 项', icon: 'none' })
  }
}

function next() {
  if (!canNext.value) return
  if (step.value < totalSteps - 1) {
    step.value += 1
    return
  }
  submit()
}

function prev() {
  if (step.value > 0) step.value -= 1
}

function jumpTo(index: number) {
  step.value = Math.max(0, Math.min(totalSteps - 1, index))
}

function submit() {
  detectStore.persist()
  if (appStore.isDemoMode) {
    uni.showModal({
      title: '问卷草稿已保存',
      content: `已保存问卷版本 ${QUESTIONNAIRE_VERSION} 草稿（${answeredCount.value} / ${totalSteps} 步有内容）。AI 分析任务尚未接入，当前不会生成分析结果，也不会展示虚假进度。你可以先查看演示报告了解报告结构。`,
      confirmText: '查看演示报告',
      cancelText: '留在本页',
      success: (res) => {
        if (res.confirm) goTab('report')
      }
    })
  } else {
    uni.showModal({
      title: '分析服务尚未接入',
      content: `问卷版本 ${QUESTIONNAIRE_VERSION} 已保存在本机草稿。AI 分析任务与报告生成尚未接入，当前不会生成报告。`,
      confirmText: '返回首页',
      showCancel: false,
      success: () => goTab('home')
    })
  }
}

function resetAll() {
  uni.showModal({
    title: '重新填写问卷',
    content: '将清空当前问卷答案，已选择的照片草稿会保留。',
    cancelText: '取消',
    confirmText: '重新填写',
    success: (res) => {
      if (res.confirm) {
        detectStore.answers = { pain_points: [] } as any
        detectStore.persist()
        step.value = 0
        restored.value = false
      }
    }
  })
}
</script>

<template>
  <HbPage title="发质问卷" :back="true">
    <!-- 步骤指示器：9 步可点击回跳 -->
    <view class="stepper">
      <view class="stepper__head">
        <text class="stepper__count">第 {{ step + 1 }} / {{ totalSteps }} 步</text>
        <text class="stepper__meta">{{ answeredCount }} 步已填 · 问卷 {{ QUESTIONNAIRE_VERSION }}</text>
      </view>
      <view class="stepper__bars">
        <view
          v-for="(state, index) in stepStates"
          :key="index"
          class="stepper__seg hb-press"
          :class="`stepper__seg--${state}`"
          :aria-label="`第 ${index + 1} 步`"
          @click="jumpTo(index)"
        >
          <view class="stepper__fill" />
        </view>
      </view>
      <view class="stepper__track">
        <view class="stepper__progress" :style="{ width: progress + '%' }" />
      </view>
    </view>

    <view v-if="restored" class="restored">
      <text class="restored__text">已恢复 {{ formatDateTime(detectStore.updatedAt) }} 的草稿</text>
      <text class="hb-link hb-press" @click="resetAll">重新填写</text>
    </view>

    <view :key="step" class="hb-fade-in">
      <template v-if="!isExtraStep && question">
        <view class="q-head">
          <view class="hb-row hb-gap-2">
            <text class="q-head__index">Q{{ step + 1 }}</text>
            <HbTag v-if="question.type === 'multi'" variant="gray">多选 · 最多 4 项</HbTag>
          </view>
          <text class="q-head__title">{{ question.title }}</text>
          <text v-if="question.hint" class="q-head__hint">{{ question.hint }}</text>
        </view>

        <view class="q-options">
          <view
            v-for="option in question.options"
            :key="option.value"
            class="q-option hb-press"
            :class="{ 'q-option--on': isChosen(option.value) }"
            @click="choose(option.value)"
          >
            <text class="q-option__label">{{ option.label }}</text>
            <view class="q-option__mark" :class="{ 'q-option__mark--on': isChosen(option.value) }">
              <uni-icons v-if="isChosen(option.value)" type="checkmarkempty" size="13" color="#FFFFFF" />
            </view>
          </view>
        </view>

        <text class="q-foot-note">不确定的问题可以选择「不确定」，我们不会强行给出确定结论。</text>
      </template>

      <template v-else>
        <view class="q-head">
          <view class="hb-row hb-gap-2">
            <text class="q-head__index">补充</text>
            <HbTag variant="gray">选填</HbTag>
          </view>
          <text class="q-head__title">还有哪些偏好想告诉我们？</text>
          <text class="q-head__hint">可帮助后续推荐时避开你不想用的成分</text>
        </view>

        <view class="hb-card q-extra">
          <view>
            <text class="hb-label">香味偏好</text>
            <view class="q-chips">
              <view
                v-for="item in FRAGRANCE_OPTIONS"
                :key="item"
                class="hb-chip"
                :class="{ 'hb-chip--active': detectStore.answers.fragrance === item }"
                @click="detectStore.setAnswer('fragrance', detectStore.answers.fragrance === item ? '' : item)"
              >
                {{ item }}
              </view>
            </view>
          </view>
          <view>
            <text class="hb-label">已知不耐受或希望排除的成分</text>
            <input
              class="hb-input"
              :value="detectStore.answers.excluded_ingredients || ''"
              placeholder="例如：水杨酸、香精（用顿号或逗号分隔）"
              maxlength="120"
              @input="(e: any) => detectStore.setAnswer('excluded_ingredients', e.detail.value)"
            />
          </view>
          <view>
            <text class="hb-label">其他特殊需求</text>
            <textarea
              class="hb-textarea"
              :value="detectStore.answers.other_needs || ''"
              placeholder="例如：希望无香、孕期使用、头皮容易不适等（选填）"
              maxlength="200"
              @input="(e: any) => detectStore.setAnswer('other_needs', e.detail.value)"
            />
          </view>
        </view>
      </template>
    </view>

    <view class="q-actions">
      <HbButton v-if="step > 0" variant="ghost" size="lg" :block="false" @click="prev">上一步</HbButton>
      <HbButton size="lg" :disabled="!canNext" @click="next">
        {{ step === totalSteps - 1 ? '保存问卷草稿' : '下一步' }}
      </HbButton>
    </view>
    <text v-if="!isExtraStep && question" class="q-honest-hint">
      草稿会自动保存在本机；当前阶段不提交后端，也不会生成分析结果。
    </text>

    <view class="q-steps">
      <text
        v-for="(state, index) in stepStates"
        :key="index"
        class="q-steps__dot"
        :class="[`q-steps__dot--${state}`]"
        @click="jumpTo(index)"
      >{{ index + 1 }}</text>
    </view>

    <view class="q-notice">
      <uni-icons type="info" size="13" color="#8D837C" />
      <text class="q-notice__text">
        问卷答案仅保存在本机草稿。字段与后端契约尚未对齐（PAGE_AUDIT §2.7），因此当前阶段不提交、不声称已接入分析。
        {{ appStore.isDemoMode ? '当前为演示模式。' : '' }}
      </text>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
/* 步骤指示器 */
.stepper {
  margin-top: 4px;
}

.stepper__head {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.stepper__count {
  font-size: 15px;
  font-weight: 600;
  color: var(--hb-text);
}

.stepper__meta {
  font-size: 11px;
  color: var(--hb-text-3);
}

.stepper__bars {
  display: flex;
  flex-direction: row;
  gap: 4px;
  margin-top: 10px;
}

.stepper__seg {
  flex: 1;
  min-width: 0;
  height: 20px;
  display: flex;
  align-items: center;
}

.stepper__fill {
  width: 100%;
  height: 4px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
  transition: background var(--hb-motion-base) var(--hb-motion-ease);
}

.stepper__seg--answered .stepper__fill {
  background: var(--hb-primary);
  opacity: 0.55;
}

.stepper__seg--current .stepper__fill {
  background: var(--hb-primary);
}

.stepper__track {
  height: 2px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-line);
  overflow: hidden;
}

.stepper__progress {
  height: 100%;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
  transition: width var(--hb-motion-base) var(--hb-motion-ease);
}

.restored {
  margin-top: 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
}

.restored__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-warning-ink);
}

.q-head {
  margin-top: 22px;
}

.q-head__index {
  display: inline-block;
  padding: 3px 9px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary-soft);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--hb-primary-dark);
}

.q-head__title {
  display: block;
  margin-top: 10px;
  font-size: 20px;
  line-height: 1.45;
  font-weight: 600;
  color: var(--hb-text);
  letter-spacing: 0.01em;
}

.q-head__hint {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-3);
}

.q-options {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

/* DESIGN_BASELINE §6：选中态 border 1.5px #EF627D + bg #FDECEF + 右侧 check */
.q-option {
  min-height: 52px;
  padding: 12px 14px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-surface);
  border: 1.5px solid var(--hb-line);
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  transition: border-color var(--hb-motion-fast) var(--hb-motion-ease), background var(--hb-motion-fast) var(--hb-motion-ease);
}

.q-option--on {
  border-color: var(--hb-primary);
  background: var(--hb-primary-soft);
}

.q-option__label {
  flex: 1;
  font-size: 14px;
  line-height: 1.45;
  color: var(--hb-text);
}

.q-option--on .q-option__label {
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.q-option__mark {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 1.5px solid var(--hb-line);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background var(--hb-motion-fast) var(--hb-motion-ease), border-color var(--hb-motion-fast) var(--hb-motion-ease);
}

.q-option__mark--on {
  background: var(--hb-primary);
  border-color: var(--hb-primary);
}

.q-foot-note {
  display: block;
  margin-top: 14px;
  padding: 0 2px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-3);
}

.q-extra {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.q-chips {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
}

.q-actions {
  margin-top: 22px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
}

.q-honest-hint {
  display: block;
  margin-top: 8px;
  font-size: 11px;
  line-height: 1.55;
  color: var(--hb-text-3);
  text-align: center;
}

.q-steps {
  margin-top: 18px;
  display: flex;
  flex-direction: row;
  justify-content: center;
  flex-wrap: wrap;
  gap: 6px;
}

.q-steps__dot {
  min-width: 26px;
  height: 26px;
  padding: 0 6px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
  font-size: 11px;
  font-weight: 600;
  line-height: 26px;
  text-align: center;
  color: var(--hb-text-3);
  transition: background var(--hb-motion-fast) var(--hb-motion-ease), color var(--hb-motion-fast) var(--hb-motion-ease);
}

.q-steps__dot--answered {
  background: var(--hb-primary-soft);
  color: var(--hb-primary-dark);
}

.q-steps__dot--current {
  background: var(--hb-primary);
  color: var(--hb-surface);
}

.q-notice {
  margin-top: 16px;
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 6px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.q-notice__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

@media (max-width: 340px) {
  .q-head__title {
    font-size: 19px;
  }
}
</style>
