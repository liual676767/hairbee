<script setup lang="ts">
import { ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'

const appStore = useAppStore()
const agreed = ref(false)
const showDetail = ref(false)
const tip = ref('')

const points = [
  { title: '我们收集什么', desc: '你主动填写的发质问卷、洗护偏好、账号信息，以及你授权上传的头发/头皮照片。' },
  { title: '用来做什么', desc: '仅用于生成发质分析报告、个性化洗护建议与商品推荐，不将你的个人资料用于模型训练。' },
  { title: '照片如何处理', desc: '照片仅用于本次授权范围内的分析；默认分析结束后删除原始照片，如需保存会再次单独征得你的同意。' },
  { title: '第三方模型说明', desc: '分析可能调用第三方多模态模型处理照片与问卷内容，我们只发送完成分析所必需的信息，不发送手机号等身份信息。' },
  { title: '你的权利', desc: '你可以随时查看、撤回授权，删除报告、照片与聊天记录，或申请注销账号。' }
]

function toggleAgree() {
  agreed.value = !agreed.value
  if (agreed.value) tip.value = ''
}

function confirm() {
  if (!agreed.value) {
    tip.value = '请先阅读并勾选同意《隐私政策》与《用户协议》'
    return
  }
  appStore.acceptPrivacy()
  go(ROUTES.login, true)
}

function disagree() {
  appStore.markOnboardingSeen()
  go(ROUTES.onboarding, true)
}
</script>

<template>
  <HbPage title="隐私政策与授权确认" :back="false">
    <view class="privacy-hero">
      <image class="privacy-hero__bee" src="/static/brand/bee.png" mode="aspectFit" />
      <view class="hb-flex-1">
        <text class="hb-h2">在开始之前，想先和你说清楚</text>
        <text class="hb-body privacy-hero__sub">发小蜜重视你的隐私。每一份授权都需要你主动确认，也可以随时撤回。</text>
      </view>
    </view>

    <view class="hb-card hb-mt-4">
      <view v-for="(point, index) in points" :key="index" class="privacy-point">
        <view class="privacy-point__index">{{ index + 1 }}</view>
        <view class="hb-flex-1">
          <text class="privacy-point__title">{{ point.title }}</text>
          <text class="privacy-point__desc">{{ point.desc }}</text>
        </view>
      </view>
    </view>

    <view class="hb-notice hb-mt-4">
      发小蜜提供的分析结果仅供日常洗护参考，不能替代专业医疗诊断。如存在持续或明显头皮不适，请寻求正规专业帮助。
    </view>

    <view class="privacy-actions">
      <view class="privacy-check hb-press" @click="toggleAgree">
        <view class="privacy-check__box" :class="{ 'privacy-check__box--on': agreed }">
          <uni-icons v-if="agreed" type="checkmarkempty" size="14" color="#FFFFFF" />
        </view>
        <text class="privacy-check__text">
          我已阅读并同意
          <text class="hb-link" @click.stop="showDetail = true">《隐私政策》</text>
          与
          <text class="hb-link" @click.stop="showDetail = true">《用户协议》</text>
        </text>
      </view>
      <text v-if="tip" class="privacy-tip">{{ tip }}</text>
      <HbButton size="lg" :disabled="!agreed" @click="confirm">同意并继续</HbButton>
      <HbButton variant="ghost" size="md" @click="disagree">暂不同意，返回引导</HbButton>
    </view>

    <view v-if="showDetail" class="privacy-mask" @click="showDetail = false">
      <view class="privacy-sheet" @click.stop>
        <text class="hb-h2">隐私政策（第一阶段摘要）</text>
        <scroll-view scroll-y class="privacy-sheet__body">
          <text class="hb-body">1. 信息收集范围：账号信息（手机号或邮箱、昵称）、发质问卷答案、洗护偏好与授权上传的照片。</text>
          <text class="hb-body">2. 使用目的：提供发质分析、洗护建议、商品推荐与养护计划；不会将你的个人资料用于模型训练。</text>
          <text class="hb-body">3. 照片与敏感信息：照片默认不长期保存，分析结束后删除；如你选择保存，将单独征求授权。照片不生成公开永久链接。</text>
          <text class="hb-body">4. 第三方处理：使用多模态模型、向量模型时，仅发送分析所需内容，并在页面明确告知处理范围。</text>
          <text class="hb-body">5. 你的权利：可查看、更正、删除个人数据，可撤回授权、注销账号。注销后账号将无法恢复。</text>
          <text class="hb-body">6. 免责声明：发小蜜提供日常洗护参考，分析结果不作为医疗诊断依据。</text>
          <text class="hb-muted">完整正式版协议将在上线前根据实际运营主体与平台要求完成合规核查并发布。</text>
        </scroll-view>
        <HbButton size="md" @click="showDetail = false">我知道了</HbButton>
      </view>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.privacy-hero {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 14px;
  padding: 16px;
  border-radius: var(--hb-radius-lg);
  background: linear-gradient(135deg, #fff1f3 0%, #fff4e6 100%);
}

.privacy-hero__bee {
  width: 74px;
  height: 74px;
  flex-shrink: 0;
}

.privacy-hero__sub {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.privacy-point {
  display: flex;
  flex-direction: row;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--hb-line);
}

.privacy-point:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.privacy-point:first-child {
  padding-top: 0;
}

.privacy-point__index {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: rgba(239, 98, 125, 0.1);
  color: var(--hb-primary-dark);
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.privacy-point__title {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.privacy-point__desc {
  display: block;
  margin-top: 3px;
  font-size: 13px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.privacy-actions {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.privacy-check {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 4px 2px;
}

.privacy-check__box {
  width: 20px;
  height: 20px;
  border-radius: 6px;
  border: 1.5px solid #d9cbc3;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.privacy-check__box--on {
  background: var(--hb-primary);
  border-color: var(--hb-primary);
}

.privacy-check__text {
  font-size: 13px;
  color: var(--hb-text-2);
  line-height: 1.6;
}

.privacy-tip {
  font-size: 12px;
  color: var(--hb-danger);
}

.privacy-mask {
  position: fixed;
  left: 0;
  right: 0;
  top: 0;
  bottom: 0;
  background: rgba(41, 36, 33, 0.45);
  z-index: 100;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.privacy-sheet {
  width: 100%;
  max-width: var(--hb-max-width);
  background: #fff;
  border-radius: 22px 22px 0 0;
  padding: 20px 20px calc(20px + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.privacy-sheet__body {
  max-height: 46vh;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.privacy-sheet__body .hb-body {
  display: block;
}
</style>
