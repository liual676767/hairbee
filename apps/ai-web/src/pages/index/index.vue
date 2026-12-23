<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import BrandHeader from '@/components/BrandHeader.vue'
import PhotoUploader from '@/components/PhotoUploader.vue'
import QuestionnaireForm from '@/components/QuestionnaireForm.vue'
import AnalysisProgress from '@/components/AnalysisProgress.vue'
import ReportView from '@/components/ReportView.vue'
import {
  ApiError,
  api,
  describeError,
  reportExportUrl,
  uploadPhoto,
} from '@/api/client'
import { DEFAULT_QUESTIONNAIRE } from '@/constants'
import type { AIStatus, AnalysisSnapshot, Questionnaire, ReportResponse } from '@/types'

const STORAGE_KEY = 'hairbee.phase3.analysis_id'
const ACTIVE_STATES = ['queued', 'planning', 'vision_analysis', 'profile_building', 'recommending', 'content_generating']
const COMPLETED_STATES = ['completed', 'completed_degraded']

const aiStatus = ref<AIStatus | null>(null)
const serverOnline = ref(true)
const snapshot = ref<AnalysisSnapshot | null>(null)
const report = ref<ReportResponse | null>(null)
const loading = ref(true)
const bootError = ref('')
const actionError = ref('')
const reportError = ref('')
const loadingReport = ref(false)
const uploadingView = ref<string | null>(null)
const savingQuestionnaire = ref(false)
const starting = ref(false)
const polling = ref(false)
const syncedAt = ref('')
const questionnaire = ref<Questionnaire>(makeDefaultQuestionnaire())

let pollTimer: ReturnType<typeof setTimeout> | null = null
let pollActive = false

function makeDefaultQuestionnaire(): Questionnaire {
  return JSON.parse(JSON.stringify(DEFAULT_QUESTIONNAIRE)) as Questionnaire
}

function isActiveState(state: string | undefined): boolean {
  return !!state && ACTIVE_STATES.includes(state)
}

function isCompletedState(state: string | undefined): boolean {
  return !!state && COMPLETED_STATES.includes(state)
}

const isCompleted = computed(() => isCompletedState(snapshot.value?.state))
const isLive = computed(() => {
  const s = snapshot.value?.state
  if (!s) return false
  return isActiveState(s) || s === 'blocked_config' || s === 'failed'
})
const showReport = computed(
  () => isCompleted.value && !!report.value && report.value.analysis_id === snapshot.value?.id,
)
const passedCount = computed(() => (snapshot.value ? snapshot.value.photos.filter((p) => p.quality_passed).length : 0))
const stageIndex = computed(() => {
  const s = snapshot.value?.state
  if (!s || ['draft', 'photos_ready', 'ready'].includes(s)) return 0
  if (isCompletedState(s)) return 2
  return 1
})
const stages = [
  { idx: 0, label: '采集资料', en: 'COLLECT' },
  { idx: 1, label: '智能体协同分析', en: 'ORCHESTRATE' },
  { idx: 2, label: '专属报告', en: 'REPORT' },
]

const launchBlockers = computed(() => {
  if (!snapshot.value) return ['正在加载任务']
  const list: string[] = []
  if (!snapshot.value.photos_ready) {
    list.push(
      `照片未就绪：还需通过 ${snapshot.value.requirements.min_photos} 张要求` +
        (snapshot.value.missing_views.length ? `，缺少 ${snapshot.value.missing_views.join('、')}` : ''),
    )
  }
  if (!snapshot.value.questionnaire_submitted) list.push('问卷尚未保存')
  return list
})

