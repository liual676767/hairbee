<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AIStatus, AnalysisSnapshot, ProgressStep, StepStatus } from '@/types'
import { AGENT_LABELS, SERVICE_LABELS, formatClock } from '@/constants'

const props = defineProps<{
  snapshot: AnalysisSnapshot
  aiStatus: AIStatus | null
  busy: boolean
  syncedAt: string
}>()

const emit = defineEmits<{
  (e: 'retry'): void
  (e: 'new-analysis'): void
}>()

const showGuide = ref(false)

const AGENTS = [
  { name: 'OrchestratorAgent', cn: '协同调度', en: 'ORCH', desc: '制定分析计划与风险提示' },
  { name: 'VisionAgent', cn: '视觉观察', en: 'VISION', desc: '观察头皮与发丝的可见特征' },
  { name: 'HairProfileAgent', cn: '发质档案', en: 'PROFILE', desc: '融合问卷与视觉证据' },
  { name: 'RecommendationAgent', cn: '护理建议', en: 'RECO', desc: '检索知识并生成护理方案' },
  { name: 'ContentAgent', cn: '养护内容', en: 'CONTENT', desc: '撰写 7 日养护计划' },
]

const stepByAgent = computed<Record<string, ProgressStep | undefined>>(() => {
  const map: Record<string, ProgressStep | undefined> = {}
  for (const step of props.snapshot.progress.steps) {
    if (step.agent) map[step.agent] = step
  }
  return map
})

function agentStatus(agentName: string): StepStatus | 'active' {
  const step = stepByAgent.value[agentName]
  if (props.snapshot.current_agent === agentName && step?.status === 'current') return 'active'
  return step?.status || 'pending'
}

function agentStatusText(agentName: string): string {
  const status = agentStatus(agentName)
  const map: Record<string, string> = {
    active: '执行中',
    current: '等待中',
    done: '已完成',
    failed: '失败',
    blocked: '待接入',
    degraded: '已降级',
    pending: '未开始',
  }
  return map[status] || '未开始'
}

function stepMark(step: ProgressStep, index: number): string {
  if (step.status === 'done') return '✓'
  if (step.status === 'failed') return '!'
  if (step.status === 'blocked') return '!'
  if (step.status === 'degraded') return '≈'
  return String(index + 1).padStart(2, '0')
}

function statusLabel(status: StepStatus): string {
  const map: Record<StepStatus, string> = {
    pending: '等待中',
    current: '进行中',
    done: '已完成',
    failed: '失败',
    blocked: '待接入',
    degraded: '已降级',
  }
  return map[status]
}

const modeCopy = computed(() => {
  if (props.snapshot.progress.mode === 'blocked') {
    return '资料已保存，但真实模型服务尚未接入，分析没有启动。'
  }
  if (props.snapshot.progress.mode === 'failed') {
    return '分析在某个阶段中断，已保留错误信息和日志，可从失败阶段重新尝试。'
  }
  return '智能体正按状态机顺序接力工作；下方进度与步骤全部来自后端任务状态，不按时间估算。'
})

const missingText = computed(() => {
  if (props.snapshot.missing_service_labels.length) return props.snapshot.missing_service_labels.join('、')
  return props.snapshot.missing_services.map((s) => SERVICE_LABELS[s] || s).join('、') || '模型配置'
})

const guideRows = computed(() => {
  const providers = props.aiStatus?.providers || []
  return providers.map((p) => ({
    label: p.label,
    configured: p.configured,
    model: p.model,
    env:
      p.modality === 'text'
        ? 'DEEPSEEK_API_KEY / DEEPSEEK_MODEL（默认 deepseek-v4-flash）'
        : p.modality === 'vision'
          ? 'VISION_API_KEY / VISION_BASE_URL / VISION_MODEL'
          : 'EMBEDDING_API_KEY / EMBEDDING_BASE_URL / EMBEDDING_MODEL',
  }))
})
</script>

