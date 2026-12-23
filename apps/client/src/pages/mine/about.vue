<script setup lang="ts">
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { go, ROUTES } from '@/router/navigation'
import { APP_VERSION } from '@/config/env'

const sections = [
  { title: '我们是谁', text: '发小蜜 HairBee 是一款面向个人的 AI 发质分析与精准洗护推荐助手。我们相信，了解自己的发质不需要复杂术语，选对洗护也不必盲目跟风。' },
  { title: '我们想解决什么', text: '“你的头发，值得更合适的洗护。”通过拍照与简单问卷，把头皮状态倾向、发丝特点与洗护需求讲清楚，再从真实商品库中寻找更匹配的选择。' },
  { title: '我们的边界', text: '发小蜜提供日常洗护参考，分析结果不作为医疗诊断依据。对于照片无法判断的头皮含水率、毛囊健康程度等指标，我们不会假装能够测量；如有持续或明显头皮不适，请寻求正规专业帮助。' },
  { title: '我们如何对待数据', text: '照片默认分析结束后删除，如需保存会单独征得授权；不将个人资料用于模型训练；日志不记录完整敏感内容；你可以随时查看并撤回授权或注销账号。' }
]

const facts = [
  { k: '产品名称', v: '发小蜜 HairBee' },
  { k: '品牌口号', v: '懂你的发质，选对每一次洗护。' },
  { k: '当前版本', v: `v${APP_VERSION}（第一阶段基础版）` },
  { k: '参赛方向', v: '首届宁夏智能体创新应用大赛 · 面向个人的 OPC 轻创孵化赛道' },
  { k: '运营模式', v: '一人公司（OPC）+ 多 AI Agent 协作运营' }
]
</script>

<template>
  <HbPage title="关于发小蜜" :back="true">
    <view class="about-hero">
      <image class="about-hero__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <text class="about-hero__name">发小蜜</text>
      <text class="about-hero__en">HAIRBEE</text>
      <text class="about-hero__slogan">懂你的发质，选对每一次洗护。</text>
      <HbTag variant="gold">v{{ APP_VERSION }} · 第一阶段基础版本</HbTag>
      <text class="about-hero__stage">当前已上线：账号认证、个人资料与偏好、授权管理、运营数据看板、独立演示模式；AI 检测、知识库、推荐与养护功能分阶段建设中。</text>
    </view>

    <view class="hb-mt-4">
      <HbCard v-for="section in sections" :key="section.title" class="about-section" padding="16px">
        <text class="about-section__title">{{ section.title }}</text>
        <text class="about-section__text">{{ section.text }}</text>
      </HbCard>
    </view>

    <HbCard class="hb-mt-4" padding="14px 16px">
      <view v-for="item in facts" :key="item.k" class="about-fact">
        <text class="about-fact__k">{{ item.k }}</text>
        <text class="about-fact__v">{{ item.v }}</text>
      </view>
    </HbCard>

    <view class="about-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.privacyAuth)">隐私与授权管理</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.help)">帮助与客服</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.feedback)">意见反馈</HbButton>
    </view>

    <text class="about-copy">© 2026 发小蜜 HairBee · 日常洗护参考，不作为医疗诊断依据</text>
  </HbPage>
</template>

<style lang="scss" scoped>
.about-hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 24px 18px 20px;
  border-radius: 22px;
  background: linear-gradient(160deg, #fff1f3 0%, #fff6e9 100%);
}

.about-hero__bee {
  width: 104px;
  height: 104px;
}

.about-hero__name {
  margin-top: 10px;
  font-size: 26px;
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 2px;
}

.about-hero__en {
  margin-top: 2px;
  font-size: 11px;
  letter-spacing: 4px;
  color: var(--hb-primary);
  font-weight: 600;
}

.about-hero__slogan {
  margin: 12px 0;
  font-size: 15px;
  color: var(--hb-text-2);
}

.about-hero__stage {
  margin-top: 12px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.about-section {
  margin-bottom: 10px;
}

.about-section__title {
  display: block;
  font-size: 15px;
  font-weight: 600;
  color: var(--hb-text);
}

.about-section__text {
  display: block;
  margin-top: 6px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--hb-text-2);
}

.about-fact {
  display: flex;
  flex-direction: row;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 0;
}

.about-fact__k {
  font-size: 12px;
  color: var(--hb-text-3);
  flex-shrink: 0;
}

.about-fact__v {
  font-size: 12px;
  color: var(--hb-text);
  text-align: right;
  line-height: 1.55;
}

.about-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.about-copy {
  display: block;
  margin-top: 18px;
  text-align: center;
  font-size: 11px;
  color: var(--hb-text-3);
}
</style>
