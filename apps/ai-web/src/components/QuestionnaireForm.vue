<script setup lang="ts">
import { reactive, ref } from 'vue'
import type { Questionnaire } from '@/types'
import { EXCLUSIVE_NONE_FIELDS, MULTI_FIELDS, OPTIONS, SINGLE_FIELDS, optionLabel } from '@/constants'

const props = defineProps<{
  initial: Questionnaire
  submitted: boolean
  saving: boolean
}>()

const emit = defineEmits<{
  (e: 'submit', payload: Questionnaire): void
}>()

const form = reactive<Record<string, any>>(JSON.parse(JSON.stringify(props.initial)))
const localError = ref('')

const basicSingles = SINGLE_FIELDS.filter((f) => f.group === 'basic')
const lossSingles = SINGLE_FIELDS.filter((f) => f.group === 'loss')
const lossMultis = MULTI_FIELDS.filter((f) => f.group === 'loss')
const lifeSingles = SINGLE_FIELDS.filter((f) => f.group === 'life')
const goalSingles = SINGLE_FIELDS.filter((f) => f.group === 'goal')
const goalMultis = MULTI_FIELDS.filter((f) => f.group === 'goal')

function optionsFor(key: string) {
  return OPTIONS[key] || []
}

function singleIndex(key: string): number {
  const idx = optionsFor(key).findIndex((o) => o.value === form[key])
  return Math.max(0, idx)
}

function singleDisplay(key: string): string {
  return optionLabel(optionsFor(key), String(form[key] ?? ''))
}

function onSingleChange(key: string, event: any) {
  const idx = Number(event?.detail?.value ?? 0)
  const options = optionsFor(key)
  if (options[idx]) {
    form[key] = options[idx].value
    localError.value = ''
  }
}

function isPicked(key: string, value: string): boolean {
  const arr = form[key]
  return Array.isArray(arr) && arr.includes(value)
}

function toggleMulti(key: string, value: string) {
  const current: string[] = Array.isArray(form[key]) ? [...form[key]] : []
  const exclusive = EXCLUSIVE_NONE_FIELDS.includes(key)

  if (exclusive) {
    if (value === 'none') {
      form[key] = ['none']
      return
    }
    let next = current.filter((v) => v !== 'none')
    if (next.includes(value)) {
      next = next.filter((v) => v !== value)
    } else {
      next = [...next, value]
    }
    form[key] = next.length ? next : ['none']
    return
  }

  // care_goals：1–4 项，不允许清空
  if (current.includes(value)) {
    if (current.length <= 1) {
      uni.showToast({ title: '至少保留 1 个护理目标', icon: 'none' })
      return
    }
    form[key] = current.filter((v) => v !== value)
    return
  }
  if (current.length >= 4) {
    uni.showToast({ title: '最多选择 4 个护理目标', icon: 'none' })
    return
  }
  form[key] = [...current, value]
}

function submit() {
  if (!Array.isArray(form.care_goals) || form.care_goals.length === 0) {
    localError.value = '请至少选择 1 个最想改善的护理目标。'
    return
  }
  if ((form.notes || '').length > 300) {
    localError.value = '补充说明不能超过 300 字。'
    return
  }
  localError.value = ''
  emit('submit', JSON.parse(JSON.stringify(form)) as Questionnaire)
}
</script>

