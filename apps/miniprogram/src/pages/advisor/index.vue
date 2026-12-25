<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, nextTick, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import { api, isRemoteMode, remoteAuth } from "@/services";
import { getActiveReport, persist, store } from "@/store";
import { toast } from "@/composables/useToast";
import type { AnalysisReport, ChatMessage } from "@/types";
import type { ProductDetailResult } from "@/services/types";

const router = useRouter();
const draft = ref("");
const loading = ref(true);
const anchor = ref<any | null>(null);
const chatProducts = reactive<Record<string, ProductDetailResult>>({});
const inputRef = ref<any | null>(null);
const remoteLoggedIn = ref(!isRemoteMode || remoteAuth.isLoggedIn());
const remoteError = ref("");

const messages = computed(() => store.advisorMessages);
const typing = computed(() => store.advisorTyping);
/** remote 模式：报告上下文来自服务端；mock 模式沿用本地当前报告 */
const remoteReport = ref<AnalysisReport | null>(null);
const report = computed(() => (isRemoteMode ? remoteReport.value : getActiveReport()));
const quickPrompts = ["为什么给我推荐这款？", "头皮出油快怎么办？", "帮我安排这周的洗护"];
const starters = [
  { title: "读懂我的报告", q: "我的得分是怎么来的？", icon: "file-text", tone: "honey" },
  { title: "搞懂一个成分", q: "水杨酸适合我吗？", icon: "flask-conical", tone: "sage" },
  { title: "排好一周洗护", q: "帮我安排这周的洗护", icon: "calendar-days", tone: "rose" },
];