<template>
  <view class="hb-live hb-fade-in">
    <!-- 总览 -->
    <view class="hb-card hb-live__hero">
      <view class="hb-live__hero-main">
        <view class="hb-live__status-row">
          <text class="hb-eyebrow">Live Orchestration</text>
          <view class="hb-pill" :class="`hb-pill--${snapshot.progress.mode}`">
            <view class="hb-dot" />
            <text>{{ modeCopy && snapshot.progress.mode === 'running' ? '后端任务进行中' : snapshot.progress.mode === 'blocked' ? '等待接入模型' : snapshot.progress.mode === 'failed' ? '任务失败' : '任务状态' }}</text>
          </view>
        </view>
        <text class="hb-live__title">{{ snapshot.state_label }}</text>
        <text class="hb-live__desc">{{ modeCopy }}</text>
        <view class="hb-live__meta">
          <text v-if="snapshot.current_agent" class="hb-live__agent-now">
            当前智能体：{{ AGENT_LABELS[snapshot.current_agent] || snapshot.current_agent }}
            <text class="hb-live__agent-code">{{ snapshot.current_agent }}</text>
          </text>
          <text class="hb-sync">最近同步 {{ formatClock(syncedAt) }}</text>
        </view>
      </view>
      <view class="hb-live__dial" :class="`hb-live__dial--${snapshot.progress.mode}`">
        <text class="hb-live__percent">{{ snapshot.progress.percent }}<text class="hb-live__percent-unit">%</text></text>
        <text class="hb-live__percent-label">真实任务进度</text>
      </view>
    </view>

    <view class="hb-progress">
      <view class="hb-progress__bar">
        <view class="hb-progress__fill" :class="`hb-progress__fill--${snapshot.progress.mode}`" :style="{ width: snapshot.progress.percent + '%' }" />
      </view>
      <view class="hb-progress__legend">
        <text>0%</text>
        <text>进度值来自 GET /api/v1/analyses/{{ snapshot.id.slice(0, 8) }}…</text>
        <text>100%</text>
      </view>
    </view>

    <!-- 阻塞 / 失败提示 -->
    <view v-if="snapshot.progress.mode === 'blocked'" class="hb-card hb-block hb-fade-in">
      <view class="hb-block__head">
        <view class="hb-block__icon">!</view>
        <view>
          <text class="hb-block__title">真实模型服务待接入，未生成任何结果</text>
          <text class="hb-block__desc">
            当前缺少：{{ missingText }}。发小蜜已在后端检查配置并停止在「待接入」状态，不会调用不存在的模型，也不会伪造档案、建议或报告。
          </text>
        </view>
      </view>
      <view class="hb-block__actions">
        <view class="hb-btn hb-btn--primary" :class="{ 'is-disabled': busy }" @click="!busy && emit('retry')">
          {{ busy ? '正在检查配置…' : '重新检查配置并重试' }}
        </view>
        <view class="hb-btn hb-btn--ghost" @click="showGuide = !showGuide">
          {{ showGuide ? '收起接入说明' : '查看接入说明' }}
        </view>
        <view class="hb-btn hb-btn--ghost" @click="emit('new-analysis')">新建一次分析</view>
      </view>
      <view v-if="showGuide" class="hb-guide hb-fade-in">
        <text class="hb-guide__title">接入真实模型后重启后端，再点击「重新检查配置并重试」</text>
        <view v-for="row in guideRows" :key="row.label" class="hb-guide__row">
          <view class="hb-guide__row-head">
            <text class="hb-guide__label">{{ row.label }}</text>
            <text class="hb-pill" :class="row.configured ? 'hb-pill--sage' : 'hb-pill--amber'">
              {{ row.configured ? '已配置' : '待接入' }} · {{ row.model }}
            </text>
          </view>
          <text class="hb-guide__env">{{ row.env }}</text>
          <text v-if="!row.configured && row.label === 'Embedding 向量模型'" class="hb-guide__hint">
            仅缺 Embedding 时不会阻断分析，知识检索会显式降级为本地关键词检索。
          </text>
        </view>
        <text class="hb-guide__foot">注意：不要把真实 API Key 写入代码仓库；请配置在服务端环境变量或本地 .env 中。</text>
      </view>
    </view>

    <view v-if="snapshot.progress.mode === 'failed'" class="hb-card hb-fail hb-fade-in">
      <view class="hb-block__head">
        <view class="hb-block__icon hb-block__icon--fail">!</view>
        <view>
          <text class="hb-block__title">分析失败：{{ snapshot.error_code || 'UNKNOWN_ERROR' }}</text>
          <text class="hb-block__desc">{{ snapshot.error_message || '模型服务或分析流程出现异常，请稍后重试。' }}</text>
        </view>
      </view>
      <view class="hb-block__actions">
        <view class="hb-btn hb-btn--primary" :class="{ 'is-disabled': busy }" @click="!busy && emit('retry')">
          {{ busy ? '正在重试…' : '从失败处重新分析' }}
        </view>
        <view class="hb-btn hb-btn--ghost" @click="emit('new-analysis')">新建一次分析</view>
      </view>
    </view>

    <view v-if="snapshot.degraded_services.length && snapshot.progress.mode !== 'blocked'" class="hb-alert hb-alert--info hb-mt-16">
      <text class="hb-alert__mark">i</text>
      <text>
        已记录降级服务：{{ snapshot.degraded_services.map((s) => SERVICE_LABELS[s] || s).join('、') }}。若缺少 Embedding，知识检索会使用本地关键词匹配，并在报告中明确标注降级。
      </text>
    </view>

    <!-- 智能体接力 -->
    <view class="hb-card hb-section hb-mt-20">
      <view class="hb-live__block-head">
        <view>
          <text class="hb-eyebrow">Agent Relay</text>
          <text class="hb-h3">五个智能体的接力轨道</text>
        </view>
        <text class="hb-sub">每个智能体独立提示词、独立契约、独立运行日志</text>
      </view>
      <view class="hb-agent-rail">
        <view
          v-for="(agent, idx) in AGENTS"
          :key="agent.name"
          class="hb-agent-node"
          :class="`is-${agentStatus(agent.name)}`"
        >
          <view class="hb-agent-node__top">
            <text class="hb-agent-node__idx">0{{ idx + 1 }}</text>
            <text class="hb-agent-node__state">{{ agentStatusText(agent.name) }}</text>
          </view>
          <text class="hb-agent-node__cn">{{ agent.cn }}</text>
          <text class="hb-agent-node__en">{{ agent.en }}</text>
          <text class="hb-agent-node__desc">{{ agent.desc }}</text>
        </view>
      </view>
    </view>

    <!-- 步骤 -->
    <view class="hb-card hb-section hb-mt-20">
      <view class="hb-live__block-head">
        <view>
          <text class="hb-eyebrow">State Machine</text>
          <text class="hb-h3">完整任务步骤</text>
        </view>
        <text class="hb-sub">只有完成前一步，状态机才会进入下一步</text>
      </view>
      <view class="hb-timeline">
        <view v-for="(step, idx) in snapshot.progress.steps" :key="step.key" class="hb-tl" :class="`is-${step.status}`">
          <view class="hb-tl__rail">
            <view class="hb-tl__dot" :class="`is-${step.status}`">
              <text>{{ stepMark(step, idx) }}</text>
            </view>
            <view v-if="idx < snapshot.progress.steps.length - 1" class="hb-tl__line" :class="`is-${step.status}`" />
          </view>
          <view class="hb-tl__body">
            <view class="hb-tl__head">
              <text class="hb-tl__title">{{ step.title }}</text>
              <text class="hb-tl__status" :class="`is-${step.status}`">{{ statusLabel(step.status) }}</text>
              <text v-if="step.agent" class="hb-tl__agent">{{ step.agent }}</text>
            </view>
            <text class="hb-tl__sub">{{ step.subtitle }}</text>
            <text v-if="step.detail" class="hb-tl__detail" :class="`is-${step.status}`">{{ step.detail }}</text>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<style scoped>