<template>
  <view class="hb-card hb-questionnaire">
    <view class="hb-q__head">
      <view class="hb-q__intro">
        <text class="hb-eyebrow">Your Hair Story</text>
        <text class="hb-h2">用 3 分钟，把头发的情况说清楚</text>
        <text class="hb-sub">
          没有标准答案，按最近一个月的真实感受选择即可。问卷越贴近日常，后面的发质档案和护理建议越有针对性。
        </text>
      </view>
      <view class="hb-pill" :class="submitted ? 'hb-pill--sage' : 'hb-pill--amber'">
        <view class="hb-dot" />
        <text>{{ submitted ? '问卷已保存，可继续修改' : '尚未保存' }}</text>
      </view>
    </view>

    <!-- 01 发质与头皮 -->
    <view class="hb-q__group">
      <view class="hb-q__group-title">
        <text class="hb-q__group-idx">01</text>
        <text class="hb-q__group-name">发质与头皮</text>
        <text class="hb-q__group-line" />
      </view>
      <view class="hb-form-grid">
        <view v-for="f in basicSingles" :key="f.key" class="hb-field">
          <text class="hb-field__label">{{ f.label }}</text>
          <picker
            mode="selector"
            :range="optionsFor(f.key)"
            range-key="label"
            :value="singleIndex(f.key)"
            @change="onSingleChange(f.key, $event)"
          >
            <view class="hb-select">
              <text class="hb-select__value">{{ singleDisplay(f.key) }}</text>
              <text class="hb-select__arrow">⌄</text>
            </view>
          </picker>
        </view>
      </view>
    </view>

    <!-- 02 掉发与造型史 -->
    <view class="hb-q__group">
      <view class="hb-q__group-title">
        <text class="hb-q__group-idx">02</text>
        <text class="hb-q__group-name">掉发与造型史</text>
        <text class="hb-q__group-line" />
      </view>
      <view class="hb-form-grid">
        <view v-for="f in lossSingles" :key="f.key" class="hb-field">
          <text class="hb-field__label">{{ f.label }}</text>
          <picker
            mode="selector"
            :range="optionsFor(f.key)"
            range-key="label"
            :value="singleIndex(f.key)"
            @change="onSingleChange(f.key, $event)"
          >
            <view class="hb-select">
              <text class="hb-select__value">{{ singleDisplay(f.key) }}</text>
              <text class="hb-select__arrow">⌄</text>
            </view>
          </picker>
        </view>
      </view>
      <view v-for="f in lossMultis" :key="f.key" class="hb-field hb-field--multi">
        <view class="hb-field__label-row">
          <text class="hb-field__label">{{ f.label }}</text>
          <text v-if="f.hint" class="hb-field__hint">{{ f.hint }}</text>
        </view>
        <view class="hb-chips">
          <view
            v-for="opt in optionsFor(f.key)"
            :key="opt.value"
            class="hb-chip"
            :class="{ 'is-active': isPicked(f.key, opt.value) }"
            @click="toggleMulti(f.key, opt.value)"
          >
            <text>{{ opt.label }}</text>
          </view>
        </view>
      </view>
      <view class="hb-alert hb-alert--warn hb-alert__compact">
        <text class="hb-alert__mark">!</text>
        <text>
          「是否有以下情况」用于安全分流：如出现突发斑片状脱发、头皮脓疱、剧烈疼痛或伤口，系统会建议尽快就医，本次内容不替代医生诊断。
        </text>
      </view>
    </view>

    <!-- 03 生活与护理目标 -->
    <view class="hb-q__group">
      <view class="hb-q__group-title">
        <text class="hb-q__group-idx">03</text>
        <text class="hb-q__group-name">生活与护理目标</text>
        <text class="hb-q__group-line" />
      </view>
      <view class="hb-form-grid">
        <view v-for="f in [...lifeSingles, ...goalSingles]" :key="f.key" class="hb-field">
          <text class="hb-field__label">{{ f.label }}</text>
          <picker
            mode="selector"
            :range="optionsFor(f.key)"
            range-key="label"
            :value="singleIndex(f.key)"
            @change="onSingleChange(f.key, $event)"
          >
            <view class="hb-select">
              <text class="hb-select__value">{{ singleDisplay(f.key) }}</text>
              <text class="hb-select__arrow">⌄</text>
            </view>
          </picker>
        </view>
      </view>
      <view v-for="f in goalMultis" :key="f.key" class="hb-field hb-field--multi">
        <view class="hb-field__label-row">
          <text class="hb-field__label">{{ f.label }}</text>
          <text v-if="f.hint" class="hb-field__hint">{{ f.hint }}</text>
        </view>
        <view class="hb-chips">
          <view
            v-for="opt in optionsFor(f.key)"
            :key="opt.value"
            class="hb-chip"
            :class="{ 'is-active': isPicked(f.key, opt.value) }"
            @click="toggleMulti(f.key, opt.value)"
          >
            <text>{{ opt.label }}</text>
          </view>
        </view>
      </view>

      <view class="hb-field hb-field--multi">
        <view class="hb-field__label-row">
          <text class="hb-field__label">想额外告诉发小蜜的事（选填）</text>
          <text class="hb-field__hint">{{ (form.notes || '').length }} / 300</text>
        </view>
        <textarea
          v-model="form.notes"
          class="hb-textarea"
          maxlength="300"
          placeholder="例如：最近熬夜较多、正在换洗护产品、头皮容易刺痛……"
          placeholder-class="hb-textarea__ph"
        />
      </view>
    </view>

    <view v-if="localError" class="hb-alert hb-alert--danger hb-mt-12">
      <text class="hb-alert__mark">!</text>
      <text>{{ localError }}</text>
    </view>

    <view class="hb-q__foot">
      <text class="hb-q__privacy">问卷仅用于生成你的发质档案，不用于疾病诊断，也不会公开展示。</text>
      <view class="hb-btn hb-btn--primary hb-btn--lg" :class="{ 'is-disabled': saving }" @click="submit">
        {{ saving ? '正在保存…' : submitted ? '更新问卷' : '保存问卷' }}
      </view>
    </view>
  </view>
