<script setup lang="ts">
import { computed } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { go, ROUTES } from '@/router/navigation'
import { useAppStore } from '@/stores/app'
import { APP_VERSION } from '@/config/env'

const appStore = useAppStore()

/** 品牌版本号以产品线为准（HairBee 2.0）；APP_VERSION 只作为构建号展示，避免把 0.1.0 当版本 */
const PRODUCT_VERSION = '2.0'
const buildLabel = computed(() => {
  const platform = appStore.meta?.app_env ? `· ${appStore.meta.app_env}` : ''
  return `v${APP_VERSION} ${platform}`.trim()
})

const sections = [
  { title: '我们是谁', text: '发小蜜 HairBee 是一款面向个人的 AI 发质分析与精准洗护助手。我们相信，了解自己的发质不需要复杂术语，选对洗护也不必盲目跟风。' },
  { title: '我们想解决什么', text: '“懂你的发质，选对每一次洗护。”通过拍照与简单问卷，把头皮状态倾向、发丝特点与洗护需求讲清楚，再从经审核的商品库中寻找更匹配的选择。' },
  { title: '我们的边界', text: '发小蜜提供日常洗护参考，分析结果不作为医疗诊断依据。对于照片无法判断的头皮含水率、毛囊健康程度等指标，我们不会假装能够测量；如有持续或明显头皮不适，请寻求正规专业帮助。' },
  { title: '我们如何对待数据', text: '照片默认分析结束后删除，如需保存会单独征得授权；不将个人资料用于模型训练；日志不记录完整敏感内容；你可以随时查看并撤回授权或注销账号。' }
]

const facts = computed(() => [
  { k: '产品名称', v: '发小蜜 HairBee' },
  { k: '产品版本', v: `HairBee ${PRODUCT_VERSION}` },
  { k: '构建标识', v: buildLabel.value },
  { k: '品牌口号', v: '懂你的发质，选对每一次洗护。' },
  { k: '参赛方向', v: '首届宁夏智能体创新应用大赛 · 面向个人的 OPC 轻创孵化赛道' },
  { k: '运营模式', v: '一人公司（OPC）+ 多 AI Agent 协作运营' }
])

const stageRows = [
  { label: '已上线', value: '账号认证、个人资料与偏好、授权管理、演示模式、商品与成分浏览' },
  { label: '建设中', value: '真实商品库、AI 检测与顾问、知识库审核、会员与支付' }
]
</script>

<template>
  <HbPage title="关于发小蜜" :back="true">
    <view class="ab-hero">
      <image class="ab-hero__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <text class="ab-hero__name">发小蜜</text>
      <text class="ab-hero__en">HAIRBEE</text>
      <text class="ab-hero__slogan">懂你的发质，选对每一次洗护。</text>
      <view class="ab-hero__badges">
        <HbTag variant="gold">HairBee {{ PRODUCT_VERSION }}</HbTag>
        <HbTag variant="gray">构建 {{ buildLabel }}</HbTag>
      </view>
    </view>

    <view class="ab-sections">
      <HbCard v-for="section in sections" :key="section.title" padding="16px" class="ab-section">
        <text class="ab-section__title">{{ section.title }}</text>
        <text class="ab-section__text">{{ section.text }}</text>
      </HbCard>
    </view>

    <HbCard class="hb-mt-4" padding="14px 16px">
      <text class="ab-block-title">能力现状</text>
      <view v-for="row in stageRows" :key="row.label" class="ab-stage">
        <text class="ab-stage__key">{{ row.label }}</text>
        <text class="ab-stage__val">{{ row.value }}</text>
      </view>
    </HbCard>

    <HbCard class="hb-mt-4" padding="14px 16px">
      <text class="ab-block-title">产品信息</text>
      <view v-for="row in facts" :key="row.k" class="ab-fact">
        <text class="ab-fact__k">{{ row.k }}</text>
        <text class="ab-fact__v">{{ row.v }}</text>
      </view>
    </HbCard>

    <view class="ab-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.privacyAuth)">隐私与授权管理</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.help)">帮助与客服</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.feedback)">意见反馈</HbButton>
    </view>

    <text class="ab-copy">© 2026 发小蜜 HairBee · 日常洗护参考，不作为医疗诊断依据</text>
  </HbPage>
</template>

<style lang="scss" scoped>
.ab-hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 24px 18px 20px;
  border-radius: var(--hb-radius-lg);
  background: var(--hb-gradient-warm);
}

.ab-hero__bee {
  width: 100px;
  height: 100px;
}

.ab-hero__name {
  margin-top: 10px;
  font-size: var(--hb-font-2xl);
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 2px;
}

.ab-hero__en {
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  letter-spacing: 0.3em;
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.ab-hero__slogan {
  margin-top: 12px;
  font-size: var(--hb-font-md);
  color: var(--hb-text-2);
}

.ab-hero__badges {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 12px;
}

.ab-sections {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ab-section__title {
  display: block;
  font-size: var(--hb-font-md);
  font-weight: 600;
  color: var(--hb-text);
}

.ab-section__text {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-sm);
  line-height: 1.75;
  color: var(--hb-text-2);
}

.ab-block-title {
  font-size: var(--hb-font-md);
  font-weight: 600;
  color: var(--hb-text);
}

.ab-fact,
.ab-stage {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 0;
}

.ab-fact__k,
.ab-stage__key {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  flex-shrink: 0;
  width: 72px;
}

.ab-fact__v,
.ab-stage__val {
  flex: 1;
  font-size: var(--hb-font-xs);
  color: var(--hb-text);
  text-align: right;
  line-height: 1.6;
}

.ab-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ab-copy {
  display: block;
  margin-top: 18px;
  text-align: center;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}
</style>
