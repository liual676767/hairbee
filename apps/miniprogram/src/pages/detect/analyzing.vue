<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import { api, isRemoteMode, RemoteAnalysisError } from "@/services";
import type { AnalysisProgressEvent } from "@/services/types";
import { store } from "@/store";
import type { DiagnosisAnswers, ImageQuality } from "@/types";

const router = useRouter();
const progress = ref(0);
const stepIndex = ref(0);
const tipIndex = ref(0);
const finished = ref(false);
const failed = ref(false);
const failureTitle = ref("");
const failureText = ref("");
const missingServices = ref<string[]>([]);
const remoteStage = ref("");
let alive = true;
let raf = 0;
let tipTimer = 0;

const steps = [
  { title: "读取头皮照片", desc: "检查清晰度、光线与可见头皮区域" },
  { title: "识别头皮信号", desc: "对照出油、敏感、头屑、受损、扁塌五个维度" },
  { title: "匹配成分知识库", desc: "把结论翻译成你真正看得懂的成分语言" },
  { title: "生成专属报告", desc: "按匹配度排序前三款，并附上推荐依据" },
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
    const start = Date.now();
    const tick = (now: number) => {
      if (!alive) {
        resolve();
        return;
      }
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      progress.value = from + (to - from) * eased;
      if (t < 1) raf = setTimeout(tick, 16);
      else resolve();
    };
    raf = setTimeout(tick, 16);
  });

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

const buildAnswers = (): DiagnosisAnswers => ({ ...store.quizDraft });

/** 服务端状态 → 本地动画刻度（只用于展示节奏，不作为结果依据） */
const STEP_BY_STATE: Record<string, number> = {
  draft: 0,
  photos_ready: 0,
  ready: 0,
  blocked_config: 0,
  queued: 1,
  planning: 1,
  vision_analysis: 1,
  profile_building: 2,
  recommending: 2,
  content_generating: 3,
  completed: 4,
  completed_degraded: 4,
};

const syncFromSnapshot = (snapshot: any) => {
  if (!snapshot) return;
  const state = String(snapshot.state ?? "");
  remoteStage.value = String(snapshot.state_label ?? state);
  const mappedStep = STEP_BY_STATE[state];
  if (mappedStep !== undefined && mappedStep > stepIndex.value && !finished.value) {
    stepIndex.value = Math.min(mappedStep, steps.length - 1);
  }
  const serverPercent = Number(snapshot.progress?.percent);
  if (Number.isFinite(serverPercent) && serverPercent > progress.value && !finished.value) {
    progress.value = Math.max(progress.value, serverPercent);
  }
};

const failWith = (title: string, message: string, services: string[] = []) => {
  failed.value = true;
  finished.value = false;
  failureTitle.value = title;
  failureText.value = message;
  missingServices.value = services;
};

const runRemote = async (answers: DiagnosisAnswers, hasPhoto: boolean, photoQuality: ImageQuality) => {
  const photos = store.photos
    .filter((item) => !item.isSample && (item.tempFilePath || item.dataUrl))
    .map((item) => ({
      viewType: item.viewType ?? ("top" as const),
      filePath: item.tempFilePath,
      dataUrl: item.dataUrl,
      name: item.name,
    }));
  if (photos.length === 0) {
    failWith("缺少照片", "远端分析需要至少 2 张真实照片（头顶发缝 + 前额发际线），请返回重新拍摄。");
    return;
  }
  stepIndex.value = 1;
  try {
    await api.submitAnalysis({
      answers,
      hasPhoto,
      photoQuality,
      photos,
      onProgress: (event: AnalysisProgressEvent) => {
        syncFromSnapshot(event.snapshot);
        if (event.stage === "photos" && event.photoTotal) {
          remoteStage.value = `上传照片 ${Math.min((event.photoIndex ?? 0) + 1, event.photoTotal)} / ${event.photoTotal}`;
        } else if (event.stage === "questionnaire") {
          remoteStage.value = "提交问卷";
        } else if (event.stage === "start") {
          remoteStage.value = "启动多智能体分析";
        }
      },
    });
    if (!alive) return;
    await tween(100, 420);
    stepIndex.value = 4;
    finished.value = true;
    await wait(680);
    // reportFromAnalysis 已写入 fxm:lastAnalysisId，报告页按该 id 取真实报告；
    // 这里不把 analysis id 当作个人中心 report id 传过去（两者不同源）
    if (alive) router.replace({ path: "/report", query: { fresh: "1" } });
  } catch (err) {
    if (!alive) return;
    if (err instanceof RemoteAnalysisError) {
      const title =
        err.state === "blocked_config"
          ? "分析未开始：AI 模型服务待接入"
          : err.code === "ANALYSIS_TIMEOUT"
            ? "分析仍未完成"
            : "分析未完成";
      failWith(title, err.message, err.missingServices);
      return;
    }
    failWith("分析失败", err instanceof Error ? err.message : "远端分析失败，请稍后重试");
  }
};