</template>

<style scoped>
.hb-questionnaire { padding: 28px 30px; }
.hb-q__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 8px;
}
.hb-q__intro { display: flex; flex-direction: column; align-items: flex-start; max-width: 680px; }
.hb-q__head .hb-pill { flex-shrink: 0; margin-top: 4px; }
.hb-q__group { margin-top: 26px; }
.hb-q__group-title { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
.hb-q__group-idx {
  font-family: var(--hb-font-serif);
  font-size: 17px;
  font-weight: 700;
  color: var(--hb-honey-deep);
}
.hb-q__group-name { font-size: 16px; font-weight: 800; color: var(--hb-ink); letter-spacing: 0.02em; }
.hb-q__group-line { flex: 1; height: 1px; background: var(--hb-line); }

.hb-form-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px 16px;
}
.hb-field { display: flex; flex-direction: column; gap: 7px; min-width: 0; }
.hb-field--multi { margin-top: 16px; }
.hb-field__label { font-size: 13px; font-weight: 700; color: var(--hb-ink-soft); line-height: 1.4; }
.hb-field__label-row { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.hb-field__hint { font-size: 11.5px; color: var(--hb-muted); }

.hb-select {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 44px;
  padding: 0 13px;
  border-radius: 12px;
  border: 1px solid var(--hb-line);
  background: rgba(255, 255, 255, 0.72);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.hb-select:hover { border-color: var(--hb-honey); }
.hb-select__value {
  font-size: 13.5px;
  color: var(--hb-ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.hb-select__arrow { font-size: 15px; color: var(--hb-muted); line-height: 1; margin-top: -4px; }

.hb-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.hb-chip {
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid var(--hb-line);
  background: rgba(255, 255, 255, 0.62);
  color: var(--hb-ink-soft);
  font-size: 13px;
  line-height: 1.3;
  cursor: pointer;
  transition: all 0.15s ease;
  user-select: none;
}
.hb-chip:hover { border-color: var(--hb-honey); color: var(--hb-ink); }
.hb-chip.is-active {
  background: linear-gradient(135deg, #d69038, #bb5a2e);
  border-color: transparent;
  color: #fffaf2;
  font-weight: 700;
  box-shadow: 0 6px 14px rgba(187, 90, 46, 0.2);
}

.hb-alert__compact { margin-top: 14px; padding: 11px 13px; font-size: 12.5px; }
.hb-textarea {
  width: 100%;
  min-height: 92px;
  padding: 12px 14px;
  border-radius: 14px;
  border: 1px solid var(--hb-line);
  background: rgba(255, 255, 255, 0.72);
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--hb-ink);
  font-family: var(--hb-font-sans);
}
.hb-textarea__ph { color: #b4a594; }

.hb-q__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px dashed var(--hb-line);
}
.hb-q__privacy { font-size: 12px; color: var(--hb-muted); line-height: 1.6; max-width: 520px; }

@media (max-width: 960px) {
  .hb-form-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 760px) {
  .hb-questionnaire { padding: 22px 18px; }
  .hb-q__head { flex-direction: column; }
  .hb-form-grid { grid-template-columns: 1fr; }
  .hb-q__foot { flex-direction: column; align-items: stretch; }
  .hb-q__foot .hb-btn { width: 100%; }
}
</style>