const scrollToBottom = async (smooth = true) => {
  await nextTick();
  uni.pageScrollTo({ scrollTop: 999999, duration: smooth ? 220 : 0 });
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

onMounted(async () => {
  if (isRemoteMode && !remoteAuth.isLoggedIn()) {
    loading.value = false;
    remoteLoggedIn.value = false;
    return;
  }
  if (isRemoteMode) {
    // 云端报告上下文：读不到就保持无上下文，不拿本地演示报告顶替
    try {
      remoteReport.value = (await api.getReport()).report;
    } catch {
      remoteReport.value = null;
    }
  }
  try {
    const res = await api.listMessages();
    store.advisorMessages = res.messages;
    const ids = res.messages.flatMap((m) => m.productIds ?? []);
    await ensureProducts(ids);
    await scrollToBottom(false);
  } catch (err) {
    if (err && (err as any).status === 401) remoteLoggedIn.value = false;
    remoteError.value = err instanceof Error ? err.message : "小蜜暂时联系不上服务端";
  } finally {
    loading.value = false;
  }
});

const makeUserMessage = (text: string): ChatMessage => ({
  id: `u-${Date.now()}-${Math.floor(Math.random() * 900 + 100)}`,
  role: "user",
  text,
  createdAt: new Date().toISOString(),
});

const send = async (preset?: string) => {
  const text = (preset ?? draft.value).trim();
  if (!text || typing.value) return;
  if (text.length > 300) {
    toast("一次说重点就好，小蜜一次最多读 300 字", "warn");
    return;
  }
  draft.value = "";
  store.advisorMessages.push(makeUserMessage(text));
  store.advisorTyping = true;
  persist();
  await scrollToBottom();
  try {
    const { reply } = await api.sendAdvisorMessage(text);
    store.advisorMessages.push(reply);
    await ensureProducts(reply.productIds ?? []);
  } catch (err) {
    toast(err instanceof Error ? err.message : "小蜜暂时走神了，请再试一次", "warn");
  } finally {
    store.advisorTyping = false;
    persist();
    await scrollToBottom();
  }
};

const clearChat = async () => {
  if (typing.value) return;
  store.advisorMessages = [];
  persist();
  try {
    const res = await api.listMessages();
    store.advisorMessages = res.messages;
    await ensureProducts(res.messages.flatMap((m) => m.productIds ?? []));
    toast("已开启新对话", "success");
  } catch (err) {
    if (err && (err as any).status === 401) remoteLoggedIn.value = false;
    toast(err instanceof Error ? err.message : "新对话开启失败", "warn");
  }
  await scrollToBottom(false);
};

const openProduct = (id: string) => router.push(`/product/${id}`);
const goIngredients = () => router.push("/ingredients");
const goReport = () => router.push("/report");
</script>

<template>
  <view class="page advisor">
    <PageHeader title="AI 洗护顾问" eyebrow="Xiaomi · Hair Concierge" fallback="/report">
      <template #right>
        <text class="advisor-online"><text></text>在线</text>
        <view class="icon-btn" @tap="clearChat">
          <HbIcon name="rotate-ccw" :size="16"   />
        </view>
      </template>
    </PageHeader>

    <!-- 报告上下文 -->
    <view v-if="report" class="ctx page-pad" @tap="goReport">
      <view class="ctx__card">
        <BeeAvatar :size="30" ring />
        <view class="ctx__text">
          <text>已读取你的最新报告</text>
          <text>{{ report.title }} · 综合状态 {{ report.score }} 分</text>
        </view>
        <HbIcon name="chevron-right" :size="16"   />
      </view>
    </view>

    <!-- remote 模式未登录 -->
    <view v-if="isRemoteMode && !remoteLoggedIn" class="chat">
      <view class="chat-gate">
        <BeeAvatar :size="64" ring />
        <view class="display">登录后和小蜜对话</view>
        <view>远端模式下，AI 顾问会读取你的账号报告；请先在个人中心登录。</view>
        <view class="btn btn--primary btn--sm" @tap="router.push('/profile')">去个人中心登录</view>
      </view>
    </view>

    <!-- 对话 -->
    <view v-else class="chat">
      <view v-if="loading" class="chat-loading">
        <text></text><text></text><text></text>
      </view>

      <view v-else-if="remoteError" class="chat-error">
        <text>{{ remoteError }}</text>
        <view class="btn btn--ghost btn--sm" @tap="router.push('/profile')">检查登录状态</view>
      </view>

      <template v-else>
        <view class="chat__date"><text>今天 · 小蜜在线</text></view>

        <view
          v-for="message in messages"
          :key="message.id"
          class="msg"
          :class="`msg--${message.role}`"
        >
          <BeeAvatar v-if="message.role === 'assistant'" :size="32" ring class="msg__avatar" />

          <view class="msg__col">
            <view class="msg__bubble">
              <view class="msg__text">{{ message.text }}</view>

              <!-- 商品卡 -->
              <view v-if="message.productIds?.length" class="msg__products">
                <view
                  v-for="pid in message.productIds"
                  :key="pid"
                  class="chatp"
                  @tap="openProduct(pid)"
                >
                  <template v-if="chatProducts[pid]">
                    <text class="chatp__visual">
                      <ProductVisual :product="chatProducts[pid].product" variant="mini" />
                    </text>
                    <text class="chatp__main">
                      <text>{{ chatProducts[pid].product.brand }}</text>
                      <text>{{ chatProducts[pid].product.name }}</text>
                      <text class="chatp__meta">
                        <text class="num">¥{{ chatProducts[pid].product.price }}</text>
                        <text>匹配 {{ chatProducts[pid].fitScore }}%</text>
                      </text>
                    </text>
                    <HbIcon name="chevron-right" :size="15"  class="chatp__chev"  />
                  </template>
                  <template v-else>
                    <text class="chatp__main"><text>查看推荐商品</text></text>
                    <HbIcon name="chevron-right" :size="15"  class="chatp__chev"  />
                  </template>
                </view>
              </view>

              <!-- 成分入口 -->
              <view v-if="message.ingredientIds?.length" class="msg__ing" @tap="goIngredients">
                <HbIcon name="flask-conical" :size="14"   />
                去成分速查看完整解读
                <HbIcon name="chevron-right" :size="13"   />
              </view>

              <view v-if="message.disclaimer" class="msg__disclaimer">
                <HbIcon name="shield-check" :size="11"   /> 仅供日常护理参考，不构成医疗诊断
                <text v-if="isRemoteMode" class="msg__rule">规则回复（AI 未接入）</text>
              </view>

              <view v-if="message.link" class="msg__link" @tap="router.push(message.link.to)">
                {{ message.link.label }}
                <HbIcon name="arrow-right" :size="14"   />
              </view>
            </view>

            <!-- 追问 chips -->
            <view
              v-if="message.role === 'assistant' && message.chips?.length && !(message.id === 'm-intro' && messages.length === 1)"
              class="msg__chips"
            >
              <view
                v-for="chip in message.chips"
                :key="chip"
                class="chat-chip"
                :disabled="typing"
                @tap="send(chip)"
              >
                {{ chip }}
              </view>
            </view>
          </view>
        </view>

        <!-- 开场引导 -->
        <view v-if="!loading && messages.length === 1 && !typing" class="starters">
          <view class="starters__head">
            <text class="eyebrow">Try asking</text>
            <text>点一下，小蜜就展开说</text>
          </view>
          <view v-for="item in starters" :key="item.q" class="starter" @tap="send(item.q)">
            <text class="starter__icon" :class="`starter__icon--${item.tone}`">
              <HbIcon :name="item.icon" :size="17" :color="item.tone === 'honey' ? 'honey' : item.tone === 'sage' ? 'sage' : 'rose'" />
            </text>
            <text class="starter__text">
              <text>{{ item.title }}</text>
              <text>“{{ item.q }}”</text>
            </text>
            <HbIcon name="chevron-right" :size="16"  class="starter__chev"  />
          </view>
        </view>

        <!-- 正在输入 -->
        <view v-if="typing" class="msg msg--assistant">
          <BeeAvatar :size="32" ring class="msg__avatar" />
          <view class="msg__col">
            <view class="msg__bubble msg__bubble--typing">
              <text></text><text></text><text></text>
            </view>
          </view>
        </view>
      </template>

      <view ref="anchor" class="chat__anchor"></view>
    </view>

    <!-- 输入区 -->
    <view class="composer">
      <view v-if="messages.length > 1" class="composer__quick scroll-x">
        <view
          v-for="prompt in quickPrompts"
          :key="prompt"
          class="chat-chip"
          :disabled="typing"
          @tap="send(prompt)"
        >
          {{ prompt }}
        </view>
      </view>
      <view class="composer__bar">
        <HbIcon name="sparkles" :size="17"  class="composer__spark"  />
        <input
          ref="inputRef"
          v-model="draft"
          type="text"
          maxlength="300"
          enterkeyhint="send"
          placeholder="问小蜜：头皮出油快怎么办？"
          @confirm="send()"
        />
        <view class="composer__send" :class="{ 'is-disabled': !draft.trim() || typing }" @tap="send()">
          <HbIcon name="arrow-up" :size="18"   />
        </view>
      </view>
      <view class="composer__hint">小蜜结合你的报告回答 · AI 生成内容仅供参考，不替代医生诊断</view>
    </view>
  </view>
</template>

<style scoped>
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
  height: 1px;
}


.composer {
  position: fixed;
  left: 50%;
  bottom: 0;
  transform: translateX(-50%);
  z-index: 55;
  width: 100%;
  max-width: 480px;
  padding: 8px 14px calc(env(safe-area-inset-bottom, 0px) + 8px);
  background: rgba(255, 252, 247, 0.95);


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

.msg__rule {
  display: inline-flex;
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(185, 130, 44, 0.12);
  color: #96661f;
  font-size: 9.5px;
}

.chat-gate {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 46px 24px;
  text-align: center;
  font-size: 12px;
  color: var(--ink-3);
}

.chat-gate .display {
  font-size: 20px;
  color: var(--ink);
}

.chat-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 18px 20px;
  margin: 10px 0;
  border-radius: 16px;
  background: rgba(255, 244, 235, 0.9);
  border: 1px solid rgba(217, 87, 107, 0.2);
  font-size: 12px;
  color: var(--ink-3);
  text-align: center;
}

</style>

