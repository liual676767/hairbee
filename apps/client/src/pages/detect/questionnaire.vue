<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import { useDetectStore } from '@/stores/detect'
import { useAppStore } from '@/stores/app'
import { FRAGRANCE_OPTIONS, QUESTIONS, QUESTIONNAIRE_VERSION } from '@/constants/questionnaire'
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
      content: `已保存问卷版本 ${QUESTIONNAIRE_VERSION} 草稿。AI 分析任务与真实报告生成将在第二阶段接入，当前不会生成虚假分析结果。你可以先查看演示报告了解报告结构。`,
      confirmText: '查看演示报告',
      cancelText: '留在本页',
      success: (res) => {
        if (res.confirm) goTab('report')
      }
    })
  } else {
    uni.showModal({
      title: '分析服务尚未接入',
      content: `问卷版本 ${QUESTIONNAIRE_VERSION} 已保存在本机草稿。AI 分析任务与报告生成将在第二阶段接入，当前不会生成报告。`,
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
    <view class="q-progress">
      <view class="q-progress__head">
        <text class="hb-muted">问卷版本 {{ QUESTIONNAIRE_VERSION }} · 第 {{ step + 1 }} / {{ totalSteps }} 步</text>
        <text class="q-progress__percent">{{ progress }}%</text>
      </view>
      <view class="q-progress__track">
        <view class="q-progress__fill" :style="{ width: progress + '%' }" />
      </view>
    </view>

    <view v-if="restored" class="q-restored">
      <text class="q-restored__text">已恢复 {{ formatDateTime(detectStore.updatedAt) }} 保存的草稿</text>
      <text class="hb-link hb-press" @click="resetAll">重新填写</text>
    </view>

    <view :key="step" class="hb-fade-in">
      <template v-if="!isExtraStep && question">
        <view class="q-head">
          <text class="q-head__index">Q{{ step + 1 }}</text>
          <text class="q-head__title">{{ question.title }}</text>
          <text v-if="question.hint" class="q-head__hint">{{ question.hint }}</text>
        </view>

        <view class="q-options">
          <view
            v-for="option in question.options"
            :key="option.value"
            class="q-option hb-press"
            :class="{
              'q-option--on':
                question.type === 'multi' ? currentMulti.includes(option.value) : currentValue === option.value
            }"
            @click="choose(option.value)"
          >
            <text class="q-option__label">{{ option.label }}</text>
            <view
              class="q-option__mark"
              :class="{
                'q-option__mark--on':
                  question.type === 'multi' ? currentMulti.includes(option.value) : currentValue === option.value
              }"
            >
              <uni-icons
                v-if="question.type === 'multi' ? currentMulti.includes(option.value) : currentValue === option.value"
                type="checkmarkempty"
                size="14"
                color="#FFFFFF"
              />
            </view>
          </view>
        </view>

        <view class="q-quick">
          <text class="hb-muted">不确定的问题可以选择“不确定”，我们不会强行给出确定结论。</text>
        </view>
      </template>

      <template v-else>
        <view class="q-head">
          <text class="q-head__index">补充</text>
          <text class="q-head__title">还有哪些偏好想告诉我们？</text>
          <text class="q-head__hint">以下均为选填，可帮助后续推荐时避开你不想用的成分</text>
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
        {{ step === totalSteps - 1 ? '保存并提交问卷' : '下一步' }}
      </HbButton>
    </view>

    <view class="q-steps">
      <text
        v-for="index in totalSteps"
        :key="index"
        class="q-steps__dot"
        :class="{ 'q-steps__dot--on': index - 1 === step, 'q-steps__dot--done': index - 1 < step }"
        @click="jumpTo(index - 1)"
      />
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      问卷答案仅保存在本机草稿，用于第二阶段提交分析任务；退出页面后再次进入会自动恢复。{{ appStore.isDemoMode ? '当前为演示模式。' : '' }}
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.q-progress__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-top: 6px;
}

.q-progress__percent {
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.q-progress__track {
  margin-top: 6px;
  height: 6px;
  border-radius: 999px;
  background: #f5ebe5;
  overflow: hidden;
}

.q-progress__fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #f7a6b4 0%, #ef627d 100%);
  transition: width 220ms ease;
}

.q-restored {
  margin-top: 12px;
  padding: 8px 12px;
  border-radius: 12px;
  background: #fff6e3;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.q-restored__text {
  font-size: 11px;
  color: #7c5206;
}

.q-head {
  margin-top: 22px;
}

.q-head__index {
  display: inline-block;
  font-size: 12px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  background: rgba(239, 98, 125, 0.1);
  border-radius: 999px;
  padding: 3px 10px;
}

.q-head__title {
  display: block;
  margin-top: 10px;
  font-size: 22px;
  line-height: 1.45;
  font-weight: 700;
  color: var(--hb-text);
}

.q-head__hint {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  color: var(--hb-text-3);
}

.q-options {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.q-option {
  min-height: 52px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #fff;
  border: 1.5px solid var(--hb-line);
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  transition: all 150ms ease;
}

.q-option--on {
  border-color: var(--hb-primary);
  background: #fff4f6;
}

.q-option__label {
  font-size: 14px;
  color: var(--hb-text);
  line-height: 1.45;
  flex: 1;
}

.q-option__mark {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 1.5px solid #dccfc8;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.q-option__mark--on {
  background: var(--hb-primary);
  border-color: var(--hb-primary);
}

.q-quick {
  margin-top: 14px;
  padding: 0 2px;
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

.q-steps {
  margin-top: 16px;
  display: flex;
  flex-direction: row;
  justify-content: center;
  flex-wrap: wrap;
  gap: 6px;
}

.q-steps__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #eadcd5;
}

.q-steps__dot--done {
  background: rgba(239, 98, 125, 0.4);
}

.q-steps__dot--on {
  background: var(--hb-primary);
  width: 18px;
  border-radius: 999px;
}
</style>