.hb-live__hero {
  padding: 30px 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 28px;
  background:
    radial-gradient(circle at 94% 10%, rgba(217, 154, 61, 0.2), transparent 36%),
    var(--hb-surface);
}
.hb-live__hero-main { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: flex-start; }
.hb-live__status-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.hb-pill--running { background: var(--hb-honey-soft); color: #875314; }
.hb-pill--blocked { background: var(--hb-amber-soft); color: #7d4f12; }
.hb-pill--failed { background: var(--hb-danger-soft); color: var(--hb-danger); }
.hb-pill--degraded { background: var(--hb-blue-soft); color: var(--hb-blue); }
.hb-pill--done { background: var(--hb-sage-soft); color: #3f5a46; }
.hb-live__title {
  font-family: var(--hb-font-serif);
  font-size: 31px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--hb-ink);
  margin-top: 12px;
}
.hb-live__desc { font-size: 14px; line-height: 1.75; color: var(--hb-muted); margin-top: 8px; max-width: 650px; }
.hb-live__meta { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-top: 14px; }
.hb-live__agent-now { font-size: 12.5px; font-weight: 700; color: var(--hb-honey-deep); }
.hb-live__agent-code { font-family: 'SFMono-Regular', Consolas, monospace; font-weight: 500; font-size: 11.5px; margin-left: 6px; opacity: 0.8; }
.hb-sync { font-size: 12px; color: var(--hb-muted); }

.hb-live__dial {
  flex-shrink: 0;
  width: 150px;
  height: 150px;
  border-radius: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: radial-gradient(circle at 35% 30%, #fff8e9, #f2dfbf);
  border: 1px solid rgba(180, 116, 32, 0.22);
  box-shadow: inset 0 0 0 8px rgba(255, 255, 255, 0.5), 0 16px 32px rgba(120, 76, 24, 0.1);
}
.hb-live__dial--blocked { background: radial-gradient(circle at 35% 30%, #fff5df, #f4e2bd); }
.hb-live__dial--failed { background: radial-gradient(circle at 35% 30%, #fdeeea, #f4d3cb); border-color: rgba(178, 59, 46, 0.22); }
.hb-live__percent { font-family: var(--hb-font-serif); font-weight: 700; font-size: 46px; line-height: 1; color: var(--hb-ink); }
.hb-live__percent-unit { font-size: 20px; margin-left: 2px; color: var(--hb-honey-deep); }
.hb-live__percent-label { font-size: 11.5px; color: var(--hb-muted); margin-top: 8px; letter-spacing: 0.06em; }

.hb-progress { margin-top: 18px; padding: 0 4px; }
.hb-progress__bar {
  height: 10px;
  border-radius: 999px;
  background: rgba(74, 52, 30, 0.09);
  overflow: hidden;
}
.hb-progress__fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #e3ad57 0%, #c06d2f 55%, #9c4626 100%);
  transition: width 0.5s cubic-bezier(0.22, 0.8, 0.3, 1);
  position: relative;
  overflow: hidden;
}
.hb-progress__fill::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.4), transparent);
  background-size: 200% 100%;
  animation: hbShimmer 1.8s linear infinite;
}
.hb-progress__fill--blocked { background: linear-gradient(90deg, #e1b15f, #b7832c); }
.hb-progress__fill--blocked::after { animation: none; opacity: 0; }
.hb-progress__fill--failed { background: linear-gradient(90deg, #d17363, #b23b2e); }
.hb-progress__fill--failed::after { animation: none; opacity: 0; }
.hb-progress__legend { display: flex; justify-content: space-between; gap: 10px; margin-top: 8px; font-size: 11.5px; color: var(--hb-muted); }

.hb-block, .hb-fail { margin-top: 20px; padding: 24px 26px; border-color: rgba(154, 100, 24, 0.25); background: #fff9ec; }
.hb-fail { border-color: rgba(178, 59, 46, 0.22); background: #fff6f3; }
.hb-block__head { display: flex; gap: 14px; align-items: flex-start; }
.hb-block__icon {
  flex-shrink: 0;
  width: 34px;
  height: 34px;
  border-radius: 12px;
  background: var(--hb-amber-soft);
  color: var(--hb-amber);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
  font-size: 18px;
}
.hb-block__icon--fail { background: var(--hb-danger-soft); color: var(--hb-danger); }
.hb-block__title { display: block; font-size: 17px; font-weight: 800; color: var(--hb-ink); line-height: 1.4; }
.hb-block__desc { display: block; font-size: 13.5px; line-height: 1.75; color: var(--hb-ink-soft); margin-top: 5px; }
.hb-block__actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; padding-left: 48px; }

.hb-guide { margin: 18px 0 0 48px; padding: 16px 18px; border-radius: 16px; background: rgba(255, 255, 255, 0.66); border: 1px solid rgba(154, 100, 24, 0.18); }
.hb-guide__title { display: block; font-size: 13px; font-weight: 800; color: var(--hb-ink-soft); margin-bottom: 10px; }
.hb-guide__row { padding: 9px 0; border-top: 1px dashed var(--hb-line); }
.hb-guide__row-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.hb-guide__label { font-size: 13px; font-weight: 700; color: var(--hb-ink); }
.hb-guide__env { display: block; margin-top: 5px; font-family: 'SFMono-Regular', Consolas, monospace; font-size: 11.5px; color: var(--hb-ink-soft); }
.hb-guide__hint { display: block; margin-top: 4px; font-size: 11.5px; color: var(--hb-muted); line-height: 1.6; }
.hb-guide__foot { display: block; margin-top: 10px; font-size: 11.5px; color: var(--hb-muted); line-height: 1.6; }

.hb-live__block-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 18px; }
.hb-live__block-head > view { display: flex; flex-direction: column; align-items: flex-start; }
.hb-live__block-head .hb-sub { font-size: 12.5px; }

.hb-agent-rail { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; }
.hb-agent-node {
  position: relative;
  border-radius: 18px;
  border: 1px solid var(--hb-line);
  background: rgba(255, 255, 255, 0.55);
  padding: 14px 14px 15px;
  display: flex;
  flex-direction: column;
  min-height: 128px;
  transition: border-color 0.2s ease, transform 0.2s ease, background 0.2s ease;
}
.hb-agent-node__top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.hb-agent-node__idx { font-family: var(--hb-font-serif); font-size: 15px; font-weight: 700; color: var(--hb-muted); }
.hb-agent-node__state { font-size: 10.5px; font-weight: 700; color: var(--hb-muted); padding: 2px 7px; border-radius: 999px; background: rgba(74, 52, 30, 0.06); }
.hb-agent-node__cn { font-family: var(--hb-font-serif); font-size: 18px; font-weight: 700; color: var(--hb-ink); line-height: 1.3; }
.hb-agent-node__en { font-size: 10px; letter-spacing: 0.12em; color: var(--hb-muted); margin-top: 2px; }
.hb-agent-node__desc { font-size: 11.5px; line-height: 1.55; color: var(--hb-muted); margin-top: 8px; }

.hb-agent-node.is-active {
  border-color: rgba(180, 116, 32, 0.55);
  background: linear-gradient(160deg, #fffaf0, #f9e9cb);
  box-shadow: 0 12px 26px rgba(180, 116, 32, 0.14);
  transform: translateY(-2px);
}
.hb-agent-node.is-active .hb-agent-node__idx { color: var(--hb-honey-deep); }
.hb-agent-node.is-active .hb-agent-node__state { background: #c77b2a; color: #fffaf2; animation: hbPulse 1.4s ease-in-out infinite; }
.hb-agent-node.is-done { border-color: rgba(86, 116, 92, 0.28); }
.hb-agent-node.is-done .hb-agent-node__state { background: var(--hb-sage-soft); color: #3f5a46; }
.hb-agent-node.is-done .hb-agent-node__idx { color: #56745c; }
.hb-agent-node.is-failed, .hb-agent-node.is-blocked { border-color: rgba(178, 59, 46, 0.28); background: #fff7f4; }
.hb-agent-node.is-failed .hb-agent-node__state, .hb-agent-node.is-blocked .hb-agent-node__state { background: var(--hb-danger-soft); color: var(--hb-danger); }
.hb-agent-node.is-degraded { border-color: rgba(63, 95, 122, 0.28); }
.hb-agent-node.is-degraded .hb-agent-node__state { background: var(--hb-blue-soft); color: var(--hb-blue); }

.hb-timeline { display: flex; flex-direction: column; }
.hb-tl { display: flex; gap: 14px; }
.hb-tl__rail { width: 34px; flex-shrink: 0; display: flex; flex-direction: column; align-items: center; }
.hb-tl__dot {
  width: 34px;
  height: 34px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 800;
  background: rgba(74, 52, 30, 0.07);
  color: var(--hb-muted);
  flex-shrink: 0;
  z-index: 1;
}
.hb-tl__dot.is-done { background: var(--hb-sage-soft); color: #3f5a46; }
.hb-tl__dot.is-current { background: linear-gradient(140deg, #d69038, #b4552f); color: #fffaf2; box-shadow: 0 8px 16px rgba(180, 85, 47, 0.25); animation: hbPulse 1.5s ease-in-out infinite; }
.hb-tl__dot.is-failed, .hb-tl__dot.is-blocked { background: var(--hb-danger-soft); color: var(--hb-danger); }
.hb-tl__dot.is-degraded { background: var(--hb-blue-soft); color: var(--hb-blue); }
.hb-tl__line { flex: 1; width: 2px; background: rgba(74, 52, 30, 0.1); margin: 4px 0; min-height: 18px; }
.hb-tl__line.is-done { background: rgba(86, 116, 92, 0.35); }
.hb-tl__body { flex: 1; min-width: 0; padding-bottom: 22px; }
.hb-tl:last-child .hb-tl__body { padding-bottom: 0; }
.hb-tl__head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-height: 34px; }
.hb-tl__title { font-size: 15px; font-weight: 800; color: var(--hb-ink); }
.hb-tl__status { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: rgba(74, 52, 30, 0.06); color: var(--hb-muted); }
.hb-tl__status.is-done { background: var(--hb-sage-soft); color: #3f5a46; }
.hb-tl__status.is-current { background: var(--hb-honey-soft); color: #875314; }
.hb-tl__status.is-failed, .hb-tl__status.is-blocked { background: var(--hb-danger-soft); color: var(--hb-danger); }
.hb-tl__status.is-degraded { background: var(--hb-blue-soft); color: var(--hb-blue); }
.hb-tl__agent { font-family: 'SFMono-Regular', Consolas, monospace; font-size: 11px; color: var(--hb-muted); padding: 2px 7px; border-radius: 6px; background: rgba(74, 52, 30, 0.05); }
.hb-tl__sub { display: block; font-size: 12.5px; color: var(--hb-muted); line-height: 1.6; margin-top: 3px; }
.hb-tl__detail { display: block; margin-top: 7px; font-size: 12.5px; line-height: 1.65; color: var(--hb-ink-soft); background: rgba(255, 255, 255, 0.55); border: 1px solid var(--hb-line); border-radius: 10px; padding: 8px 11px; }
.hb-tl__detail.is-failed, .hb-tl__detail.is-blocked { background: #fff6f3; border-color: rgba(178, 59, 46, 0.18); color: #7e281e; }
.hb-tl__detail.is-degraded { background: #f4f8fb; border-color: rgba(63, 95, 122, 0.16); color: #2d4a62; }

@media (max-width: 960px) {
  .hb-agent-rail { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .hb-live__hero { align-items: flex-start; }
}
@media (max-width: 760px) {
  .hb-live__hero { flex-direction: column-reverse; padding: 22px 18px; gap: 18px; }
  .hb-live__dial { width: 112px; height: 112px; align-self: flex-start; }
  .hb-live__percent { font-size: 36px; }
  .hb-live__title { font-size: 25px; }
  .hb-agent-rail { grid-template-columns: 1fr 1fr; }
  .hb-agent-node { min-height: 0; }
  .hb-agent-node:last-child { grid-column: 1 / -1; }
  .hb-live__block-head { flex-direction: column; align-items: flex-start; gap: 6px; }
  .hb-block, .hb-fail { padding: 20px 18px; }
  .hb-block__actions { padding-left: 0; }
  .hb-guide { margin-left: 0; }
  .hb-progress__legend text:nth-child(2) { display: none; }
}
</style>
