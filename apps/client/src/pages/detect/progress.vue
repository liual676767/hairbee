<script setup lang="ts">
/**
 * 分析流程说明（状态占位）
 *
 * 设计依据 PAGE_AUDIT.md §2.8 + AGENTS.md 诚实性要求：
 *  - 当前没有真实分析任务，因此不展示任何跑动的进度条 / 百分比；
 *  - 只做「5 个阶段的职责说明」+ 真实状态机的字段解释；
 *  - 明确写出「当前无真实分析任务，不展示虚假进度」。
 */
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useDetectStore } from '@/stores/detect'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const detectStore = useDetectStore()

onShow(() => {
  ensureSessionForMode()
})

/** 5 个阶段：说明每个阶段「由谁做、产出什么、当前是否可用」 */
const stages = [
  {
    index: '01',
    name: '影像预处理',
    owner: '服务端',
    output: '方向校正、EXIF 清理、尺寸归一',
    detail: '上传后由服务端完成，客户端不做像素级处理，避免不同机型结果不一致。',
    ready: false
  },
  {
    index: '02',
    name: '可见特征识别',
    owner: '视觉智能体',
    output: '出油、可见头屑、发根密度等可观察项 + 局限说明',
    detail: '只描述照片里能看到的，不推断含水率、毛囊健康等需要专业设备的信息。',
    ready: false
  },
  {
    index: '03',
    name: '问卷结构化',
    owner: '规则引擎',
    output: '发质诉求、烫染史、洗护频率、预算与禁忌',
    detail: '纯规则提取，不调用模型；与照片结论冲突时记录矛盾标记并提示，而不是强行统一。',
    ready: true
  },
  {
    index: '04',
    name: '知识库比对',
    owner: 'RAG 检索',
    output: '带来源的洗护原理与成分方向',
    detail: '每条建议都要能追溯到经审核的知识条目，引用记入 evidence。',
    ready: false
  },
  {
    index: '05',
    name: '报告生成与安全审核',
    owner: '内容智能体 + 规则器',
    output: '结构化报告 + 绝对化用语 / 医疗宣称拦截',
    detail: '硬规则优先于大模型；不通过则退回修订或降级为安全模板。',
    ready: false
  }
]

const stateMachine = [
  'CREATED',
  'CONSENT_CONFIRMED',
  'IMAGE_UPLOADED',
  'IMAGE_VALIDATED',
  'QUESTIONNAIRE_COMPLETED',
  'ANALYZING',
  'KNOWLEDGE_RETRIEVING',
  'PROFILE_GENERATED',
  'RECOMMENDING',
  'REPORT_GENERATED',
  'COMPLETED'
]

const readyCount = computed(() => stages.filter((s) => s.ready).length)
const draftSummary = computed(() => {
  if (!detectStore.hasDraft) return '当前没有检测草稿'
  const photos = detectStore.imageCount
  const answered = Object.keys(detectStore.answers).filter((key) => {
    const v = (detectStore.answers as any)[key]
    return Array.isArray(v) ? v.length > 0 : Boolean(v)
  }).length
  return `本机草稿：${photos} 张照片 · ${answered} 项问卷已填`
})
</script>

