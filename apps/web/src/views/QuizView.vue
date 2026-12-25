<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { ArrowLeft, ArrowRight, Check, Sparkles } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import { api } from "@/services";
import { clearQuizDraft, saveQuizAnswer, store } from "@/store";
import { toast } from "@/composables/useToast";
import type { DiagnosisAnswers, DiagnosisQuestion, QuestionId } from "@/types";

const router = useRouter();
const questions = ref<DiagnosisQuestion[]>([]);
const loading = ref(true);
const step = ref(0);
const answers = reactive<DiagnosisAnswers>({ ...store.quizDraft });
let advanceTimer = 0;

const total = computed(() => questions.value.length);
const question = computed<DiagnosisQuestion | null>(() => questions.value[step.value] ?? null);
const selected = computed(() => (question.value ? answers[question.value.id] : undefined));
const answeredCount = computed(() => questions.value.filter((q) => Boolean(answers[q.id])).length);
const isLast = computed(() => total.value > 0 && step.value === total.value - 1);
const progressPercent = computed(() =>
  total.value === 0 ? 0 : Math.round(((step.value + (selected.value ? 1 : 0.35)) / total.value) * 100),
);
const remainSeconds = computed(() => Math.max(0, (total.value - answeredCount.value) * 7));
const letters = ["A", "B", "C", "D"];

onMounted(async () => {
  try {
    const res = await api.getQuestionnaire();
    questions.value = res.questions;
    const firstUnanswered = questions.value.findIndex((q) => !answers[q.id]);
    if (firstUnanswered > 0) step.value = firstUnanswered;
  } catch (err) {
    toast(err instanceof Error ? err.message : "题目加载失败，请稍后再试", "warn");
  } finally {
    loading.value = false;
  }
});

onBeforeUnmount(() => window.clearTimeout(advanceTimer));

const selectOption = (value: string) => {
  if (!question.value) return;
  answers[question.value.id] = value;
  saveQuizAnswer(question.value.id as QuestionId, value);
  window.clearTimeout(advanceTimer);
  if (!isLast.value) {
    advanceTimer = window.setTimeout(() => goNext(true), 340);
  }
};

const goNext = (auto = false) => {
  if (!question.value) return;
  if (!selected.value) {
    if (!auto) toast("先选一个最接近的答案吧", "warn");
    return;
  }
  window.clearTimeout(advanceTimer);
  if (isLast.value) {
    submit();
    return;
  }
  step.value += 1;
  window.scrollTo({ top: 0, behavior: "smooth" });
};

const goPrev = () => {
  window.clearTimeout(advanceTimer);
  if (step.value === 0) {
    router.push("/detect/photo");
    return;
  }
  step.value -= 1;
  window.scrollTo({ top: 0, behavior: "smooth" });
};

const submit = () => {
  const missing = questions.value.filter((q) => !answers[q.id]);
  if (missing.length > 0) {
    toast(`还有 ${missing.length} 道题没有回答`, "warn");
    step.value = questions.value.findIndex((q) => q.id === missing[0].id);
    return;
  }
  router.push("/detect/analyzing");
};

const restart = () => {
  clearQuizDraft();
  Object.keys(answers).forEach((key) => delete answers[key as keyof DiagnosisAnswers]);
  step.value = 0;
  window.scrollTo({ top: 0, behavior: "smooth" });
  toast("已清空作答，可以重新选择");
};

const jumpTo = (index: number) => {
  if (index <= step.value || answers[questions.value[index].id]) {
    step.value = index;
  }
};
</script>