const modelHint = computed(() => {
  const st = aiStatus.value
  if (!st) return '无法获取模型服务状态，请确认后端服务可用。'
  if (st.ready && st.fully_configured) return 'DeepSeek 文本、独立视觉与 Embedding 均已配置。'
  if (st.ready) return '文本与视觉已就绪；Embedding 待接入，建议阶段会显式降级为关键词检索。'
  const labels: Record<string, string> = { text: 'DeepSeek 文本模型', vision: '独立视觉模型', embedding: 'Embedding 模型' }
  return `待接入：${st.missing_services.map((s) => labels[s] || s).join('、')}。点击开始后任务会停在“待接入”，不会编造任何结果。`
})

// ------------------------------------------------------------------ lifecycle
onLoad(() => {
  void bootstrap()
})

onUnmounted(() => {
  stopPolling()
})

async function loadAiStatus() {
  try {
    aiStatus.value = await api.aiStatus()
    serverOnline.value = true
  } catch (err) {
    aiStatus.value = null
    serverOnline.value = false
  }
}

async function bootstrap() {
  loading.value = true
  bootError.value = ''
  actionError.value = ''
  await loadAiStatus()
  const saved = uni.getStorageSync(STORAGE_KEY)
  if (saved) {
    try {
      const snap = await api.getAnalysis(String(saved))
      applySnapshot(snap)
      loading.value = false
      return
    } catch (err) {
      if (!(err instanceof ApiError && err.status === 404)) {
        bootError.value = describeError(err)
        serverOnline.value = false
        loading.value = false
        return
      }
      uni.removeStorageSync(STORAGE_KEY)
    }
  }
  await createFresh()
  loading.value = false
}

async function createFresh() {
  stopPolling()
  actionError.value = ''
  reportError.value = ''
  report.value = null
  questionnaire.value = makeDefaultQuestionnaire()
  try {
    const snap = await api.createAnalysis('')
    applySnapshot(snap)
    serverOnline.value = true
  } catch (err) {
    bootError.value = describeError(err)
    if (err instanceof ApiError && err.code === 'NETWORK_ERROR') serverOnline.value = false
  }
}

async function onNewAnalysis() {
  loading.value = true
  bootError.value = ''
  try {
    await createFresh()
  } catch (err) {
    bootError.value = describeError(err)
  } finally {
    loading.value = false
  }
}

// ------------------------------------------------------------------ polling (backend-driven)
function schedulePoll(delay = 850) {
  if (!pollActive) return
  if (pollTimer) clearTimeout(pollTimer)
  pollTimer = setTimeout(() => {
    void pollOnce()
  }, delay)
}

function startPolling() {
  if (pollActive) return
  pollActive = true
  polling.value = true
  schedulePoll(650)
}

