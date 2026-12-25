<script setup lang="ts">
/**
 * 小蜜 AI 洗护顾问 —— 演示态结构化界面
 * 诚实性约束（DESIGN_BASELINE §11 / AGENTS.md）：
 *  - 页面顶部与输入框上方都明确说明「尚未接入真实大模型」
 *  - 发送时不弹窗代替回答，而是在对话流里插入一条「系统提示」气泡，说明未接入并给出可去的页面
 *  - 不生成任何模拟的 AI 回答文本
 */
import { computed, nextTick, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

interface Bubble {
  id: string
  role: 'assistant' | 'user' | 'system'
  text: string
  links?: { label: string; to?: string; tab?: 'report' | 'detect' }[]
}

const appStore = useAppStore()
const userStore = useUserStore()

const input = ref('')

onShow(() => {
  ensureSessionForMode()
})
const bubbles = ref<Bubble[]>([])
const showGuide = ref(true)

const quickQuestions = [
  { title: '读懂我的报告', q: '我的发质报告里哪几项最需要关注？', hint: '报告解读' },
  { title: '搞懂一个成分', q: '水杨酸适合我吗？', hint: '成分查询' },
  { title: '为什么推荐这款', q: '为什么给我推荐这款洗发水？', hint: '推荐依据' },
  { title: '排好一周洗护', q: '帮我安排这周的洗护节奏。', hint: '养护安排' },
  { title: '头皮出油快', q: '头皮出油快，洗头频率要调整吗？', hint: '日常护理' }
]

/** 能力说明：克制呈现，一行一条，不再用大段说明卡 */
const abilities = [
  '读取你授权的报告并解释评分构成',
  '说明商品匹配理由与依据',
  '查询成分并对比差异',
  '按预算调整推荐与养护节奏',
  '查询打卡记录与洗护知识'
]

const contextText = computed(() => {
  if (appStore.isDemoMode && appStore.demoOverview) {
    return `演示档案：${appStore.demoOverview.profile.scalp_tendency} · ${appStore.demoOverview.profile.hair_feature}`
  }
  if (appStore.isDemoMode) return '演示档案暂未加载'
  if (userStore.isLoggedIn) return '完成检测后可携带报告上下文提问'
  return '登录后可读取你的发质报告'
})

function scrollToBottom() {
  nextTick(() => {
    // 小程序/H5 均支持 pageScrollTo；滚动到输入区上方
    uni.pageScrollTo({ scrollTop: 100000, duration: 180 })
  })
}

function pickQuick(question: string) {
  input.value = question
  uni.showToast({ title: '已填入输入框，可继续编辑', icon: 'none' })
}

function send() {
  const text = input.value.trim()
  if (!text) {
    uni.showToast({ title: '请输入你想问的洗护问题', icon: 'none' })
    return
  }
  bubbles.value.push({ id: `u-${Date.now()}`, role: 'user', text })
  bubbles.value.push({
    id: `s-${Date.now()}`,
    role: 'system',
    text: `「${text.length > 24 ? `${text.slice(0, 24)}…` : text}」已收到，但小蜜目前没有接入真实大模型服务，无法生成回答。\n这是演示界面：不返回模拟回答，也不记录这次内容。你可以先去成分百科或报告页查看已有信息。`,
    links: [
      { label: '去成分百科', to: ROUTES.ingredients },
      { label: '查看我的报告', tab: 'report' }
    ]
  })
  input.value = ''
  showGuide.value = false
  scrollToBottom()
}

function openLink(link: { label: string; to?: string; tab?: 'report' | 'detect' }) {
  if (link.tab) {
    goTab(link.tab)
    return
  }
  if (link.to) go(link.to)
}

function resetChat() {
  bubbles.value = []
  input.value = ''
  showGuide.value = true
}
</script>

<template>
  <HbPage title="小蜜 AI 洗护顾问" :back="true" right-text="清空" @nav-right="resetChat">
    <HbModeBanner text="演示模式 · 顾问能力尚未接入真实服务" />

    <!-- 诚实声明：页面顶部固定可见 -->
    <view class="adv-banner">
      <view class="adv-banner__dot" />
      <view class="adv-banner__body">
        <text class="adv-banner__title">当前为演示界面，AI 顾问尚未接入真实服务</text>
        <text class="adv-banner__desc">页面结构与对话交互已就绪；接入 AI 网关后才会生成回答，现在不会伪造任何回复。</text>
      </view>
    </view>

    <!-- 对话流 -->
    <view class="adv-context">
      <view class="adv-context__avatar">
        <image class="adv-context__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      </view>
      <view class="adv-context__main">
        <view class="hb-row hb-gap-2">
          <text class="adv-context__name">小蜜</text>
          <HbTag variant="gray">未接入</HbTag>
        </view>
        <text class="adv-context__text">{{ contextText }}</text>
      </view>
    </view>

    <view class="adv-chat">
      <!-- 首次进入的引导态 -->
      <view v-if="showGuide && bubbles.length === 0" class="adv-guide">
        <view class="adv-guide__hello">
          <image class="adv-guide__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
          <view class="adv-guide__say">
            <text class="adv-guide__title">你好，我是小蜜。</text>
            <text class="adv-guide__sub">我可以帮你读懂报告、解释成分与推荐依据。现在先选一个想聊的话题，看看界面是怎么工作的。</text>
          </view>
        </view>

        <view class="adv-guide__cards">
          <view v-for="item in quickQuestions" :key="item.q" class="adv-qcard" @click="pickQuick(item.q)">
            <view class="adv-qcard__top">
              <text class="adv-qcard__title">{{ item.title }}</text>
              <text class="adv-qcard__hint">{{ item.hint }}</text>
            </view>
            <text class="adv-qcard__q">「{{ item.q }}」</text>
          </view>
        </view>
        <text class="adv-guide__note">点击卡片只会把问题填进输入框，不会发送 —— 因为没有真实服务在回答。</text>
      </view>

      <!-- 气泡 -->
      <view v-for="msg in bubbles" :key="msg.id" class="adv-msg" :class="`adv-msg--${msg.role}`">
        <view v-if="msg.role !== 'user'" class="adv-msg__avatar">
          <uni-icons :type="msg.role === 'system' ? 'info' : 'staff'" size="15" :color="msg.role === 'system' ? '#7C5206' : '#C84262'" />
        </view>
        <view class="adv-msg__bubble">
          <text v-if="msg.role === 'system'" class="adv-msg__label">系统提示</text>
          <text class="adv-msg__text">{{ msg.text }}</text>
          <view v-if="msg.links?.length" class="adv-msg__links">
            <view v-for="link in msg.links" :key="link.label" class="adv-msg__link" @click="openLink(link)">
              <text class="adv-msg__link-text">{{ link.label }}</text>
              <uni-icons type="right" size="12" color="#C84262" />
            </view>
          </view>
        </view>
      </view>
    </view>

    <!-- 能力说明（克制：折叠为一行一条） -->
    <view class="adv-abilities">
      <view class="hb-between">
        <text class="adv-abilities__title">接入后可以做什么</text>
        <HbTag variant="gray">规划中</HbTag>
      </view>
      <view v-for="(item, index) in abilities" :key="item" class="adv-ability">
        <text class="adv-ability__num">{{ String(index + 1).padStart(2, '0') }}</text>
        <text class="adv-ability__text">{{ item }}</text>
      </view>
      <text class="adv-abilities__note">以上为接入 AI 网关后的能力范围，不代表当前已可用。</text>
    </view>

    <view class="adv-spacer" />

    <!-- 输入区（固定在底部，上方带声明） -->
    <view class="adv-composer">
      <view class="adv-composer__notice">
        <uni-icons type="info" size="12" color="#7C5206" />
        <text class="adv-composer__notice-text">当前为规则/演示界面，未接入大模型，发送后只会得到未接入说明</text>
      </view>
      <view class="adv-composer__bar">
        <input
          v-model="input"
          class="adv-composer__input"
          placeholder="输入你的洗护问题（演示输入框）"
          maxlength="200"
          confirm-type="send"
          @confirm="send"
        />
        <HbButton size="md" :block="false" icon="paperplane" :disabled="!input.trim()" @click="send">发送</HbButton>
      </view>
      <view class="adv-composer__chips">
        <HbChip
          v-for="item in quickQuestions.slice(0, 3)"
          :key="item.q"
          :label="item.title"
          size="sm"
          @click="pickQuick(item.q)"
        />
      </view>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
/* ---------- 诚实声明 ---------- */
.adv-banner {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
  border: 1px solid rgba(243, 184, 75, 0.35);
}

.adv-banner__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--hb-accent);
  margin-top: 5px;
  flex-shrink: 0;
}

