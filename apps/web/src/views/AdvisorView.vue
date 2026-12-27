<script setup lang="ts">
import { computed, nextTick, onMounted, onBeforeUnmount, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { ArrowRight, ArrowUp, CalendarDays, ChevronRight, FileText, FlaskConical, RotateCcw, ShieldCheck, Sparkles } from "lucide-vue-next";
import BeeMark from "@/components/atelier/BeeMark.vue";
import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import { getStoredUser } from "@/services/session";
import { request } from "@/services/http";
import { api } from "@/services";
import { getActiveReport } from "@/store";
import { toast } from "@/composables/useToast";
import type { ChatMessage } from "@/types";
import type { ProductDetailResult } from "@/services/types";

const router = useRouter();
const draft = ref("");
const loading = ref(true);
const anchor = ref<HTMLElement | null>(null);
const chatProducts = reactive<Record<string, ProductDetailResult>>({});

const phase = ref<'waiting'|'listening'|'thinking'|'replying'|'done'|'error'>('waiting');
const label = computed(() => ({waiting:'等待',listening:'倾听',thinking:'思考',replying:'回复',done:'完成',error:'异常'})[phase.value]);
const lastQuestion = ref('');

const copy = async (text:string) => { try { await navigator.clipboard.writeText(text); toast('已复制', 'success'); } catch { toast('复制失败，请手动选择文字', 'warn'); } };
let active=true, generation=0;
const stop = () => { generation++; typing.value=false; phase.value='done'; };
onBeforeUnmount(()=>{active=false;stop();});


const localMessages = ref<ChatMessage[]>([]);
const sessions = ref<ChatMessage[][]>([]);
const historyOpen = ref(false);
const saved = ref<{id:string;updated_at:string;count:number}[]>([]);
const savedPage = ref(1);
const hasMore = ref(false);
const sessionStorageKey = () => "fxm:advisor:session:"+(getStoredUser()?.id || "guest");
async function showSaved(page=1){
  if(typing.value||loading.value)return;
  loading.value=true;
  try{
    const result=await request<{items:typeof saved.value;more:boolean}>("GET","/advisor/sessions",{query:{page}});
    saved.value=result.items;hasMore.value=result.more;savedPage.value=page;
    historyOpen.value=true;
  }catch{toast("读取会话失败，请重试","warn")}
  finally{loading.value=false}
}
async function selectSaved(id:string){
  if(typing.value||loading.value)return;
  sessionStorage.setItem(sessionStorageKey(),id);
  localMessages.value=[];lastQuestion.value="";draft.value="";historyOpen.value=false;
  await loadMessages();
}
const messages = computed(() => localMessages.value);
const typing = ref(false);
const report = computed(() => getActiveReport());
const quickPrompts = ["为什么给我推荐这款？", "头皮出油快怎么办？", "帮我安排这周的洗护"];
const starters = [
  { title: "读懂我的报告", q: "我的得分是怎么来的？", icon: FileText, tone: "honey" },
  { title: "搞懂一个成分", q: "水杨酸适合我吗？", icon: FlaskConical, tone: "sage" },
  { title: "排好一周洗护", q: "帮我安排这周的洗护", icon: CalendarDays, tone: "rose" },
];

const scrollToBottom = async (smooth = true) => {
  await nextTick();
  anchor.value?.scrollIntoView({ behavior: smooth && document.documentElement.dataset.motion !== "lite" ? "smooth" : "auto", block: "end" });
};

const ensureProducts = async (ids: string[] = []) => {
  const missing = ids.filter((id) => id && !chatProducts[id]);
  if (missing.length === 0) return;
  await Promise.all(
    missing.map(async (id) => {
      try {
        chatProducts[id] = await api.getProduct(id);
      } catch {
        // 忽略单个商品加载失败
      }
    }),
  );
};

const loadFailed=ref(false);
async function loadMessages() {
  loading.value=true;
  loadFailed.value=false;
  try {
    if (api.mode === "remote") {
      const res=await api.listMessages();
      if (!active) return;
      localMessages.value=res.messages;
      await ensureProducts(res.messages.flatMap(m=>m.productIds ?? []));
    }
  } catch { loadFailed.value=true; }
  finally { loading.value=false; }
  if (active && localMessages.value.length) await scrollToBottom(false);
}
onMounted(loadMessages);

const makeUserMessage = (text: string): ChatMessage => ({
  id: `u-${Date.now()}-${Math.floor(Math.random() * 900 + 100)}`,
  role: "user",
  text,
  createdAt: new Date().toISOString(),
});

const send = async (preset?: string) => {
  const text = (preset ?? draft.value).trim();
  if (!text || typing.value || loading.value) return;
  const token=++generation;
  if (text.length > 300) {
    toast("一次说重点就好，小蜜一次最多读 300 字", "warn");
    return;
  }
  draft.value = "";
  lastQuestion.value=text; phase.value="thinking";
  localMessages.value.push(makeUserMessage(text));
  typing.value = true;
  await scrollToBottom();
  if(token!==generation) return;
  try {
    const { reply } = await api.sendAdvisorMessage(text);
    if (token!==generation) return;
    await ensureProducts(reply.productIds ?? []);
    if(token!==generation) return;
    const full=reply.text;
    if (!full.trim()) throw new Error("未收到回复，请重试");
    const shown={...reply,text:''};
    localMessages.value.push(shown);
    phase.value='replying';
    if (document.documentElement.dataset.motion === "lite" || document.hidden) localMessages.value[localMessages.value.length-1]={...shown,text:full};
    else for(let i=0;i<full.length;i+=4) {
      if(token!==generation) return;
      if(document.hidden) i=full.length;
      shown.text=full.slice(0,i+4);
      localMessages.value[localMessages.value.length-1]={...shown};
      await new Promise(resolve=>setTimeout(resolve,20));
    }
    if(token===generation) phase.value='done';
  } catch (err) {
    if(token!==generation) return;
    phase.value="error"; toast(err instanceof Error ? err.message : "小蜜暂时走神了，请再试一次", "warn");
  } finally {
    if(token===generation) {
      typing.value = false;
      await scrollToBottom();
    }
  }
};

import {deleteRemoteChat} from "@/services/httpAdapter";
async function removeConversation(){
  if(typing.value || loading.value || !confirm("删除当前服务端会话及本页消息？"))return;
  try {
    await deleteRemoteChat();
    sessionStorage.removeItem(sessionStorageKey());
    historyOpen.value=false;saved.value=[];
    localMessages.value=[];
    lastQuestion.value="";
    toast("当前会话已删除","success");
  } catch { toast("删除未确认，请稍后重试","warn"); }
}
const clearChat = async () => {
  if (typing.value||loading.value) return;
  historyOpen.value=false;draft.value="";
  if (api.mode==="mock" && localMessages.value.length) sessions.value.unshift(localMessages.value.map(m=>({...m})));
  if(api.mode==="remote") sessionStorage.removeItem("fxm:advisor:session:"+(getStoredUser()?.id || "guest"));
  localMessages.value = [];
  lastQuestion.value=""; phase.value="waiting";
  toast("已开启新对话", "success");
  await scrollToBottom(false);
};

const openProduct = (id: string) => router.push(`/product/${id}`);
const goIngredients = () => router.push("/ingredients");
const goReport = () => router.push("/report");
</script>

<template>
  <div class="page advisor">
    <PageHeader title="AI 洗护顾问" eyebrow="Xiaomi · Hair Concierge" fallback="/report">
      <template #right>
        <span class="advisor-online advisor-online--rule"><i></i>{{ api.mode === "mock" ? "规则回复（演示）" : "远端服务" }}</span>
        <button type="button" class="icon-btn" aria-label="开启新对话" @click="clearChat">
          <RotateCcw :size="16" :stroke-width="1.9" />
        </button>
      </template>
    </PageHeader>

    <section class="bee-assistant" :class="`state-${phase}`" aria-live="polite"><BeeMark /><div><small>HAIR CONCIERGE</small><h1>你好，我是小蜜</h1><p>当前状态：{{ label }}</p></div></section>
    <div class="advisor-tools"><button v-if="api.mode==='remote'" @click="removeConversation">删除当前对话</button><button v-if="api.mode==='remote'" :disabled="typing||loading" @click="historyOpen ? historyOpen=false : showSaved()">历史会话</button><button v-else @click="historyOpen=!historyOpen">本次会话历史 ({{ sessions.length }})</button><button v-if="typing" @click="stop">停止展示</button><button v-if="lastQuestion && !typing" @click="send(lastQuestion)">重新生成 / 重试</button></div>
    <div v-if="historyOpen && api.mode==='remote'" class="advisor-tools">
      <span v-if="!saved.length">暂无已保存的会话</span>
      <button v-for="(item,i) in saved" :key="item.id" :disabled="typing||loading" @click="selectSaved(item.id)">
        会话 {{(savedPage-1)*20+i+1}} · {{new Date(item.updated_at).toLocaleString()}} · {{item.count}} 条
      </button>
      <button v-if="savedPage>1" @click="showSaved(savedPage-1)">上一页</button>
      <button v-if="hasMore" @click="showSaved(savedPage+1)">下一页</button>
    </div>
    <div v-else-if="historyOpen" class="advisor-tools"><button v-for="(session,i) in sessions" :key="i"  :disabled="typing" @click="localMessages=session.map(m=>({...m})); lastQuestion=''; historyOpen=false">会话 {{ i+1 }} · {{ session.length }} 条</button><span v-if="!sessions.length">暂无历史会话</span></div>
    <!-- 显式声明：AGENTS.md 硬要求，必须文字说明当前为规则回复 -->
    <section class="advisor-disclosure page-pad" aria-label="服务状态说明">
      <div class="advisor-disclosure__inner">
        <Sparkles :size="15" :stroke-width="2" />
        <div>
          <b>{{ api.mode === "mock" ? "当前为规则回复（演示），未接入大模型" : "远端接口模式" }}</b>
          <p>
            {{ api.mode === "mock" ? "小蜜按关键词规则与本地演示数据组织回答，不是大模型生成。" : "服务端按会话保存最近 20 条成功对话消息，可在历史会话中切换并删除。" }} 接口返回完整回复后逐字展示，并非网络流式传输。停止仅中止展示，不能取消服务端请求。
          </p>
        </div>
      </div>
    </section>

    <button v-if="loadFailed" class="btn" @click="loadMessages">会话读取失败，点击重试</button>
    <p v-if="!report && api.mode==='mock'" class="page-pad">尚未完成问卷，回答仅使用示例数据。</p>
    <!-- 报告上下文 -->
    <button v-if="report" type="button" class="ctx page-pad" @click="goReport">
      <div class="ctx__card">
        <BeeAvatar :size="30" ring />
        <div class="ctx__text">
          <span>当前关联的本机问卷（演示）</span>
          <b>{{ report.title }} · 综合状态 {{ report.score }} 分</b>
        </div>
        <ChevronRight :size="16" :stroke-width="2" />
      </div>
    </button>

    <!-- 对话 -->
    <main class="chat" aria-live="polite">
      <div v-if="loading" class="chat-loading">
        <span></span><span></span><span></span>
      </div>

      <template v-else>
        <div class="chat__date"><span>本页临时对话</span></div>

        <div
          v-for="message in messages"
          :key="message.id"
          class="msg"
          :class="`msg--${message.role}`"
        >
          <BeeAvatar v-if="message.role === 'assistant'" :size="32" ring class="msg__avatar" />

          <div class="msg__col">
            <div class="msg__bubble">
              <p class="msg__text">{{ message.text }}</p><button v-if="message.role === 'assistant' && message.text" class="copy-reply" @click="copy(message.text)">复制内容</button>

              <!-- 商品卡 -->
              <div v-if="message.productIds?.length" class="msg__products">
                <button
                  v-for="pid in message.productIds"
                  :key="pid"
                  type="button"
                  class="chatp"
                  @click="openProduct(pid)"
                >
                  <template v-if="chatProducts[pid]">
                    <span class="chatp__visual">
                      <ProductVisual :product="chatProducts[pid].product" variant="mini" />
                    </span>
                    <span class="chatp__main">
                      <em>{{ api.mode === "mock" ? "演示商品 · " : "" }}{{ chatProducts[pid].product.brand }}</em>
                      <b>{{ chatProducts[pid].product.name }}</b>
                      <span class="chatp__meta">
                        <i class="num">¥{{ chatProducts[pid].product.price }}</i>
                        <small>匹配 {{ chatProducts[pid].fitScore }}%</small>
                      </span>
                    </span>
                    <ChevronRight :size="15" :stroke-width="2" class="chatp__chev" />
                  </template>
                  <template v-else>
                    <span class="chatp__main"><b>查看推荐商品</b></span>
                    <ChevronRight :size="15" :stroke-width="2" class="chatp__chev" />
                  </template>
                </button>
              </div>

              <!-- 成分入口 -->
              <button v-if="message.ingredientIds?.length" type="button" class="msg__ing" @click="goIngredients">
                <FlaskConical :size="14" :stroke-width="2" />
                去成分速查看完整解读
                <ChevronRight :size="13" :stroke-width="2" />
              </button>

              <p v-if="message.disclaimer" class="msg__disclaimer">
                <ShieldCheck :size="11" :stroke-width="2" /> 仅供日常护理参考，不构成医疗诊断
              </p>

              <button v-if="message.link" type="button" class="msg__link" @click="router.push(message.link.to)">
                {{ message.link.label }}
                <ArrowRight :size="14" :stroke-width="2.1" />
              </button>
            </div>

            <!-- 追问 chips -->
            <div
              v-if="message.role === 'assistant' && message.chips?.length && !(message.id === 'm-intro' && messages.length === 1)"
              class="msg__chips"
            >
              <button
                v-for="chip in message.chips"
                :key="chip"
                type="button"
                class="chat-chip"
                :disabled="typing"
                @click="send(chip)"
              >
                {{ chip }}
              </button>
            </div>
          </div>
        </div>

        <!-- 开场引导 -->
        <div v-if="!loading && messages.length === 0 && !typing" class="starters">
          <div class="starters__head">
            <span class="eyebrow">Try asking</span>
            <span>点一下，小蜜就展开说</span>
          </div>
          <button v-for="item in starters" :key="item.q" type="button" class="starter" @click="send(item.q)">
            <span class="starter__icon" :class="`starter__icon--${item.tone}`">
              <component :is="item.icon" :size="17" :stroke-width="1.9" />
            </span>
            <span class="starter__text">
              <b>{{ item.title }}</b>
              <em>“{{ item.q }}”</em>
            </span>
            <ChevronRight :size="16" :stroke-width="2" class="starter__chev" />
          </button>
        </div>

        <!-- 正在输入 -->
        <div v-if="typing" class="msg msg--assistant">
          <BeeAvatar :size="32" ring class="msg__avatar" />
          <div class="msg__col">
            <div class="msg__bubble msg__bubble--typing" aria-label="小蜜正在输入">
              <span></span><span></span><span></span>
            </div>
          </div>
        </div>
      </template>

      <div ref="anchor" class="chat__anchor"></div>
    </main>

    <!-- 输入区 -->
    <div class="composer">
      <div v-if="messages.length > 1" class="composer__quick scroll-x">
        <button
          v-for="prompt in quickPrompts"
          :key="prompt"
          type="button"
          class="chat-chip"
          :disabled="typing"
          @click="send(prompt)"
        >
          {{ prompt }}
        </button>
      </div>
      <form class="composer__bar" @submit.prevent="send()">
        <Sparkles :size="17" :stroke-width="1.9" class="composer__spark" />
        <input
          v-model="draft"
          type="text"
          maxlength="300"
          enterkeyhint="send"
          placeholder="问小蜜：头皮出油快怎么办？"
          aria-label="给小蜜发消息" @focus="phase = 'listening'" @blur="phase === 'listening' && (phase = 'waiting')"
        />
        <button type="submit" class="composer__send" :disabled="!draft.trim() || typing || loading" aria-label="发送">
          <ArrowUp :size="18" :stroke-width="2.4" />
        </button>
      </form>
      <p class="composer__hint">{{ api.mode === "mock" ? "规则回复（演示）" : "远端服务" }} · 内容不替代医生诊断</p>
    </div>
  </div>
</template>

<style scoped>
.bee-assistant{display:flex;align-items:center;gap:24px;margin:20px 18px;padding:24px;background:#f5ede1;color:#352a24}.bee-assistant svg{width:clamp(56px, 15vw, 88px);color:var(--bee-bronze);flex:none;animation:bee-float 3s ease-in-out infinite}.bee-assistant small{letter-spacing:.14em;color:#86591f}.bee-assistant h1{font:normal clamp(21px,5.5vw,28px) var(--bee-display);margin:8px 0}.bee-assistant p{font-size:13px}.state-thinking svg,.state-replying svg{animation-duration:1.4s}.state-error svg{animation:none}.advisor-tools{display:flex;flex-wrap:wrap;gap:12px;margin:12px 18px}.advisor-tools button,.copy-reply{padding:8px;border-bottom:1px solid #c99443;color:#67471e}.copy-reply{font-size:11px}@keyframes bee-float{50%{transform:translateY(-5px)}}@media(prefers-reduced-motion:reduce){.bee-assistant svg{animation:none}}

.advisor-disclosure {
  margin-top: 2px;
}

.advisor-disclosure__inner {
  display: flex;
  gap: 9px;
  padding: 11px 13px;
  border-radius: 16px;
  background: var(--honey-soft);
  border: 1px solid rgba(197, 140, 48, 0.26);
  color: var(--honey-deep);
}

.advisor-disclosure__inner svg {
  flex-shrink: 0;
  margin-top: 2px;
}

.advisor-disclosure b {
  display: block;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.45;
}

.advisor-disclosure p {
  margin-top: 3px;
  font-size: 11px;
  line-height: 1.65;
  opacity: 0.92;
}

.advisor-online--rule {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.advisor-online--rule i {
  background: var(--honey);
}

.advisor {
  padding-bottom: 186px;
}

.advisor-online {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 10px;
  border-radius: 999px;
  background: var(--sage-soft);
  color: var(--sage-deep);
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}

.advisor-online i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--sage);
  box-shadow: 0 0 0 3px rgba(94, 138, 106, 0.16);
}

/* 上下文 */
.ctx {
  display: block;
  width: 100%;
  padding-top: 2px;
  padding-bottom: 6px;
}

.ctx__card {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 11px;
  border-radius: 16px;
  background: rgba(255, 253, 249, 0.86);
  border: 1px solid var(--line);
  box-shadow: 0 8px 18px -16px rgba(96, 58, 34, 0.4);
  text-align: left;
}

.ctx__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.ctx__text span {
  font-size: 9.5px;
  color: var(--muted);
  line-height: 1.3;
}

.ctx__text b {
  font-size: 11.8px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ctx__card > svg {
  color: var(--faint);
  flex-shrink: 0;
}

/* 对话 */
.chat {
  padding: 8px 18px 0;
}

.chat__date {
  display: flex;
  justify-content: center;
  margin: 4px 0 14px;
}

.chat__date span {
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.06);
  color: var(--muted);
  font-size: 9.5px;
  letter-spacing: 0.04em;
}

.msg {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 14px;
}

.msg--user {
  justify-content: flex-end;
}

.msg__avatar {
  flex-shrink: 0;
  margin-top: 1px;
}

.msg__col {
  min-width: 0;
  max-width: calc(100% - 44px);
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.msg--user .msg__col {
  max-width: 82%;
  align-items: flex-end;
}

.msg__bubble {
  padding: 11px 13px;
  border-radius: 20px 20px 20px 7px;
  background: var(--surface);
  border: 1px solid var(--line);
  box-shadow: 0 12px 26px -22px rgba(96, 58, 34, 0.45);
}

.msg--user .msg__bubble {
  border-radius: 20px 20px 7px 20px;
  background: linear-gradient(150deg, #3a2418 0%, #2c1a11 100%);
  border-color: transparent;
  color: #fff4e4;
  box-shadow: 0 14px 26px -16px rgba(44, 26, 17, 0.55);
}

.msg__text {
  font-size: 13px;
  line-height: 1.78;
  color: var(--ink-2);
  white-space: pre-line;
  word-break: break-word;
  text-wrap: pretty;
}

.msg--user .msg__text {
  color: #fff4e4;
  line-height: 1.65;
}

.msg__products {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 10px;
}

.chatp {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  min-width: 0;
  padding: 7px;
  text-align: left;
  background: var(--surface-2);
  border: 1px solid var(--line);
  border-radius: 15px;
  transition: transform 0.16s var(--ease), border-color 0.2s ease;
}

.chatp:active {
  transform: scale(0.98);
}

.chatp__visual {
  width: 44px;
  height: 50px;
  border-radius: 11px;
  overflow: hidden;
  flex-shrink: 0;
}

.chatp__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.chatp__main em {
  font-style: normal;
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: var(--honey-deep);
  line-height: 1.3;
}

.chatp__main b {
  font-family: var(--font-serif);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chatp__meta {
  display: flex;
  align-items: baseline;
  gap: 6px;
  margin-top: 1px;
}

.chatp__meta i {
  font-style: normal;
  font-family: var(--font-num);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
}

.chatp__meta small {
  font-size: 9.5px;
  color: var(--rose-deep);
  font-weight: 600;
}

.chatp__chev {
  color: var(--faint);
  flex-shrink: 0;
}

.msg__ing {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 9px;
  padding: 7px 11px;
  border-radius: 999px;
  background: var(--sage-soft);
  color: var(--sage-deep);
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}

.msg__disclaimer {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 8px;
  padding-top: 7px;
  border-top: 1px dashed var(--line);
  font-size: 9.5px;
  color: var(--faint);
  line-height: 1.4;
}

.msg__link {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  width: 100%;
  min-height: 40px;
  margin-top: 10px;
  padding: 0 14px;
  border-radius: 13px;
  background: var(--grad-brand);
  color: #fff8ef;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  box-shadow: 0 10px 20px -12px rgba(208, 84, 86, 0.62);
  transition: transform 0.16s var(--ease);
}

.msg__link:active {
  transform: scale(0.97);
}

.msg__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.chat-chip {
  display: inline-flex;
  align-items: center;
  height: 30px;
  padding: 0 11px;
  border-radius: 999px;
  background: rgba(255, 253, 249, 0.92);
  border: 1px solid rgba(223, 91, 108, 0.24);
  color: var(--rose-deep);
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  transition: background 0.2s ease, transform 0.16s var(--ease);
}

.chat-chip:active {
  transform: scale(0.96);
  background: var(--rose-soft);
}

.chat-chip:disabled {
  opacity: 0.45;
  pointer-events: none;
}

/* 开场引导 */
.starters {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 2px;
}

.starters__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 4px 2px 2px;
}

.starters__head > span:last-child {
  font-size: 10px;
  color: var(--faint);
  white-space: nowrap;
}

.starter {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 11px;
  text-align: left;
  background: rgba(255, 253, 249, 0.84);
  border: 1px solid var(--line);
  border-radius: 18px;
  box-shadow: 0 10px 22px -22px rgba(96, 58, 34, 0.4);
  transition: transform 0.16s var(--ease), border-color 0.2s ease;
}

.starter:active {
  transform: scale(0.985);
}

.starter__icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 12px;
  flex-shrink: 0;
}

.starter__icon--honey {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.starter__icon--sage {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.starter__icon--rose {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.starter__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.starter__text b {
  font-family: var(--font-serif);
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

.starter__text em {
  font-style: normal;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.starter__chev {
  color: var(--faint);
  flex-shrink: 0;
}

/* 输入中 */
.msg__bubble--typing {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 13px 15px;
}

.msg__bubble--typing span,
.chat-loading span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--honey);
  animation: typing 1.1s ease-in-out infinite;
}

.msg__bubble--typing span:nth-child(2),
.chat-loading span:nth-child(2) {
  animation-delay: 0.16s;
}

.msg__bubble--typing span:nth-child(3),
.chat-loading span:nth-child(3) {
  animation-delay: 0.32s;
}

@keyframes typing {
  0%,
  60%,
  100% {
    transform: translateY(0);
    opacity: 0.35;
  }
  30% {
    transform: translateY(-4px);
    opacity: 1;
  }
}

.chat-loading {
  display: flex;
  gap: 5px;
  padding: 20px 4px;
}

.chat__anchor {
  scroll-margin-bottom: 170px;
  height: 1px;
}

/* 输入区 */
.composer {
  position: fixed;
  left: 50%;
  bottom: 0;
  transform: translateX(-50%);
  z-index: 55;
  width: 100%;
  max-width: 760px;
  padding: 8px 14px calc(env(safe-area-inset-bottom, 0px) + 8px);
  background: rgba(255, 252, 247, 0.95);
  backdrop-filter: blur(20px) saturate(1.2);
  -webkit-backdrop-filter: blur(20px) saturate(1.2);
  border-top: 1px solid rgba(70, 42, 24, 0.08);
  box-shadow: 0 -16px 34px -24px rgba(70, 42, 24, 0.42);
}

.composer__quick {
  margin: 0 -14px 8px;
  padding: 0 14px;
}

.composer__bar {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 48px;
  padding: 0 6px 0 14px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--line-strong);
  box-shadow: 0 10px 22px -18px rgba(96, 58, 34, 0.45);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.composer__bar:focus-within {
  border-color: rgba(223, 91, 108, 0.5);
  box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.1), 0 10px 22px -18px rgba(96, 58, 34, 0.45);
}

.composer__spark {
  color: var(--honey);
  flex-shrink: 0;
}

.composer__bar input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 0;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: var(--ink);
}

.composer__bar input::placeholder {
  color: var(--faint);
}

.composer__send {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: var(--grad-brand);
  color: #fff9f1;
  flex-shrink: 0;
  box-shadow: 0 8px 16px -8px rgba(208, 84, 86, 0.6);
  transition: transform 0.16s var(--ease), opacity 0.2s ease;
}

.composer__send:active {
  transform: scale(0.92);
}

.composer__send:disabled {
  opacity: 0.35;
  box-shadow: none;
  pointer-events: none;
}

.composer__hint {
  margin-top: 6px;
  text-align: center;
  font-size: 9px;
  color: var(--faint);
  line-height: 1.4;
}
</style>