function stopPolling() {
  pollActive = false
  polling.value = false
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

async function pollOnce() {
  pollTimer = null
  const id = snapshot.value?.id
  if (!pollActive || !id) return
  try {
    const snap = await api.getAnalysis(id)
    if (snapshot.value?.id === id) {
      applySnapshot(snap, true)
      serverOnline.value = true
    }
  } catch (err) {
    actionError.value = describeError(err)
    if (err instanceof ApiError && err.code === 'NETWORK_ERROR') serverOnline.value = false
  }
  if (pollActive) schedulePoll(850)
}

function applySnapshot(snap: AnalysisSnapshot, fromPoll = false) {
  // 唯一进度来源：后端返回的真实状态机快照；前端不做计时估算
  snapshot.value = snap
  syncedAt.value = new Date().toISOString()
  uni.setStorageSync(STORAGE_KEY, snap.id)
  if (isActiveState(snap.state)) {
    if (!fromPoll) startPolling()
    return
  }
  stopPolling()
  if (isCompletedState(snap.state)) {
    if (!report.value || report.value.analysis_id !== snap.id) {
      void loadReport()
    }
  } else {
    report.value = null
    reportError.value = ''
  }
}

async function loadReport() {
  const id = snapshot.value?.id
  if (!id) return
  loadingReport.value = true
  reportError.value = ''
  try {
    const data = await api.getReport(id)
    if (snapshot.value?.id === id) report.value = data
  } catch (err) {
    reportError.value = describeError(err)
  } finally {
    loadingReport.value = false
  }
}

// ------------------------------------------------------------------ photo actions
function choosePhoto(view: string) {
  if (!snapshot.value || uploadingView.value) return
  actionError.value = ''
  uni.chooseImage({
    count: 1,
    sizeType: ['original'],
    sourceType: ['album', 'camera'],
    success: (res) => {
      const paths = Array.isArray(res.tempFilePaths) ? res.tempFilePaths : [res.tempFilePaths]
      const path = paths[0]
      if (path) void doUpload(view, String(path))
    },
    fail: (err: any) => {
      const msg = String(err?.errMsg || '')
      if (!/cancel/i.test(msg)) actionError.value = '没有选到照片，请重试。'
    },
  })
}

async function doUpload(view: string, filePath: string) {
  const id = snapshot.value?.id
  if (!id) return
  uploadingView.value = view
  actionError.value = ''
  try {
    const snap = await uploadPhoto(id, view, filePath)
    applySnapshot(snap)
    const latest = [...snap.photos].reverse().find((p) => p.view_type === view)
    if (latest && !latest.quality_passed) {
      actionError.value = `这张照片未通过质检测试：${latest.quality.summary}`
    }
  } catch (err) {
    actionError.value = describeError(err)
  } finally {
    uploadingView.value = null
  }
}

async function onRemovePhoto(photoId: string) {
  const id = snapshot.value?.id
  if (!id || uploadingView.value) return
  actionError.value = ''
  try {
    const snap = await api.deletePhoto(id, photoId)
    applySnapshot(snap)
  } catch (err) {
    actionError.value = describeError(err)
  }
}

async function onReupload(view: string, photoId: string) {
  const id = snapshot.value?.id
  if (!id || uploadingView.value) return
  actionError.value = ''
  try {
    const snap = await api.deletePhoto(id, photoId)
    applySnapshot(snap)
  } catch (err) {
    actionError.value = describeError(err)
    return
  }
  choosePhoto(view)
}

// ------------------------------------------------------------------ questionnaire & start
async function onSaveQuestionnaire(payload: Questionnaire) {
  const id = snapshot.value?.id
  if (!id || savingQuestionnaire.value) return
  savingQuestionnaire.value = true
  actionError.value = ''
  try {
    const snap = await api.submitQuestionnaire(id, payload)
    applySnapshot(snap)
    uni.showToast({ title: '问卷已保存', icon: 'none' })
  } catch (err) {
    actionError.value = describeError(err)
  } finally {
    savingQuestionnaire.value = false
  }
}

async function onStart(useRetry = false) {
  const id = snapshot.value?.id
  if (!id || starting.value) return
  starting.value = true
  actionError.value = ''
  try {
    const snap = useRetry ? await api.retryAnalysis(id) : await api.startAnalysis(id)
    applySnapshot(snap)
    await loadAiStatus()
    uni.pageScrollTo({ scrollTop: 0, duration: 220 })
  } catch (err) {
    actionError.value = describeError(err)
  } finally {
    starting.value = false
  }
}

function onExport(format: 'md' | 'json') {
  const id = snapshot.value?.id
  if (!id) return
  const url = reportExportUrl(id, format)
  if (typeof window !== 'undefined') {
    window.open(url, '_blank')
  } else {
    uni.setClipboardData({ data: url })
  }
}

function scrollToWorkspace() {
  uni.pageScrollTo({ scrollTop: 420, duration: 240 })
}
</script>

<template>
  <view class="hb-page">
    <BrandHeader :ai-status="aiStatus" :server-online="serverOnline" />

    <view class="hb-container">
      <!-- Hero -->
      <view class="hb-hero" :class="{ 'is-compact': showReport }">
        <view class="hb-hero__copy">
          <view class="hb-hero__tag">
            <view class="hb-hero__tag-dot" />
            <text>发小蜜第三阶段 · 五智能体协同分析</text>
          </view>
          <text class="hb-hero__title">先读懂头皮，<text class="hb-hero__accent">再谈养护。</text></text>
          <text class="hb-hero__desc">
            拍两张清晰照片，回答一份贴近日常的问卷。五位各司其职的 AI 智能体依次接力：观察、归档、检索、建议、成文。每一步状态都来自真实后端，未配置模型时绝不编造结果。
          </text>
          <view class="hb-hero__chips">
            <text class="hb-hero__chip">5 个独立智能体</text>
            <text class="hb-hero__chip">显式状态机</text>
            <text class="hb-hero__chip">pgvector 知识检索</text>
            <text class="hb-hero__chip">调用与费用可追溯</text>
          </view>
        </view>
        <view class="hb-hero__art">
          <view class="hb-art-card">
            <view class="hb-art-card__head">
              <text class="hb-art-card__eyebrow">AGENT RELAY</text>
              <text class="hb-art-card__title">一次分析，五次接力</text>
            </view>
            <view class="hb-art-row">
              <text class="hb-art-row__idx">01</text>
              <text class="hb-art-row__name">协同调度</text>
              <text class="hb-art-row__en">Orchestrator</text>
            </view>
            <view class="hb-art-row">
              <text class="hb-art-row__idx">02</text>
              <text class="hb-art-row__name">视觉观察</text>
              <text class="hb-art-row__en">Vision</text>
            </view>
            <view class="hb-art-row">
              <text class="hb-art-row__idx">03</text>
              <text class="hb-art-row__name">发质档案</text>
              <text class="hb-art-row__en">Hair Profile</text>
            </view>
            <view class="hb-art-row">
              <text class="hb-art-row__idx">04</text>
              <text class="hb-art-row__name">护理建议</text>
              <text class="hb-art-row__en">Recommendation</text>
            </view>
            <view class="hb-art-row">
              <text class="hb-art-row__idx">05</text>
              <text class="hb-art-row__name">养护内容</text>
              <text class="hb-art-row__en">Content</text>
            </view>
            <view class="hb-art-card__foot">
              <text>非诊断性日常护理参考</text>
              <text>v3.0</text>
            </view>
          </view>
          <view class="hb-art-blob hb-art-blob--a" />
          <view class="hb-art-blob hb-art-blob--b" />
        </view>
      </view>

      <!-- Flow strip -->
      <view v-if="snapshot" class="hb-flow">
        <view v-for="st in stages" :key="st.idx" class="hb-flow__item" :class="{ 'is-active': stageIndex === st.idx, 'is-done': stageIndex > st.idx }">
          <text class="hb-flow__idx">{{ String(st.idx + 1).padStart(2, '0') }}</text>
          <view class="hb-flow__text">
            <text class="hb-flow__label">{{ st.label }}</text>
            <text class="hb-flow__en">{{ st.en }}</text>
          </view>
          <view v-if="stageIndex === st.idx" class="hb-flow__now">
            <view class="hb-dot" />
            <text>{{ polling ? '实时轮询中' : '当前阶段' }}</text>
          </view>
        </view>
      </view>

      <!-- Global errors -->
      <view v-if="actionError" class="hb-alert hb-alert--danger hb-top-alert hb-fade-in">
        <text class="hb-alert__mark">!</text>
        <view class="hb-top-alert__body">
          <text>{{ actionError }}</text>
          <text class="hb-top-alert__close" @click="actionError = ''">关闭</text>
        </view>
      </view>
      <view v-if="!serverOnline && !loading" class="hb-alert hb-alert--danger hb-top-alert">
        <text class="hb-alert__mark">!</text>
        <view class="hb-top-alert__body">
          <text>无法连接发小蜜后端服务。请确认 API 已在本地运行，或开发代理已指向正确地址。</text>
          <text class="hb-top-alert__close" @click="bootstrap">重新连接</text>
        </view>
      </view>

      <!-- Loading / boot error -->
      <view v-if="loading" class="hb-card hb-loading">
        <view class="hb-spinner" />
        <text class="hb-loading__text">正在连接发小蜜分析服务…</text>
      </view>
      <view v-else-if="bootError" class="hb-card hb-boot-error">
        <text class="hb-boot-error__title">暂时无法开始</text>
        <text class="hb-boot-error__desc">{{ bootError }}</text>
        <view class="hb-btn hb-btn--primary hb-mt-16" @click="bootstrap">重新加载</view>
      </view>

      <template v-else-if="snapshot">
        <!-- Report -->
        <template v-if="isCompleted">
          <ReportView
            v-if="showReport && report"
            :report="report"
            @export="onExport"
            @new-analysis="onNewAnalysis"
          />
          <view v-else-if="reportError" class="hb-card hb-loading">
            <text class="hb-boot-error__title">报告读取失败</text>
            <text class="hb-boot-error__desc">{{ reportError }}</text>
            <view class="hb-btn hb-btn--primary hb-mt-16" @click="loadReport">重新读取报告</view>
          </view>
          <view v-else class="hb-card hb-loading">
            <view class="hb-spinner" />
            <text class="hb-loading__text">分析已完成，正在从服务端读取已保存的报告…</text>
          </view>
        </template>

        <!-- Live / blocked / failed -->
        <AnalysisProgress
          v-else-if="isLive"
          :snapshot="snapshot"
          :ai-status="aiStatus"
          :busy="starting"
          :synced-at="syncedAt"
          @retry="onStart(true)"
          @new-analysis="onNewAnalysis"
        />

        <!-- Workspace: photos + questionnaire -->
        <view v-else class="hb-workspace hb-fade-in">
          <PhotoUploader
            :analysis-id="snapshot.id"
            :photos="snapshot.photos"
            :requirements="snapshot.requirements"
            :uploading-view="uploadingView"
            @pick="choosePhoto"
            @remove="onRemovePhoto"
            @reupload="onReupload"
          />

          <view class="hb-mt-20">
            <QuestionnaireForm
              :key="snapshot.id + ':form'"
              :initial="questionnaire"
              :submitted="snapshot.questionnaire_submitted"
              :saving="savingQuestionnaire"
              @submit="onSaveQuestionnaire"
            />
          </view>

          <!-- Launch panel -->
          <view class="hb-card hb-launch hb-mt-20">
            <view class="hb-launch__left">
              <text class="hb-eyebrow">Ready to Analyze?</text>
              <text class="hb-h3 hb-mt-8">资料就绪后，交给五个智能体</text>
              <view class="hb-launch__checks">
                <view class="hb-launch__check" :class="snapshot.photos_ready ? 'is-ok' : 'is-wait'">
                  <text class="hb-launch__mark">{{ snapshot.photos_ready ? '✓' : '·' }}</text>
                  <text>
                    照片：{{ snapshot.photos_ready ? `已通过 ${passedCount} 张，可进入分析` : `已通过 ${passedCount} 张，尚未满足要求` }}
                  </text>
                </view>
                <view class="hb-launch__check" :class="snapshot.questionnaire_submitted ? 'is-ok' : 'is-wait'">
                  <text class="hb-launch__mark">{{ snapshot.questionnaire_submitted ? '✓' : '·' }}</text>
                  <text>{{ snapshot.questionnaire_submitted ? '问卷：已保存，可在上方继续修改' : '问卷：尚未保存' }}</text>
                </view>
                <view class="hb-launch__check" :class="aiStatus && aiStatus.ready ? 'is-ok' : 'is-warn'">
                  <text class="hb-launch__mark">{{ aiStatus && aiStatus.ready ? '✓' : '!' }}</text>
                  <text>模型服务：{{ modelHint }}</text>
                </view>
              </view>
              <text v-if="launchBlockers.length" class="hb-launch__blocker">
                开始前还需完成：{{ launchBlockers.join('；') }}。
              </text>
              <text v-else class="hb-launch__blocker hb-launch__blocker--ok">
                资料已齐全。点击开始后，所有进度、步骤与报告都来自后端真实任务状态。
              </text>
            </view>
            <view class="hb-launch__right">
              <view class="hb-launch__badge">状态：{{ snapshot.state_label }}</view>
              <view
                class="hb-btn hb-btn--primary hb-btn--lg hb-launch__cta"
                :class="{ 'is-disabled': !snapshot.can_start || starting }"
                @click="snapshot.can_start && !starting && onStart(false)"
              >
                {{ starting ? '正在启动…' : '开始 AI 协同分析' }}
              </view>
              <text class="hb-launch__fine">
                预计 1–2 分钟。分析期间请保持页面打开；即使关闭，重新进入后也会从后端恢复真实状态。
              </text>
              <text v-if="aiStatus && !aiStatus.ready" class="hb-launch__warn">
                当前模型未配置完整：点击不会生成虚假结果，任务会明确停在「待接入」。
              </text>
            </view>
          </view>
        </view>
      </template>
    </view>

    <view class="hb-footer">
      <view class="hb-container hb-footer__inner">
        <view>
          <text class="hb-footer__brand">发小蜜 HairBee</text>
          <text class="hb-footer__note">AI 头皮发质分析 · 第三阶段 AI 智能体联调前端（Vue3 + TypeScript + uni-app）</text>
        </view>
        <view class="hb-footer__right">
          <text>健康问题请以医生面诊为准</text>
          <text>照片仅用于本次分析，服务端去除 EXIF 后保存</text>
        </view>
      </view>
    </view>
  </view>
</template>

<style scoped>
.hb-top-alert { margin-top: 18px; margin-bottom: 0; }
.hb-top-alert__body { flex: 1; display: flex; justify-content: space-between; gap: 14px; align-items: flex-start; }
.hb-top-alert__close { font-weight: 800; cursor: pointer; white-space: nowrap; text-decoration: underline; }

/* Hero */
.hb-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 40px;
  padding: 42px 0 30px;
}
.hb-hero.is-compact { padding: 28px 0 18px; }
.hb-hero__copy { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: flex-start; }
.hb-hero__tag {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 13px;
  border-radius: 999px;
  background: rgba(255, 250, 242, 0.72);
  border: 1px solid var(--hb-line);
  font-size: 12px;
  font-weight: 700;
  color: var(--hb-honey-deep);
  letter-spacing: 0.03em;
}
.hb-hero__tag-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--hb-honey); }
.hb-hero__title {
  font-family: var(--hb-font-serif);
  font-size: 52px;
  font-weight: 700;
  line-height: 1.22;
  letter-spacing: -0.01em;
  color: var(--hb-ink);
  margin-top: 18px;
}
.hb-hero.is-compact .hb-hero__title { font-size: 40px; }
.hb-hero__accent { color: var(--hb-clay); position: relative; }
.hb-hero__desc {
  display: block;
  font-size: 15.5px;
  line-height: 1.85;
  color: var(--hb-ink-soft);
  max-width: 640px;
  margin-top: 16px;
}
.hb-hero__chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 20px; }
.hb-hero__chip {
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-ink-soft);
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(255, 250, 242, 0.6);
  border: 1px solid var(--hb-line);
}