.adv-banner__body {
  flex: 1;
  min-width: 0;
}

.adv-banner__title {
  display: block;
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-warning-ink);
  line-height: 1.45;
}

.adv-banner__desc {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-warning-ink);
}

/* ---------- 上下文 ---------- */
.adv-context {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.adv-context__avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--hb-primary-soft);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.adv-context__bee {
  width: 34px;
  height: 34px;
}

.adv-context__main {
  flex: 1;
  min-width: 0;
}

.adv-context__name {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
}

.adv-context__text {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  line-height: 1.5;
  color: var(--hb-text-2);
}

/* ---------- 引导态 ---------- */
.adv-chat {
  margin-top: 14px;
}

.adv-guide__hello {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 10px;
  padding: 14px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-gradient-warm);
}

.adv-guide__bee {
  width: 46px;
  height: 46px;
  flex-shrink: 0;
}

.adv-guide__say {
  flex: 1;
  min-width: 0;
}

.adv-guide__title {
  display: block;
  font-size: var(--hb-font-md);
  font-weight: 700;
  color: var(--hb-text);
}

.adv-guide__sub {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-sm);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.adv-guide__cards {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}

.adv-qcard {
  padding: 11px 13px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
}

.adv-qcard__top {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.adv-qcard__title {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
}

.adv-qcard__hint {
  font-size: var(--hb-font-xs);
  color: var(--hb-primary-dark);
  background: var(--hb-primary-soft);
  padding: 1px 7px;
  border-radius: var(--hb-radius-pill);
  flex-shrink: 0;
}

.adv-qcard__q {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-3);
}