<template>
  <div class="page quiz">
    <PageHeader title="发质问卷" eyebrow="Step 02 · Hair Profile" fallback="/detect/photo">
      <template #right>
        <button type="button" class="quiz-restart" @click="restart">重新作答</button>
      </template>
    </PageHeader>

    <!-- 进度：步骤指示器（已答 / 当前 / 未答三态）+ 线性完成度 -->
    <div class="quiz-progress page-pad">
      <div class="quiz-progress__row">
        <span class="quiz-progress__count">
          <b class="num">{{ String(step + 1).padStart(2, "0") }}</b> / {{ String(total).padStart(2, "0") }}
        </span>
        <span class="quiz-progress__label">
          {{ total > 0 && answeredCount >= total ? "全部完成 · 可以生成报告" : `已答 ${answeredCount} 题 · 约 ${Math.max(remainSeconds, 7)} 秒` }}
        </span>
      </div>

      <div class="quiz-stepper">
        <button
          v-for="(q, index) in questions"
          :key="q.id"
          type="button"
          class="qstep"
          :class="{
            'is-done': Boolean(answers[q.id]) && index !== step,
            'is-current': index === step,
            'is-open': index <= step || Boolean(answers[q.id]),
          }"
          :disabled="!(index <= step || Boolean(answers[q.id]))"
          :aria-label="`第 ${index + 1} 题${answers[q.id] ? '（已答）' : ''}${index === step ? '（当前）' : ''}`"
          :aria-current="index === step ? 'step' : undefined"
          @click="jumpTo(index)"
        >
          <span class="qstep__dot">{{ String(index + 1).padStart(2, "0") }}</span>
        </button>
      </div>

      <div
        class="quiz-track"
        role="progressbar"
        :aria-valuenow="progressPercent"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-label="`问卷完成度 ${progressPercent}%`"
      >
        <div class="quiz-track__fill" :style="{ width: `${progressPercent}%` }"></div>
      </div>
    </div>

    <!-- 当前题目 -->
    <main v-if="question" class="quiz-main page-pad">
      <Transition name="q" mode="out-in">
        <section :key="question.id" class="quiz-card">
          <div class="quiz-card__eyebrow">
            <span class="quiz-q num">Q.{{ String(step + 1).padStart(2, "0") }}</span>
            <span class="eyebrow eyebrow--plain">{{ question.eyebrow }}</span>
          </div>
          <h1 class="quiz-title display">{{ question.title }}</h1>
          <p class="quiz-desc">{{ question.description }}</p>

          <div class="quiz-options" role="radiogroup" :aria-label="question.title">
            <button
              v-for="(option, index) in question.options"
              :key="option.value"
              type="button"
              role="radio"
              :aria-checked="selected === option.value"
              class="opt"
              :class="{ 'is-selected': selected === option.value }"
              @click="selectOption(option.value)"
            >
              <span class="opt__radio">
                <Check v-if="selected === option.value" :size="13" :stroke-width="3" />
                <em v-else class="num">{{ letters[index] }}</em>
              </span>
              <span class="opt__text">
                <b>{{ option.label }}</b>
                <small v-if="option.hint">{{ option.hint }}</small>
              </span>
              <span v-if="selected === option.value" class="opt__tick">已选</span>
            </button>
          </div>

          <div class="quiz-hint">
            <BeeAvatar :size="26" />
            <p>小蜜提示：按最近一个月的真实状态选择，结果会更贴近你现在的头皮。</p>
          </div>
        </section>
      </Transition>
    </main>
    <div v-else class="quiz-loading page-pad">{{ loading ? "正在准备题目…" : "题目加载失败，请返回重试" }}</div>

    <!-- 底部操作 -->
    <div v-if="question" class="quiz-foot">
      <button type="button" class="quiz-foot__prev" @click="goPrev">
        <ArrowLeft :size="16" :stroke-width="2" />
        {{ step === 0 ? "重拍照片" : "上一题" }}
      </button>
      <button
        type="button"
        class="btn btn--primary quiz-foot__next"
        :class="{ 'is-ready': Boolean(selected) }"
        @click="goNext(false)"
      >
        <template v-if="isLast">
          生成我的发质报告
          <Sparkles :size="16" :stroke-width="2.1" />
        </template>
        <template v-else>
          下一题
          <ArrowRight :size="16" :stroke-width="2.1" />
        </template>
      </button>
    </div>
  </div>
</template>

<style scoped>
.quiz {
  padding-bottom: 104px;
}

.quiz-restart {
  padding: 6px 11px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface);
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-3);
  white-space: nowrap;
}

.quiz-progress {
  padding-top: 6px;
}

.quiz-progress__row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 9px;
}

.quiz-progress__count {
  font-family: var(--font-num);
  font-size: 11px;
  color: var(--muted);
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.quiz-progress__count b {
  font-size: 19px;
  font-weight: 700;
  color: var(--ink);
}

.quiz-progress__label {
  font-size: 10.5px;
  color: var(--muted);
  white-space: nowrap;
}

.quiz-bars {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 4px;
}

.quiz-bar {
  position: relative;
  height: 14px;
  padding: 0;
  background: transparent;
}

.quiz-bar::before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: 5px;
  height: 4px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.1);
  transition: background 0.25s ease;
}

.quiz-bar.is-done::before {
  background: var(--grad-brand);
}

.quiz-bar.is-current::before {
  background: linear-gradient(90deg, var(--rose) 0%, rgba(223, 91, 108, 0.28) 100%);
}

/* 步骤指示器：序号圆点三态 */
.quiz-stepper {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 5px;
}

.qstep {
  display: grid;
  place-items: center;
  min-height: 32px;
  padding: 0;
  border-radius: var(--hb-radius-sm);
  background: transparent;
  transition: transform 0.16s var(--ease);
}

.qstep:active {
  transform: scale(0.94);
}

.qstep:disabled {
  pointer-events: none;
}

.qstep__dot {
  display: grid;
  place-items: center;
  width: 100%;
  max-width: 34px;
  height: 24px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-neutral-soft);
  font-family: var(--font-num);
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--muted);
  transition: background 0.2s ease, color 0.2s ease;
}