const runMock = async (answers: DiagnosisAnswers, hasPhoto: boolean, photoQuality: ImageQuality) => {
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

const run = async () => {
  const answers = buildAnswers();
  const photo = store.photo;
  const hasPhoto = Boolean(photo);
  const photoQuality: ImageQuality = hasPhoto ? (photo?.quality ?? "fair") : "questionnaire_only";
  if (isRemoteMode) {
    await runRemote(answers, hasPhoto, photoQuality);
    return;
  }
  await runMock(answers, hasPhoto, photoQuality);
};

const retry = () => {
  failed.value = false;
  failureText.value = "";
  failureTitle.value = "";
  missingServices.value = [];
  progress.value = 0;
  stepIndex.value = 0;
  finished.value = false;
  run();
};

const goBack = () => router.replace("/detect/photo");

onMounted(() => {
  tipTimer = setInterval(() => {
    tipIndex.value = (tipIndex.value + 1) % tips.length;
  }, 1900);
  run();
});

onBeforeUnmount(() => {
  alive = false;
  clearTimeout(raf);
  clearInterval(tipTimer);
});

const headline = computed(() => {
  if (failed.value) return failureTitle.value || "这次分析没有完成";
  if (finished.value) return "你的专属报告，已经写好。";
  return "小蜜正在读你的头皮信号…";
});

const subline = computed(() => {
  if (failed.value) return "以下是服务端返回的原始状态，未做任何修饰";
  if (finished.value) return "综合状态、五项信号、成分方向与优选产品都已整理完毕。";
  if (isRemoteMode && remoteStage.value) return `服务端状态：${remoteStage.value}`;
  return stepCopy.value.desc;
});
</script>

<template>
  <view class="page analyzing">
    <view class="analyzing__top">
      <BeeAvatar :size="34" ring />
      <text class="analyzing__brand">发小蜜 <text>AI HAIR ANALYSIS</text></text>
    </view>

    <view class="analyzing__main">
      <!-- 环形进度 -->
      <view class="analyzing__stage">
        <image class="analyzing__comb" src="/static/icons/decor-comb-rose.png" mode="aspectFit" />
        <view class="analyzing__ring" :style="ringStyle">
          <view class="analyzing__ring-inner">
            <text class="analyzing__label">{{ failed ? "未完成" : finished ? "分析完成" : "分析中" }}</text>
            <view class="analyzing__num">
              <text class="num">{{ percent }}</text><text>%</text>
            </view>
            <text class="analyzing__sub">{{ failed ? "查看原始状态" : finished ? "报告已生成" : "请稍候片刻" }}</text>
          </view>
        </view>
        <view class="analyzing__bee" :class="{ 'is-done': finished, 'is-failed': failed }">
          <BeeAvatar :size="52" ring />
        </view>
      </view>

      <view class="analyzing__copy">
        <text class="eyebrow">{{ failed ? "Not completed" : finished ? "All set" : "Reading your scalp" }}</text>
        <view class="display">{{ headline }}</view>
        <view>{{ subline }}</view>
        <view v-if="failed" class="analyzing__error">
          <text class="analyzing__error-raw">{{ failureText }}</text>
          <text v-if="missingServices.length" class="analyzing__error-raw">缺失服务：{{ missingServices.join("、") }}</text>
          <view class="analyzing__error-actions">
            <view class="btn btn--ghost btn--sm" @tap="retry">重新检查</view>
            <view class="btn btn--primary btn--sm" @tap="goBack">返回拍照</view>
          </view>
        </view>
      </view>

      <!-- 步骤清单 -->
      <view v-if="!failed" class="analyzing__steps">
        <view
          v-for="(item, index) in steps"
          :key="item.title"
          class="astep"
          :class="{ 'is-done': index < stepIndex, 'is-active': index === stepIndex }"
        >
          <text class="astep__mark">
            <HbIcon name="check" v-if="index < stepIndex" :size="13"   />
            <text v-else-if="index === stepIndex" class="astep__pulse"></text>
            <text v-else class="num">{{ index + 1 }}</text>
          </text>
          <view class="astep__text">
            <text>{{ item.title }}</text>
            <text>{{ item.desc }}</text>
          </view>
          <text v-if="index < stepIndex" class="astep__status">完成</text>
          <text v-else-if="index === stepIndex" class="astep__status astep__status--now">{{ finished ? "完成" : "进行中" }}</text>
        </view>
      </view>

      <!-- 小贴士 -->
      <view v-if="!failed" class="analyzing__tip">
        <HbIcon name="sparkles" :size="14"   />
        
          <view :key="tipIndex">{{ tips[tipIndex] }}</view>
        
      </view>
    </view>

    <view class="analyzing__foot">
      <HbIcon name="shield-check" :size="13"   />
      <text>{{ isRemoteMode ? "远端分析由服务端多智能体执行；报告仅供日常护理参考，不构成医疗诊断" : "报告由 AI 辅助生成，仅供日常护理参考，不构成医疗诊断" }}</text>
    </view>
  </view>
</template>

<style scoped>
.analyzing {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  padding-bottom: 22px;
  overflow: hidden;
  background:
    radial-gradient(90% 55% at 50% 0%, #ffe6d8 0%, rgba(255, 230, 216, 0) 62%),
    radial-gradient(70% 45% at 100% 100%, #fbe2b9 0%, rgba(251, 226, 185, 0) 62%),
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


.analyzing__stage {
  position: relative;
  width: 244px;
  height: 244px;
  margin-top: 30px;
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
  background: radial-gradient(circle at 50% 34%, #fffdf8 0%, #fff6ec 58%, #f9e7d6 100%);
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
  font-size: 30px;
  line-height: 1.36;

}

.analyzing__copy p {
  margin: 8px auto 0;
  max-width: 280px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--ink-3);
  transition: opacity 0.2s ease;
}


.analyzing__steps {
  width: 100%;
  margin-top: 22px;
  padding: 4px 15px;
  background: rgba(255, 253, 249, 0.86);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);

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
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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


.analyzing__tip {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  width: 100%;
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 16px;
  background: rgba(251, 240, 216, 0.72);
  color: #7a5418;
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



.analyzing__error {
  margin: 14px auto 0;
  max-width: 320px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  text-align: left;
  padding: 12px 14px;
  border-radius: 16px;
  background: rgba(255, 244, 235, 0.9);
  border: 1px solid rgba(217, 87, 107, 0.22);
}

.analyzing__error-raw {
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--ink-3);
  word-break: break-all;
}

.analyzing__error-actions {
  display: flex;
  gap: 8px;
  margin-top: 6px;
}

.analyzing__bee.is-failed {
  animation: none;
  filter: grayscale(0.35);
}

</style>

