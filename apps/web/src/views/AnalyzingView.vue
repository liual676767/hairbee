<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { Check, ScanLine, ShieldCheck, Sparkles } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import { api } from "@/services";
import { store } from "@/store";
import type { DiagnosisAnswers, ImageQuality } from "@/types";

const router = useRouter();
const progress = ref(0);
const stepIndex = ref(0);
const tipIndex = ref(0);
const finished = ref(false);
let alive = true;
let raf = 0;
let tipTimer = 0;

const steps = [
  { title: "读取头皮照片", desc: "接入后：检查清晰度、光线与可见头皮区域" },
  { title: "识别头皮信号", desc: "接入后：对照出油、敏感、头屑、受损、扁塌五个维度" },
  { title: "匹配成分知识库", desc: "接入后：把结论翻译成你真正看得懂的成分语言" },
  { title: "生成专属报告", desc: "接入后：按匹配度排序前三款，并附推荐依据" },
];

const tips = [
  "洗头水温接近体温就好，太热会让头皮更紧绷。",
  "护发素只涂发中到发尾，发根 3cm 留白。",
  "吹发先吹干发根，半干后切冷风定型。",
  "枕套 3–4 天换一次，对出油和头屑都友好。",
  "连续观察 7 天，比每天换产品更有意义。",
];

const stepCopy = computed(() => steps[Math.min(stepIndex.value, steps.length - 1)]);
const percent = computed(() => Math.round(progress.value));
const ringStyle = computed(() => ({
  background: `conic-gradient(from -90deg, #e2636f 0%, #ef8c5f ${Math.min(percent.value, 50) * 2}%, #f2bd63 ${percent.value}%, rgba(70,42,24,0.08) ${percent.value}% 100%)`,
}));

const tween = (to: number, duration: number) =>
  new Promise<void>((resolve) => {
    const from = progress.value;
    const start = performance.now();
    const tick = (now: number) => {
      if (!alive) {
        resolve();
        return;
      }
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      progress.value = from + (to - from) * eased;
      if (t < 1) raf = requestAnimationFrame(tick);
      else resolve();
    };
    raf = requestAnimationFrame(tick);
  });

const wait = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

const buildAnswers = (): DiagnosisAnswers => ({ ...store.quizDraft });

const run = async () => {
  const answers = buildAnswers();
  const photo = store.photo;
  const hasPhoto = Boolean(photo);
  const photoQuality: ImageQuality = hasPhoto ? (photo?.quality ?? "fair") : "questionnaire_only";

  await tween(22, 560);
  if (!alive) return;
  stepIndex.value = 1;
  await tween(48, 720);
  if (!alive) return;
  stepIndex.value = 2;

  const submission = api.submitAnalysis({ answers, hasPhoto, photoQuality });
  await tween(76, 760);
  if (!alive) return;
  stepIndex.value = 3;
  await tween(92, 520);
  await submission;
  if (!alive) return;
  await tween(100, 420);
  stepIndex.value = 4;
  finished.value = true;
  await wait(680);
  if (alive) router.replace({ path: "/report", query: { fresh: "1" } });
};

onMounted(() => {
  tipTimer = window.setInterval(() => {
    tipIndex.value = (tipIndex.value + 1) % tips.length;
  }, 1900);
  run();
});

onBeforeUnmount(() => {
  alive = false;
  cancelAnimationFrame(raf);
  window.clearInterval(tipTimer);
});
</script>