<template>
  <HbPage title="分析流程说明" :back="true">
    <!-- 状态占位：明确写出没有真实任务 -->
    <view class="status">
      <view class="status__head">
        <view class="status__dot" />
        <text class="status__label">当前没有进行中的分析任务</text>
      </view>
      <text class="status__title">分析链路尚未接入</text>
      <text class="status__desc">
        发小蜜不会伪造进度或运行状态。这里展示的是接入后真实的 5 个处理阶段；在链路打通之前，页面不会出现跑动的进度条或百分比。
      </text>
      <view class="status__foot">
        <HbTag variant="gold">演示数据</HbTag>
        <text class="status__draft">{{ draftSummary }}</text>
      </view>
    </view>

    <!-- 5 个阶段：静态说明 -->
    <view class="hb-mt-5">
      <view class="hb-between">
        <text class="hb-card-title">5 个处理阶段</text>
        <text class="stage-count">{{ readyCount }} / {{ stages.length }} 已具备</text>
      </view>
      <view class="stages">
        <HbCard v-for="stage in stages" :key="stage.index" padding="14px 16px">
          <view class="stage">
            <text class="stage__index">{{ stage.index }}</text>
            <view class="hb-flex-1">
              <view class="stage__title-row">
                <text class="stage__name">{{ stage.name }}</text>
                <HbTag :variant="stage.ready ? 'green' : 'gray'">{{ stage.ready ? '已具备' : '待接入' }}</HbTag>
              </view>
              <text class="stage__owner">{{ stage.owner }}</text>
              <text class="stage__output">产出：{{ stage.output }}</text>
              <text class="stage__detail">{{ stage.detail }}</text>
            </view>
          </view>
        </HbCard>
      </view>
    </view>

    <!-- 真实状态机字段 -->
    <view class="hb-mt-5">
      <text class="hb-card-title">接入后的真实状态机</text>
      <HbCard class="hb-mt-3" padding="14px 16px">
        <view class="machine">
          <view v-for="(state, index) in stateMachine" :key="state" class="machine__row">
            <view class="machine__rail">
              <view class="machine__dot" />
              <view v-if="index < stateMachine.length - 1" class="machine__line" />
            </view>
            <text class="machine__name">{{ state }}</text>
          </view>
        </view>
        <text class="machine__note">每个状态都会记录真实耗时、模型与调用成本；失败与超时会进入明确的失败态并如实告知，不会用「AI 正在思考」掩盖。</text>
      </HbCard>
    </view>

    <view class="progress-actions">
      <HbButton size="lg" @click="go(ROUTES.questionnaire)">返回问卷修改</HbButton>
      <HbButton v-if="appStore.isDemoMode" variant="secondary" size="md" @click="goTab('report')">查看演示报告样例</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.uploadQuality)">返回照片检查</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.status {
  margin-top: 4px;
  padding: 18px 16px;
  border-radius: var(--hb-radius-lg);
  background: var(--hb-gradient-warm);
}

.status__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.status__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--hb-primary-dark);
  flex-shrink: 0;
}

.status__label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--hb-primary-dark);
}

.status__title {
  display: block;
  margin-top: 10px;
  font-family: var(--hb-font-serif);
  font-size: 20px;
  line-height: 1.4;
  font-weight: 700;
  color: var(--hb-text);
}

.status__desc {
  display: block;
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.status__foot {
  margin-top: 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.status__draft {
  font-size: 11px;
  color: var(--hb-text-2);
}

.stage-count {
  font-size: 11px;
  color: var(--hb-text-3);
}

.stages {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.stage {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 12px;
}

.stage__index {
  width: 28px;
  flex-shrink: 0;
  font-family: var(--hb-font-num);
  font-size: 15px;
  font-weight: 700;
  line-height: 1.5;
  color: var(--hb-primary);
}

.stage__title-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.stage__name {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--hb-text);
}

.stage__owner {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.stage__output {
  display: block;
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text);
}

.stage__detail {
  display: block;
  margin-top: 3px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.machine {
  display: flex;
  flex-direction: column;
}

.machine__row {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 10px;
}

.machine__rail {
  width: 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  flex-shrink: 0;
}

.machine__dot {
  width: 5px;
  height: 5px;
  margin-top: 7px;
  border-radius: 50%;
  background: var(--hb-primary);
  flex-shrink: 0;
}

.machine__line {
  width: 1px;
  flex: 1;
  min-height: 12px;
  background: var(--hb-line);
}

.machine__name {
  flex: 1;
  padding: 1px 0 8px;
  font-family: var(--hb-font-num);
  font-size: 11px;
  letter-spacing: 0.02em;
  color: var(--hb-text-2);
}

.machine__note {
  display: block;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--hb-line);
  font-size: 11px;
  line-height: 1.65;
  color: var(--hb-text-3);
}

.progress-actions {
  margin-top: 22px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
