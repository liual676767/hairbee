<script setup lang="ts">
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'

const appStore = useAppStore()

const agents = [
  { name: '总控智能体 Orchestrator', role: '识别意图、创建任务、调度子智能体、合并结果', status: '等待接入' },
  { name: '图像分析智能体 Vision', role: '识别照片可见特征并标注局限，不判断医学指标', status: '等待接入' },
  { name: '发质知识分析智能体 HairProfile', role: '结合问卷、照片与审核知识库生成发质档案', status: '等待接入' },
  { name: '商品推荐智能体 Recommendation', role: '规则过滤、向量召回、可解释排序，只推荐真实商品', status: '等待接入' },
  { name: '内容生成智能体 Content', role: '生成通俗报告文字与养护建议，需经过安全校验', status: '等待接入' }
]
</script>

<template>
  <HbPage title="AI 分析进度" :back="true">
    <view class="progress-hero">
      <image class="progress-hero__bee" src="/static/brand/bee.png" mode="aspectFit" />
      <view class="hb-flex-1">
        <text class="hb-h2">分析任务尚未启动</text>
        <text class="hb-body progress-hero__desc">
          AI 拍照检测与多智能体协同工作流将在第二阶段接入。当前页面不会展示虚假进度或伪造运行状态。
        </text>
      </view>
    </view>

    <view class="hb-notice hb-mt-4">
      第二阶段接入后，总控智能体会按真实状态机推进：CREATED → CONSENT_CONFIRMED → IMAGE_UPLOADED → IMAGE_VALIDATED → QUESTIONNAIRE_COMPLETED → ANALYZING → KNOWLEDGE_RETRIEVING → PROFILE_GENERATED → RECOMMENDING → REPORT_GENERATED → COMPLETED，并记录每个智能体的真实耗时、模型与调用成本。
    </view>

    <view class="hb-mt-5">
      <text class="hb-card-title">多智能体协同分工</text>
      <view class="agent-list">
        <HbCard v-for="agent in agents" :key="agent.name" padding="14px 16px">
          <view class="hb-between">
            <text class="agent-name">{{ agent.name }}</text>
            <HbTag variant="gray">{{ agent.status }}</HbTag>
          </view>
          <text class="agent-role">{{ agent.role }}</text>
        </HbCard>
      </view>
    </view>

    <view class="progress-actions">
      <HbButton size="lg" @click="go(ROUTES.questionnaire)">返回问卷修改</HbButton>
      <HbButton v-if="appStore.isDemoMode" variant="secondary" size="md" @click="goTab('report')">查看演示报告样例</HbButton>
      <HbButton variant="ghost" size="md" @click="goTab('home')">返回首页</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.progress-hero {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 18px 16px;
  border-radius: var(--hb-radius-lg);
  background: linear-gradient(150deg, #fff1ec 0%, #fff5e9 100%);
}

.progress-hero__bee {
  width: 78px;
  height: 78px;
  flex-shrink: 0;
}

.progress-hero__desc {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.agent-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.agent-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.agent-role {
  display: block;
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.progress-actions {
  margin-top: 22px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
