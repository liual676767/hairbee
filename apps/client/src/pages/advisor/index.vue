<script setup lang="ts">
import { ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'

const appStore = useAppStore()
const input = ref('')

const quickQuestions = [
  '为什么我的发根容易出油？',
  '这款洗发水适合我吗？',
  '帮我推荐 100 元以内的洗发水。',
  '这两款洗发水有什么区别？',
  '如何护理烫染后的头发？'
]

const abilities = [
  '根据授权读取最近发质报告并解读结果',
  '解释商品推荐原因与匹配依据',
  '查询洗护成分并对比不同商品',
  '按预算重新推荐与调整养护计划',
  '查询养护打卡记录与知识库洗护内容'
]

function useQuick(question: string) {
  input.value = question
}

function send() {
  const text = input.value.trim()
  if (!text) {
    uni.showToast({ title: '请输入你想问的洗护问题', icon: 'none' })
    return
  }
  uni.showModal({
    title: 'AI 洗护顾问尚未接入',
    content: '第三阶段将接入统一 AI 网关与受控工具调用，当前不会生成模拟回答。你的问题已保留在输入框中，可先查看成分查询或演示报告。',
    confirmText: '去查成分',
    cancelText: '留在本页',
    success: (res) => {
      if (res.confirm) go(ROUTES.ingredients)
    }
  })
}
</script>

<template>
  <HbPage title="小蜜 AI 洗护顾问" :back="true">
    <view class="advisor-hero">
      <image class="advisor-hero__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <view class="hb-flex-1">
        <view class="hb-row hb-gap-2">
          <text class="advisor-hero__name">小蜜 AI 洗护顾问</text>
          <HbTag variant="gray">第三阶段接入</HbTag>
        </view>
        <text class="advisor-hero__desc">多轮对话、引用报告与知识库来源；只通过受控工具访问数据，不执行模型生成的 SQL，不泄露其他用户数据与系统提示词。</text>
      </view>
    </view>

    <view class="hb-notice hb-mt-4">
      当前阶段尚未接入真实大模型网关，聊天服务不可用，页面不会伪造顾问回答。{{ appStore.isDemoMode ? '当前为演示模式界面预览。' : '' }}
    </view>

    <HbCard class="hb-mt-4">
      <text class="hb-card-title">接入后可以帮你做什么</text>
      <view v-for="(item, index) in abilities" :key="index" class="ability-row">
        <view class="ability-row__index">{{ index + 1 }}</view>
        <text class="ability-row__text">{{ item }}</text>
      </view>
    </HbCard>

    <view class="hb-mt-5">
      <text class="hb-card-title">快捷问题</text>
      <view class="quick-list">
        <view v-for="q in quickQuestions" :key="q" class="quick-item hb-press" @click="useQuick(q)">
          <text class="quick-item__text">{{ q }}</text>
          <uni-icons type="right" size="14" color="#B9AEA7" />
        </view>
      </view>
    </view>

    <view class="hb-mt-5">
      <text class="hb-card-title">会话记录</text>
      <HbCard variant="flat" class="hb-mt-3" padding="14px 16px">
        <text class="hb-muted">暂无历史会话。会话列表、新建会话、停止生成、重新生成、引用来源与商品/报告卡片将在 AI 网关接入后启用。</text>
      </HbCard>
    </view>

    <view class="chat-input">
      <input
        v-model="input"
        class="chat-input__field"
        placeholder="输入你的洗护问题（当前不会发送到模型）"
        maxlength="200"
        confirm-type="send"
        @confirm="send"
      />
      <HbButton size="md" :block="false" icon="paperplane" @click="send">发送</HbButton>
    </view>
    <view class="chat-spacer" />
  </HbPage>
</template>

<style lang="scss" scoped>
.advisor-hero {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: 20px;
  background: linear-gradient(150deg, #fff1f3 0%, #fff5e7 100%);
}

.advisor-hero__bee {
  width: 68px;
  height: 68px;
  flex-shrink: 0;
}

.advisor-hero__name {
  font-size: 17px;
  font-weight: 700;
  color: var(--hb-text);
}

.advisor-hero__desc {
  display: block;
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.ability-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid var(--hb-line);
}

.ability-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.ability-row__index {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: rgba(239, 98, 125, 0.1);
  color: var(--hb-primary-dark);
  font-size: 11px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ability-row__text {
  flex: 1;
  font-size: 13px;
  color: var(--hb-text-2);
  line-height: 1.55;
}

.quick-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.quick-item {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid var(--hb-line);
}

.quick-item__text {
  font-size: 13px;
  color: var(--hb-text);
}

.chat-input {
  position: fixed;
  left: 50%;
  transform: translateX(-50%);
  bottom: 0;
  width: 100%;
  max-width: var(--hb-max-width);
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  padding: 10px 16px calc(10px + env(safe-area-inset-bottom));
  background: rgba(255, 249, 245, 0.97);
  border-top: 1px solid var(--hb-line);
  z-index: 30;
}

.chat-input__field {
  flex: 1;
  height: 42px;
  padding: 0 14px;
  border-radius: 999px;
  background: #fff;
  border: 1px solid var(--hb-line);
  font-size: 13px;
  color: var(--hb-text);
}

.chat-spacer {
  height: 64px;
}
</style>