<template>
  <div class="page analyzing">
    <header class="analyzing__top">
      <BeeAvatar :size="34" ring />
      <span class="analyzing__brand">发小蜜 <em>AI HAIR ANALYSIS</em></span>
    </header>

    <main class="analyzing__main">
      <!-- 环形进度 -->
      <div class="analyzing__stage">
        <svg class="analyzing__comb" viewBox="0 0 300 300" fill="none" aria-hidden="true">
          <path d="M150 18 L204 49 V111 L150 142 L96 111 V49 Z" stroke="currentColor" stroke-width="0.8" />
          <path d="M222 60 L276 91 V153 L222 184 L168 153 V91 Z" stroke="currentColor" stroke-width="0.8" />
          <path d="M78 170 L132 201 V263 L78 294 L24 263 V201 Z" stroke="currentColor" stroke-width="0.8" />
        </svg>
        <div class="analyzing__ring" :style="ringStyle">
          <div class="analyzing__ring-inner">
            <span class="analyzing__label">{{ finished ? "演示流程完成" : "演示进度" }}</span>
            <div class="analyzing__num">
              <span class="num">{{ percent }}</span><em>%</em>
            </div>
            <span class="analyzing__sub">{{ finished ? "已跳到示例报告" : "非模型推理耗时" }}</span>
          </div>
        </div>
        <div class="analyzing__bee" :class="{ 'is-done': finished }">
          <BeeAvatar :size="52" ring />
        </div>
      </div>

      <!-- AGENTS.md 硬要求：演示进度必须在页面内以文字显式声明 -->
      <p class="analyzing__disclaimer">
        当前为演示进度，非真实模型推理：页面按固定时间推进并展示示例报告，未调用视觉模型或大模型。
      </p>

      <div class="analyzing__copy">
        <span class="eyebrow">{{ finished ? "Demo finished" : "Demo in progress" }}</span>
        <h1 class="display">{{ finished ? "示例报告已经准备好了。" : "正在演示分析流程…" }}</h1>
        <p>{{ finished ? "下面会打开一份示例报告，展示结构、信号与推荐的组织方式。" : stepCopy.desc }}</p>
      </div>

      <!-- 步骤清单 -->
      <ul class="analyzing__steps">
        <li
          v-for="(item, index) in steps"
          :key="item.title"
          class="astep"
          :class="{ 'is-done': index < stepIndex, 'is-active': index === stepIndex }"
        >
          <span class="astep__mark">
            <Check v-if="index < stepIndex" :size="13" :stroke-width="2.8" />
            <span v-else-if="index === stepIndex" class="astep__pulse"></span>
            <em v-else class="num">{{ index + 1 }}</em>
          </span>
          <div class="astep__text">
            <b>{{ item.title }}</b>
            <span>{{ item.desc }}</span>
          </div>
          <span v-if="index < stepIndex" class="astep__status">完成</span>
          <span v-else-if="index === stepIndex" class="astep__status astep__status--now">{{ finished ? "完成" : "进行中" }}</span>
        </li>
      </ul>

      <!-- 小贴士 -->
      <div class="analyzing__tip">
        <Sparkles :size="14" :stroke-width="2" />
        <Transition name="tip" mode="out-in">
          <p :key="tipIndex">{{ tips[tipIndex] }}</p>
        </Transition>
      </div>
    </main>

    <footer class="analyzing__foot">
      <ShieldCheck :size="13" :stroke-width="1.9" />
      <span>演示模式 · 当前为前端计时器驱动的流程演示，未调用任何模型</span>
    </footer>
  </div>
</template>

<style scoped>
.analyzing {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 100dvh;
  padding-bottom: 22px;
  overflow: hidden;
  background:
    radial-gradient(90% 55% at 50% 0%, var(--hb-warning-soft) 0%, rgba(255, 246, 227, 0) 62%),
    radial-gradient(70% 45% at 100% 100%, var(--hb-accent-soft) 0%, rgba(253, 238, 204, 0) 62%),
    var(--bg);
}

.analyzing__top {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: calc(env(safe-area-inset-top, 0px) + 16px) 22px 0;
}

.analyzing__brand {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--ink);
  display: inline-flex;
  align-items: baseline;
  gap: 7px;
}

.analyzing__brand em {
  font-family: var(--font-num);
  font-style: normal;
  font-size: 7.5px;
  letter-spacing: 0.24em;
  color: var(--honey-deep);
  font-weight: 400;
}

.analyzing__main {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 0 22px;
}

/* 环形进度 */
.analyzing__stage {
  position: relative;
  width: 244px;
  height: 244px;
  margin-top: clamp(22px, 5vh, 46px);
  display: grid;
  place-items: center;
}

.analyzing__comb {
  position: absolute;
  inset: -26px;
  width: calc(100% + 52px);
  height: calc(100% + 52px);
  color: rgba(165, 109, 28, 0.14);
  animation: slow-spin 46s linear infinite;
  pointer-events: none;
}

@keyframes slow-spin {
  to {
    transform: rotate(360deg);
  }
}

.analyzing__ring {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  padding: 7px;
  box-shadow: 0 26px 50px -30px rgba(150, 84, 48, 0.5);
  transition: background 0.12s linear;
}

.analyzing__ring-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: radial-gradient(circle at 50% 34%, var(--hb-surface) 0%, var(--hb-bg) 58%, var(--hb-warning-soft) 100%);
  box-shadow: inset 0 2px 10px rgba(255, 255, 255, 0.9), inset 0 -14px 26px rgba(190, 128, 88, 0.08);
}

