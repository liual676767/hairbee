<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount } from "vue";
import { useRouter } from "vue-router";
import { Check } from "lucide-vue-next";
import { api } from "@/services";
import { store, saveQuizAnswer, clearQuizDraft } from "@/store";
import type { DiagnosisQuestion, DiagnosisAnswers } from "@/types";
import Lab from "./detection/Lab.vue";
import BeeAction from "@/components/atelier/BeeAction.vue";
import { confirmQuiz } from "./detection/run";

const agreed = ref(false);
const router = useRouter();
const questions = ref<DiagnosisQuestion[]>([]);
const index = ref(0),
  error = ref(""),
  editing = ref(false),
  resetting = ref(false);
const current = computed(() => questions.value[index.value]);
const total = computed(() => questions.value.length);
const answer = (q: DiagnosisQuestion) =>
  q.options.find((o) => o.value === store.quizDraft[q.id]);
const count = computed(() => questions.value.filter(answer).length);
let timer = 0;
async function resume() {
  error.value = "";
  try {
    const { questions: list } = await api.getQuestionnaire();
    if (!list.length) throw Error();
    questions.value = list;
    const missing = list.findIndex((q) => !answer(q));
    index.value = missing < 0 ? list.length : missing;
  } catch {
    error.value = "题目加载失败，请检查网络后重试。";
  }
}
onMounted(resume);
onBeforeUnmount(() => clearTimeout(timer));
function go(to: number) {
  clearTimeout(timer);
  resetting.value = false;
  error.value = "";
  if (to < 0) {
    router.push("/detect/photo");
    return;
  }
  index.value = to;
  window.scrollTo(0, 0);
}
function next() {
  if (!current.value || !answer(current.value)) return;
  go(editing.value ? total.value : index.value + 1);
  editing.value = false;
}
function choose(q: DiagnosisQuestion, value: string) {
  if (q !== current.value) return;
  saveQuizAnswer(q.id, value);
  clearTimeout(timer);
  timer = window.setTimeout(next, 340);
}
function clearTimeoutForReset() {
  clearTimeout(timer);
  resetting.value = true;
}
function restart() {
  clearQuizDraft();
  editing.value = false;
  go(0);
}
function analyze() {
  if(api.mode==="remote" && !agreed.value) return;
  const values: DiagnosisAnswers = {};
  for (const q of questions.value) {
    const opt = answer(q);
    if (!opt) {
      go(questions.value.indexOf(q));
      return;
    }
    values[q.id] = opt.value;
  }
  if (!confirmQuiz(values)) {
    error.value = "上一份请求尚未结束，请稍后再试。";
    return;
  }
  router.push("/detect/analyzing");
}
const positions: Record<string, string> = {
  none: "0 50%",
  occasional: "100% 50%",
  frequent: "0 100%",
  large_flakes: "100% 100%",
};
</script>
<template>
  <Lab :phase="2">
    <section class="quiz">
      <div v-if="!total" role="status">
        {{ error || "正在读取问卷…" }}
        <button v-if="error" class="link" @click="resume">重新加载</button>
      </div>
      <template v-else>
        <div class="row">
          <span class="kicker">HAIR PROFILE</span
          ><small>已答 {{ count }} / {{ total }}</small>
        </div>
        <div class="track">
          <i :style="{ width: (100 * count) / total + '%' }" />
        </div>
        <Transition name="turn" mode="out-in">
          <div v-if="current" :key="current.id">
            <div class="topic">0{{ index + 1 }}　/　{{ current.eyebrow }}</div>
            <h1 aria-live="polite">{{ current.title }}</h1>
            <p>
              {{ current.description }}
              {{ current.id === "dandruff" ? "下图为 AI 示意。" : "" }}
            </p>
            <div class="options">
              <button
                v-for="(o, i) in current.options"
                :key="o.value"
                :aria-pressed="answer(current)?.value === o.value"
                @click="choose(current, o.value)"
              >
                <i
                  v-if="current.id === 'dandruff' && positions[o.value]"
                  class="example"
                  :style="{ backgroundPosition: positions[o.value] }"
                />
                <b v-else>{{ String.fromCharCode(65 + i) }}</b>
                <span
                  >{{ o.label }}<small v-if="o.hint">{{ o.hint }}</small></span
                >
                <Check v-if="answer(current)?.value === o.value" :size="20" />
              </button>
            </div>
            <div class="row">
              <button
                class="link"
                @click="
                  go(editing ? total : index - 1);
                  editing = false;
                "
              >
                {{ editing ? "返回核对" : index ? "上一题" : "返回拍摄" }}
              </button>
              <BeeAction :disabled="!answer(current)" @click="next">{{
                editing || index === total - 1 ? "核对答案" : "下一题"
              }}</BeeAction>
            </div>
          </div>
          <div v-else key="review">
            <h1>核对你的答案</h1>
            <p class="note">
              {{
                store.photo
                  ? "已附照片 · " + store.photo.qualityLabel
                  : "仅使用问卷，未附照片"
              }}　<RouterLink class="link" to="/detect/photo"
                >调整照片</RouterLink
              >
            </p>
            <button
              class="review"
              v-for="(q, i) in questions"
              :key="q.id"
              @click="
                go(i);
                editing = true;
              "
            >
              <small>{{ q.eyebrow }}</small
              ><span>{{ answer(q)?.label }}</span
              ><small>修改</small>
            </button>
            <p role="alert" v-if="error">{{ error }}</p>
            <p class="note">
              {{
                api.mode === "mock"
                  ? "本地规则生成演示报告，不进行头皮识别。"
                  : "本服务仅用于日常洗护参考，不能代替医疗诊断。"
              }}
            </p>
            <label v-if="api.mode==='remote'"><input type="checkbox" v-model="agreed"/> 同意处理本次问卷，交外部文本模型分析，并在账户保存结果。可在个人中心撤回授权。</label>
            <div class="row">
              <button class="link" @click="go(total - 1)">上一题</button
              ><BeeAction :disabled="api.mode==='remote' && !agreed" @click="analyze">确认并开始分析</BeeAction>
            </div>
          </div>
        </Transition>
        <div class="row footer" v-if="!resetting">
          <small>答案暂存在本机，可继续作答</small
          ><button class="link" @click="clearTimeoutForReset">重新作答</button>
        </div>
        <div class="row" v-else>
          <small>清空本次答案？</small
          ><button class="link" @click="resetting = false">保留</button
          ><button class="link" @click="restart">确认清空</button>
        </div>
      </template>
    </section>
  </Lab>