.qstep.is-done .qstep__dot {
  background: var(--hb-primary-soft);
  color: var(--rose-deep);
}

.qstep.is-current .qstep__dot {
  background: var(--rose);
  color: var(--hb-bg);
}

/* 线性完成度 */
.quiz-track {
  height: 3px;
  margin-top: 8px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.08);
  overflow: hidden;
}

.quiz-track__fill {
  height: 100%;
  border-radius: 999px;
  background: var(--hb-primary);
  transition: width 0.25s var(--ease);
}

.quiz-main {
  margin-top: 22px;
}

.quiz-loading {
  padding-top: 80px;
  text-align: center;
  font-size: 12.5px;
  color: var(--muted);
}

.quiz-card {
  min-height: 480px;
}

.quiz-card__eyebrow {
  display: flex;
  align-items: center;
  gap: 10px;
}

.quiz-q {
  font-size: 22px;
  font-style: italic;
  font-weight: 700;
  color: var(--rose);
  line-height: 1;
  letter-spacing: 0.01em;
}

.quiz-card__eyebrow .eyebrow {
  font-size: 10.5px;
  color: var(--honey-deep);
}

.quiz-title {
  margin-top: 13px;
  font-size: clamp(24px, 6.8vw, 28px);
  line-height: 1.38;
  text-wrap: balance;
}

.quiz-desc {
  margin-top: 9px;
  font-size: 12.3px;
  line-height: 1.7;
  color: var(--ink-3);
  max-width: 320px;
  text-wrap: pretty;
}

.quiz-options {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: 20px;
}

.opt {
  position: relative;
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  min-height: 62px;
  padding: 11px 13px;
  text-align: left;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 19px;
  box-shadow: 0 10px 22px -22px rgba(96, 58, 34, 0.45);
  transition: transform 0.16s var(--ease), border-color 0.2s ease, background 0.2s ease, box-shadow 0.2s ease;
}

.opt:active {
  transform: scale(0.985);
}

.opt.is-selected {
  background: var(--hb-primary-soft);
  border-color: rgba(223, 91, 108, 0.55);
  box-shadow: 0 14px 26px -18px rgba(208, 84, 86, 0.58);
}

.opt__radio {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 1.5px solid var(--line-strong);
  background: var(--surface-2);
  color: var(--muted);
  flex-shrink: 0;
  transition: all 0.2s ease;
}

.opt__radio em {
  font-style: normal;
  font-family: var(--font-num);
  font-size: 11px;
  font-weight: 700;
  opacity: 0.8;
}

.opt.is-selected .opt__radio {
  background: var(--grad-brand);
  border-color: transparent;
  color: var(--hb-bg);
  box-shadow: 0 5px 10px -5px rgba(208, 84, 86, 0.6);
}

.opt__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.opt__text b {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
  letter-spacing: 0.01em;
}

.opt__text small {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.45;
}

.opt.is-selected .opt__text b {
  color: var(--rose-deep);
}

.opt__tick {
  flex-shrink: 0;
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(223, 91, 108, 0.12);
  color: var(--rose-deep);
  font-size: 9.5px;
  font-weight: 600;
  white-space: nowrap;
}

.quiz-hint {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 18px;
  padding: 10px 12px;
  border-radius: 16px;
  background: rgba(255, 248, 240, 0.8);
  border: 1px dashed rgba(197, 140, 48, 0.28);
}

.quiz-hint p {
  font-size: 10.8px;
  line-height: 1.65;
  color: var(--ink-3);
}

/* 切题动画 */
.q-enter-active,
.q-leave-active {
  transition: opacity 0.2s ease, transform 0.22s var(--ease);
}

.q-enter-from {
  opacity: 0;
  transform: translateX(18px);
}

.q-leave-to {
  opacity: 0;
  transform: translateX(-12px);
}

/* 底部操作条 */
.quiz-foot {
  position: fixed;
  left: 50%;
  bottom: 0;
  transform: translateX(-50%);
  z-index: 55;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  max-width: 480px;
  padding: 10px 18px calc(env(safe-area-inset-bottom, 0px) + 10px);
  background: rgba(255, 252, 247, 0.94);
  backdrop-filter: blur(20px) saturate(1.2);
  -webkit-backdrop-filter: blur(20px) saturate(1.2);
  border-top: 1px solid rgba(70, 42, 24, 0.08);
  box-shadow: 0 -16px 34px -24px rgba(70, 42, 24, 0.42);
}

.quiz-foot__prev {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  flex-shrink: 0;
  min-height: 48px;
  padding: 0 14px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-3);
  white-space: nowrap;
}

.quiz-foot__next {
  flex: 1;
  min-width: 0;
  min-height: 50px;
  padding: 0 16px;
  font-size: 14px;
  gap: 6px;
}
</style>