.analyzing__label {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.2em;
  color: var(--honey-deep);
}

.analyzing__num {
  display: flex;
  align-items: baseline;
  margin-top: 5px;
  color: var(--ink);
}

.analyzing__num span {
  font-size: 60px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.02em;
}

.analyzing__num em {
  font-style: normal;
  font-family: var(--font-num);
  font-size: 16px;
  font-weight: 700;
  color: var(--rose);
  margin-left: 2px;
}

.analyzing__sub {
  margin-top: 4px;
  font-size: 10.5px;
  color: var(--muted);
  letter-spacing: 0.04em;
}

.analyzing__bee {
  position: absolute;
  right: 2px;
  top: 6px;
  width: 58px;
  height: 58px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: rgba(255, 250, 242, 0.9);
  box-shadow: 0 10px 20px -12px rgba(110, 62, 30, 0.5);
  backdrop-filter: blur(6px);
  animation: float-y 3.6s ease-in-out infinite;
}

.analyzing__bee.is-done {
  animation: none;
  transform: scale(1.04);
}

.analyzing__copy {
  position: relative;
  text-align: center;
  margin-top: 22px;
}

.analyzing__copy .eyebrow::before {
  display: none;
}

.analyzing__copy h1 {
  margin-top: 9px;
  font-size: clamp(22px, 6.2vw, 26px);
  line-height: 1.36;
  text-wrap: balance;
}

.analyzing__copy p {
  margin: 8px auto 0;
  max-width: 280px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--ink-3);
  transition: opacity 0.2s ease;
}

/* 演示进度声明：清楚但不刺眼 */
.analyzing__disclaimer {
  margin-top: 14px;
  padding: 8px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--hb-text-3);
  text-align: center;
}

/* 步骤 */
.analyzing__steps {
  width: 100%;
  margin-top: 22px;
  padding: 4px 15px;
  background: rgba(255, 253, 249, 0.86);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
  backdrop-filter: blur(8px);
}

.astep {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 0;
  opacity: 0.5;
  transition: opacity 0.3s ease;
}

.astep + .astep {
  border-top: 1px solid var(--line);
}

.astep.is-active,
.astep.is-done {
  opacity: 1;
}

.astep__mark {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: var(--muted);
  flex-shrink: 0;
  transition: all 0.25s ease;
}

.astep__mark em {
  font-style: normal;
  font-size: 10px;
  font-weight: 700;
}

.astep.is-done .astep__mark {
  background: var(--sage-soft);
  border-color: transparent;
  color: var(--sage-deep);
}

.astep.is-active .astep__mark {
  border-color: rgba(223, 91, 108, 0.4);
  background: var(--rose-soft);
}

.astep__pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--rose);
  box-shadow: 0 0 0 4px rgba(223, 91, 108, 0.16);
  animation: pulse-soft 1.1s ease-in-out infinite;
}

.astep__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.astep__text b {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
  white-space: nowrap;
}

.astep__text span {
  font-size: 10px;
  color: var(--muted);
  line-height: 1.45;
  /* 允许两行，避免 320px 下把「接入后：…」截成半句 */
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.astep__status {
  flex-shrink: 0;
  font-size: 9.5px;
  font-weight: 600;
  color: var(--sage-deep);
  white-space: nowrap;
}

.astep__status--now {
  color: var(--rose-deep);
}

/* 小贴士 */
.analyzing__tip {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  width: 100%;
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 16px;
  background: rgba(251, 240, 216, 0.72);
  color: var(--hb-warning-ink);
}

.analyzing__tip svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--honey-deep);
}

.analyzing__tip p {
  font-size: 10.8px;
  line-height: 1.6;
}

.tip-enter-active,
.tip-leave-active {
  transition: opacity 0.22s ease, transform 0.22s ease;
}

.tip-enter-from {
  opacity: 0;
  transform: translateY(5px);
}

.tip-leave-to {
  opacity: 0;
  transform: translateY(-5px);
}

.analyzing__foot {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 18px 20px 0;
  font-size: 9.5px;
  color: var(--faint);
  text-align: center;
}

.analyzing__foot svg {
  flex-shrink: 0;
}

@media (max-height: 700px) {
  .analyzing__stage {
    width: 208px;
    height: 208px;
    margin-top: 14px;
  }

  .analyzing__num span {
    font-size: 50px;
  }

  .analyzing__copy {
    margin-top: 16px;
  }

  .analyzing__steps {
    margin-top: 16px;
  }
}
</style>