</template>
<style scoped src="./detection/page.css"></style>
<style scoped>
.quiz {
  max-width: 760px;
  margin: auto;
  padding: clamp(24px, 5vh, 64px) 0;
}
.row,
.review,
.options button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.track {
  height: 3px;
  background: var(--bee-rule);
  margin: 14px 0 32px;
}
.track i {
  display: block;
  background: var(--bee-gold);
  height: 100%;
  transition: width 0.4s var(--bee-ease);
}
.topic {
  color: var(--bee-bronze);
  font-size: 14px;
}
h1 {
  font-size: clamp(24px, 3vw, 40px);
}
.options {
  margin: 22px 0;
  display: grid;
  gap: 10px;
}
.options button,
.review {
  width: 100%;
  text-align: left;
  color: inherit;
}
.options button {
  justify-content: start;
  border: 1px solid var(--bee-rule);
  border-radius: 6px;
  background: white;
  min-height: 70px;
  padding: 10px 18px;
  transition:
    background 0.18s,
    transform 0.18s;
}
.options button:active {
  transform: scale(0.985);
}
.options button[aria-pressed="true"],
.options button:focus-visible {
  background: var(--bee-sand);
  border-color: var(--bee-gold);
}
.options svg {
  margin-left: auto;
  flex: none;
}
.options b {
  font: italic 23px Georgia;
  color: var(--bee-bronze);
  width: 38px;
}
.options small {
  display: block;
}
.example {
  width: 85px;
  flex: none;
}
.review {
  border-bottom: 1px solid var(--bee-rule);
  min-height: 48px;
}
.review small {
  flex: none;
}
.review small:last-child {
  color: var(--bee-bronze);
}
.review + .note,
.footer {
  margin-top: 16px;
}
.turn-enter-active,
.turn-leave-active {
  transition: all 0.18s var(--bee-ease);
}
.turn-enter-from {
  opacity: 0;
  transform: translateY(10px);
}
.turn-leave-to {
  opacity: 0;
  transform: translateY(-8px);
}
@media (max-width: 600px) {
  .options button {
    padding: 8px 12px;
    min-height: 62px;
  }
  .options b {
    width: 24px;
  }
  .track {
    margin-bottom: 20px;
  }
  .example {
    width: 70px;
  }
  .review {
    font-size: 14px;
  }
}
</style>