.hb-hero__art { flex-shrink: 0; position: relative; width: 318px; height: 318px; display: flex; align-items: center; justify-content: center; }
.hb-art-blob { position: absolute; border-radius: 50%; z-index: 0; }
.hb-art-blob--a { width: 260px; height: 260px; right: -18px; top: -6px; background: radial-gradient(circle at 35% 30%, #f2cd8c, #d7933b 70%); opacity: 0.55; filter: blur(2px); }
.hb-art-blob--b { width: 170px; height: 170px; left: -22px; bottom: -12px; background: radial-gradient(circle at 60% 40%, #ecc3a5, #c97852 75%); opacity: 0.5; }
.hb-art-card {
  position: relative;
  z-index: 1;
  width: 286px;
  border-radius: 24px;
  padding: 20px 20px 14px;
  background: rgba(255, 250, 242, 0.9);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 26px 60px rgba(80, 52, 24, 0.16);
  transform: rotate(2.2deg);
  backdrop-filter: blur(14px);
}
.hb-art-card__head { display: flex; flex-direction: column; gap: 3px; padding-bottom: 11px; border-bottom: 1px dashed var(--hb-line); margin-bottom: 6px; }
.hb-art-card__eyebrow { font-size: 9.5px; font-weight: 800; letter-spacing: 0.16em; color: var(--hb-honey-deep); }
.hb-art-card__title { font-family: var(--hb-font-serif); font-size: 20px; font-weight: 700; color: var(--hb-ink); line-height: 1.35; }
.hb-art-row { display: flex; align-items: baseline; gap: 9px; padding: 7px 0; border-bottom: 1px solid rgba(74, 52, 30, 0.06); }
.hb-art-row__idx { font-family: var(--hb-font-serif); font-size: 13px; font-weight: 700; color: var(--hb-honey-deep); width: 20px; }
.hb-art-row__name { font-size: 13.5px; font-weight: 700; color: var(--hb-ink); }
.hb-art-row__en { font-size: 10.5px; color: var(--hb-muted); letter-spacing: 0.04em; margin-left: auto; }
.hb-art-card__foot { display: flex; justify-content: space-between; padding-top: 10px; font-size: 10px; color: var(--hb-muted); letter-spacing: 0.04em; }

/* Flow strip */
.hb-flow {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  padding: 8px;
  border-radius: 22px;
  background: rgba(255, 250, 242, 0.55);
  border: 1px solid var(--hb-line);
  margin-bottom: 20px;
}
.hb-flow__item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 13px;
  border-radius: 16px;
  color: var(--hb-muted);
  transition: background 0.2s ease, color 0.2s ease;
}
.hb-flow__item.is-active { background: #fffaf2; box-shadow: 0 6px 18px rgba(72, 48, 23, 0.07); color: var(--hb-ink); }
.hb-flow__item.is-done { color: var(--hb-sage); }
.hb-flow__idx { font-family: var(--hb-font-serif); font-size: 16px; font-weight: 700; color: var(--hb-honey-deep); opacity: 0.75; }
.hb-flow__item.is-active .hb-flow__idx { opacity: 1; }
.hb-flow__text { display: flex; flex-direction: column; line-height: 1.3; min-width: 0; }
.hb-flow__label { font-size: 13px; font-weight: 800; white-space: nowrap; }
.hb-flow__en { font-size: 9.5px; letter-spacing: 0.12em; opacity: 0.7; margin-top: 2px; }
.hb-flow__now { margin-left: auto; display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 700; color: #8a5517; white-space: nowrap; }
.hb-flow__now .hb-dot { animation: hbPulse 1.4s ease-in-out infinite; }

/* Workspace */
.hb-workspace { margin-top: 4px; }

/* Launch */
.hb-launch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 32px;
  padding: 28px 30px;
  background:
    radial-gradient(circle at 90% 12%, rgba(217, 154, 61, 0.18), transparent 36%),
    var(--hb-surface);
}
.hb-launch__left { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: flex-start; }
.hb-launch__checks { display: flex; flex-direction: column; gap: 8px; margin-top: 14px; width: 100%; }
.hb-launch__check { display: flex; align-items: flex-start; gap: 9px; font-size: 13.5px; line-height: 1.65; color: var(--hb-muted); }
.hb-launch__check.is-ok { color: var(--hb-ink-soft); }
.hb-launch__check.is-warn { color: #7d4f12; }
.hb-launch__mark {
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: rgba(74, 52, 30, 0.08);
  color: var(--hb-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 800;
  margin-top: 2px;
}
.hb-launch__check.is-ok .hb-launch__mark { background: var(--hb-sage-soft); color: #3f5a46; }
.hb-launch__check.is-warn .hb-launch__mark { background: var(--hb-amber-soft); color: #7d4f12; }
.hb-launch__blocker { display: block; margin-top: 14px; font-size: 12.5px; line-height: 1.7; color: #8c3e20; }
.hb-launch__blocker--ok { color: var(--hb-sage); }
.hb-launch__right { flex-shrink: 0; width: 300px; display: flex; flex-direction: column; align-items: stretch; gap: 10px; }
.hb-launch__badge {
  align-self: flex-start;
  padding: 5px 11px;
  border-radius: 999px;
  background: rgba(74, 52, 30, 0.06);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--hb-ink-soft);
}
.hb-launch__cta { width: 100%; margin-top: 2px; }
.hb-launch__fine { font-size: 11.5px; line-height: 1.65; color: var(--hb-muted); text-align: center; }
.hb-launch__warn { font-size: 12px; line-height: 1.65; color: #7d4f12; background: var(--hb-amber-soft); padding: 9px 11px; border-radius: 11px; }

/* Loading */
.hb-loading { padding: 48px 24px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; margin-top: 8px; text-align: center; }
.hb-loading__text { font-size: 14px; color: var(--hb-muted); }
.hb-spinner {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: 3px solid rgba(180, 116, 32, 0.2);
  border-top-color: var(--hb-honey-deep);
  animation: hbSpin 0.9s linear infinite;
}
@keyframes hbSpin { to { transform: rotate(360deg); } }
.hb-boot-error { padding: 36px 28px; display: flex; flex-direction: column; align-items: center; text-align: center; margin-top: 8px; }
.hb-boot-error__title { font-family: var(--hb-font-serif); font-size: 22px; font-weight: 700; color: var(--hb-ink); }
.hb-boot-error__desc { font-size: 13.5px; line-height: 1.7; color: var(--hb-muted); margin-top: 8px; max-width: 520px; }

/* Footer */
.hb-footer { margin-top: 42px; padding: 24px 0 34px; border-top: 1px solid var(--hb-line); }
.hb-footer__inner { display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; flex-wrap: wrap; }
.hb-footer__inner > view { display: flex; flex-direction: column; gap: 3px; }
.hb-footer__brand { font-family: var(--hb-font-serif); font-size: 16px; font-weight: 700; color: var(--hb-ink); }
.hb-footer__note { font-size: 11.5px; color: var(--hb-muted); line-height: 1.6; }
.hb-footer__right { font-size: 11.5px; color: var(--hb-muted); text-align: right; }

@media (max-width: 960px) {
  .hb-hero__art { width: 270px; height: 280px; }
  .hb-art-card { width: 250px; padding: 17px 16px 12px; }
  .hb-hero__title { font-size: 44px; }
  .hb-launch { flex-direction: column; align-items: stretch; gap: 22px; }
  .hb-launch__right { width: 100%; }
}
@media (max-width: 760px) {
  .hb-hero { flex-direction: column; align-items: flex-start; gap: 20px; padding: 26px 0 20px; }
  .hb-hero__title { font-size: 36px; }
  .hb-hero.is-compact .hb-hero__title { font-size: 32px; }
  .hb-hero__desc { font-size: 14px; }
  .hb-hero__art { display: none; }
  .hb-flow { grid-template-columns: 1fr; gap: 4px; }
  .hb-flow__item { padding: 9px 11px; }
  .hb-flow__now { font-size: 10.5px; }
  .hb-launch { padding: 22px 18px; }
  .hb-footer__right { text-align: left; }
}
</style>
