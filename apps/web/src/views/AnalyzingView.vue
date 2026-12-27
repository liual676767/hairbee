<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from "vue";
import { useRouter } from "vue-router";
import { Check } from "lucide-vue-next";
import { api } from "@/services";
import { store, setPhoto, clearQuizDraft } from "@/store";
import BeeAction from "@/components/atelier/BeeAction.vue";
import Lab from "./detection/Lab.vue";
import MicroScene from "./detection/MicroScene.vue";
import { submit, takeConfirmation } from "./detection/run";
import { cancelAnalysis } from "@/services/httpAdapter";
const router = useRouter();
const mock = api.mode === "mock";
const answers = takeConfirmation();
const photo = store.photo;
const steps = mock
  ? [
      ["数据整理", "核对已确认的问卷与照片选择。"],
      [
        "图像特征分析",
        photo ? "仅参考本机画质检查，不识别头皮。" : "未附照片，跳过图像步骤。",
      ],
      ["问卷偏好分析", "演示如何整理洗护习惯与预算偏好。"],
      ["洗护知识检索", "演示成分与护理目标的关联。"],
      ["商品匹配", "演示按问卷规则排列示例商品。"],
      ["个性化报告生成", "根据本次答案生成本地演示报告。"],
    ]
  : [
      ["数据整理", "核对本次提交内容。"],
      ["等待服务端报告", "接口未提供分步状态。取消须等待服务器确认。"],
      ["已收到报告", "正在打开报告。"],
    ];
const step = ref(0),
  error = ref(""),
  done = ref(false),
  posting = ref(false),
  offline = ref(!navigator.onLine);
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const title = computed(() =>
  done.value ? "报告已生成" : error.value ? "分析已暂停" : steps[step.value][0],
);
let version = 0,
  timer = 0,
  deadline = 0;
function stop() {
  version++;
  clearTimeout(timer);
  clearTimeout(deadline);
}
async function cancel() {
  stop();
  if(!mock && posting.value) {
    try { await cancelAnalysis() }
    catch { error.value="取消未获确认，请检查网络与历史任务"; posting.value=false; return }
  }
  router.replace("/detect/quiz");
}
function network() {
  offline.value = !navigator.onLine;
}
function resume() {
  network();
  if (document.hidden) return;
  if (done.value) router.replace("/report?fresh=1");
  else if (mock && !posting.value && !error.value) schedule();
}
function schedule() {
  clearTimeout(timer);
  if (document.hidden) return;
  timer = window.setTimeout(
    () => {
      if (document.hidden) return;
      if (step.value < steps.length - 1) {
        step.value++;
        schedule();
      } else void request();
    },
    reduced.matches ? 180 : step.value === 1 && !photo ? 620 : 1050,
  );
}
function start() {
  if (!answers) {
    cancel();
    return;
  }
  stop();
  error.value = "";
  step.value = 0;
  if (mock) schedule();
  else {
    step.value = 1;
    void request();
  }
}
async function request() {
  if (!answers) return;
  if (!mock && !navigator.onLine) {
    error.value = "网络已断开，请联网后重试。";
    return;
  }
  const id = version;
  posting.value = true;
  deadline = window.setTimeout(
    () => {
      if (id !== version) return;
      error.value = "等待超时。重试会继续等待未结束的请求。";
      posting.value = false;
    },
    mock ? 10000 : 110000,
  );
  try {
    await submit(answers);
    if (id !== version) return;
    clearTimeout(deadline);
    if (!mock) clearQuizDraft();
    setPhoto(null);
    error.value = "";
    done.value = true;
    step.value = steps.length - 1;
    timer = window.setTimeout(resume, reduced.matches ? 0 : 680);
  } catch (e) {
    if (id !== version) return;
    clearTimeout(deadline);
    posting.value = false;
    error.value =
      !navigator.onLine && !mock
        ? "网络已断开，请恢复连接后重试。"
        : e instanceof Error
          ? e.message
          : "请求失败，请稍后重试。";
  }
}
onMounted(() => {
  document.addEventListener("visibilitychange", resume);
  window.addEventListener("online", network);
  window.addEventListener("offline", network);
  start();
});
onBeforeUnmount(() => {
  stop();
  document.removeEventListener("visibilitychange", resume);
  window.removeEventListener("online", network);
  window.removeEventListener("offline", network);
});
</script>
<template>
  <Lab :phase="3">
    <div class="lab-grid" :class="{ complete: done }">
      <MicroScene
        :step="mock ? step : done ? 5 : 0"
        :paused="!!error || done"
      />
      <section>
        <div class="kicker">
          {{ mock ? "模拟分析　/　DEMO" : "远端分析　/　LIVE" }}
        </div>
        <div aria-live="polite">
          <h1 :key="title">{{ title }}</h1>
          <p v-if="error" role="alert">{{ error }}</p>
          <p v-else>{{ done ? "正在打开你的发质报告…" : steps[step][1] }}</p>
        </div>
        <ol>
          <li
            v-for="([label], i) in steps"
            :key="label"
            :aria-current="i === step ? 'step' : undefined"
          >
            <b>0{{ i + 1 }}</b
            >{{ label }}
            <span v-if="mock && i === 1 && !photo">跳过</span>
            <Check v-else-if="done || i < step" :size="17" />
            <i v-else-if="i === step && !error" />
          </li>
        </ol>
        <p v-if="!mock && offline" role="alert">网络连接已断开</p>
        <p v-if="mock" class="note">
          画面为流程演示，报告来自问卷规则，无真实视觉识别。
        </p>
        <div v-if="!done" class="actions">
          <BeeAction v-if="error" @click="start">重试</BeeAction>
          <button v-if="!mock || !posting" class="link" @click="cancel">
            {{ error ? "返回问卷" : mock ? "取消分析" : "取消请求并返回问卷" }}
          </button>
          <small v-else>正在保存报告…</small>
        </div>
      </section>
    </div>
  </Lab>
</template>
<style scoped src="./detection/page.css"></style>
<style scoped>
.lab-grid {
  transition:
    opacity 0.6s,
    transform 0.6s var(--bee-ease);
}
.complete {
  transform: translateY(-6px);
  opacity: 0.76;
}
h1 {
  animation: reveal 0.4s var(--bee-ease);
}
@keyframes reveal {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
}
ol {
  margin: 26px 0 18px;
}
li {
  position: relative;
  display: flex;
  align-items: center;
  gap: 20px;
  min-height: clamp(44px, 6svh, 68px);
  border-top: 1px solid var(--bee-rule);
  color: var(--bee-muted);
  transition:
    padding 0.4s,
    background 0.4s;
}
li[aria-current] {
  padding: 0 14px;
  background: var(--bee-sand);
  color: var(--bee-ink);
  font-weight: 600;
}
b {
  font: italic 19px Georgia;
  color: var(--bee-bronze);
}
li span,
li svg,
li i {
  margin-left: auto;
  color: var(--bee-bronze);
  font-size: 13px;
}
li i {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--bee-gold);
  animation: breathe 1s infinite alternate;
}
@keyframes breathe {
  to {
    opacity: 0.35;
  }
}
@media (max-width: 960px) {
  .lab-grid {
    gap: 18px;
    padding-top: 18px;
  }
  ol {
    margin: 14px 0;
  }
  li {
    min-height: clamp(33px, 4.8svh, 48px);
  }
  .actions {
    margin: 4px 0;
  }
  h1 {
    font-size: 26px;
    margin: 6px 0;
  }
  .note {
    font-size: 12px;
  }
}
</style>
