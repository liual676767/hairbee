<script setup lang="ts">
import { ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { go, ROUTES } from '@/router/navigation'

const openIndex = ref<number>(0)

const faqs = [
  { q: '发小蜜是什么？', a: '发小蜜 HairBee 是一款 AI 发质分析与精准洗护推荐助手。通过拍照与简单问卷了解头皮状态倾向、发丝特点与洗护需求，并给出日常洗护参考。' },
  { q: '分析结果是医疗诊断吗？', a: '不是。发小蜜提供日常洗护参考，分析结果不作为医疗诊断依据，也不能替代专业医生。如存在持续或明显头皮不适，请寻求正规专业帮助。' },
  { q: '为什么有些指标显示“暂无数据”？', a: '普通手机照片无法判断头皮真实含水率、毛囊健康程度、精确油脂分泌量等指标。对于无法判断的维度，我们会显示暂无数据，不会用随机数补齐。' },
  { q: '照片会怎么处理？', a: '照片仅用于本次授权范围内的分析，默认分析结束后删除原始照片；如需保存需要你单独授权。照片不会生成公开永久链接，也不会向未授权第三方发送。' },
  { q: '当前版本哪些功能已经可用？', a: '第一阶段已上线：账号注册登录、令牌自动轮换、个人资料与洗护偏好保存、授权管理与撤回、账号注销、消息与设置页面，以及带明确标识的独立演示模式。AI 检测、知识库、推荐、养护与支付分阶段建设中。' },
  { q: '演示模式的数据是真实数据吗？', a: '不是。演示模式使用独立隔离的演示账号与预置演示快照，所有相关内容都标注“演示数据”，不会写入正式用户数据，也不会生成真实订单或支付。' },
  { q: '如何撤回授权或注销账号？', a: '登录后进入“我的 → 隐私与授权管理”可开启或撤回可选授权；进入“我的 → 账号注销”可按提示提交注销申请，注销后账号将无法登录。' },
  { q: '为什么有些按钮提示“尚未接入”？', a: '我们不会将未实现的功能描述为已完成，也不会伪造成功结果。尚未接入的能力会明确说明当前状态与开放阶段。' }
]

function toggle(index: number) {
  openIndex.value = openIndex.value === index ? -1 : index
}

function contactService() {
  uni.showModal({
    title: '在线客服尚未接入',
    content: '人工在线客服需要接入客服会话能力后启用。你可以先通过意见反馈提交问题，我们会在后续版本接入客服后统一处理。',
    confirmText: '去意见反馈',
    cancelText: '继续看帮助',
    success: (res) => {
      if (res.confirm) go(ROUTES.feedback)
    }
  })
}
</script>

<template>
  <HbPage title="帮助与客服" :back="true">
    <view class="help-hero">
      <image class="help-hero__bee" src="/static/brand/bee.png" mode="aspectFit" />
      <view class="hb-flex-1">
        <text class="hb-h2">遇到问题？先看看这里</text>
        <text class="hb-body help-hero__desc">常见问题、数据与隐私说明，以及当前阶段功能开放情况。</text>
      </view>
    </view>

    <view class="faq-list">
      <HbCard v-for="(item, index) in faqs" :key="index" padding="14px 16px">
        <view class="faq-q hb-press" @click="toggle(index)">
          <text class="faq-q__text">{{ item.q }}</text>
          <uni-icons :type="openIndex === index ? 'up' : 'down'" size="15" color="#8D837C" />
        </view>
        <text v-if="openIndex === index" class="faq-a hb-fade-in">{{ item.a }}</text>
      </HbCard>
    </view>

    <view class="hb-mt-5">
      <text class="hb-card-title">联系我们</text>
      <HbCard class="hb-mt-3" padding="14px 16px">
        <view class="contact-row">
          <view class="hb-flex-1">
            <text class="contact-title">在线客服</text>
            <text class="contact-desc">人工客服接入后可直接对话；当前可通过意见反馈提交问题。</text>
          </view>
          <HbTag variant="gray">待接入</HbTag>
        </view>
        <view class="contact-actions">
          <HbButton variant="soft" size="md" @click="contactService">联系在线客服</HbButton>
          <HbButton variant="ghost" size="md" @click="go(ROUTES.feedback)">意见反馈</HbButton>
        </view>
      </HbCard>
    </view>

    <view class="help-links">
      <text class="hb-link hb-press" @click="go(ROUTES.privacyAuth)">隐私与授权管理</text>
      <text class="hb-link hb-press" @click="go(ROUTES.deleteAccount)">账号注销说明</text>
      <text class="hb-link hb-press" @click="go(ROUTES.about)">关于发小蜜</text>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.help-hero {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: 20px;
  background: linear-gradient(150deg, #fff1f3 0%, #fff6e8 100%);
}

.help-hero__bee {
  width: 64px;
  height: 64px;
  flex-shrink: 0;
}

.help-hero__desc {
  display: block;
  margin-top: 4px;
  font-size: 12px;
}

.faq-list {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.faq-q {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.faq-q__text {
  flex: 1;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.5;
}

.faq-a {
  display: block;
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--hb-text-2);
}

.contact-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
}

.contact-title {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.contact-desc {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.contact-actions {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.help-links {
  margin-top: 18px;
  display: flex;
  flex-direction: row;
  justify-content: space-around;
  padding: 8px 0;
}
</style>