.adv-guide__note {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-3);
}

/* ---------- 气泡 ---------- */
.adv-msg {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  margin-top: 12px;
}

.adv-msg--user {
  flex-direction: row-reverse;
}

.adv-msg__avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.adv-msg__bubble {
  max-width: 84%;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.adv-msg--user .adv-msg__bubble {
  background: var(--hb-primary-soft);
  box-shadow: none;
}

.adv-msg--system .adv-msg__bubble {
  background: var(--hb-warning-soft);
  border: 1px solid rgba(243, 184, 75, 0.3);
}

.adv-msg__label {
  display: block;
  margin-bottom: 4px;
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-warning-ink);
}

.adv-msg__text {
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
  white-space: pre-wrap;
}

.adv-msg--user .adv-msg__text {
  color: var(--hb-text);
}

.adv-msg__links {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.adv-msg__link {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 2px;
  height: 28px;
  padding: 0 10px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
}

.adv-msg__link-text {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-primary-dark);
}

/* ---------- 能力说明 ---------- */
.adv-abilities {
  margin-top: 20px;
  padding: 14px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.adv-abilities__title {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
}

.adv-ability {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  margin-top: 8px;
}

.adv-ability__num {
  font-size: var(--hb-font-xs);
  font-weight: 700;
  color: var(--hb-text-3);
  line-height: 18px;
  flex-shrink: 0;
}

.adv-ability__text {
  flex: 1;
  font-size: var(--hb-font-sm);
  line-height: 1.55;
  color: var(--hb-text-2);
}

.adv-abilities__note {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.adv-spacer {
  height: 132px;
}

/* ---------- 输入区 ---------- */
.adv-composer {
  position: fixed;
  left: 50%;
  transform: translateX(-50%);
  bottom: 0;
  width: 100%;
  max-width: var(--hb-max-width);
  padding: 8px 16px calc(10px + env(safe-area-inset-bottom));
  background: var(--hb-surface);
  border-top: 1px solid var(--hb-line);
  z-index: 30;
}

.adv-composer__notice {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 4px;
  padding: 5px 8px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-warning-soft);
  margin-bottom: 8px;
}

.adv-composer__notice-text {
  flex: 1;
  font-size: var(--hb-font-xs);
  line-height: 1.45;
  color: var(--hb-warning-ink);
}

.adv-composer__bar {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.adv-composer__input {
  flex: 1;
  height: 42px;
  padding: 0 14px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-bg);
  border: 1px solid var(--hb-line);
  font-size: var(--hb-font-sm);
  color: var(--hb-text);
}

.adv-composer__chips {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 8px;
  overflow-x: auto;
}
</style>
