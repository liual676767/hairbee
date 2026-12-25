<script setup lang="ts">
/**
 * 上传质量检查
 *
 * 设计依据 PAGE_AUDIT.md §2.6：
 *  1. 质检结论从「通过 / 不通过」升级为「通过 / 建议重拍 + 具体原因」，
 *     原因直接来自已执行的尺寸 / 可读性 / 分辨率检查结果，不猜测清晰度；
 *  2. 统一使用 HbCard / HbEmpty，去掉自绘卡片与组件混用；
 *  3. 保留诚实标注：本机检查、不上传、不生成报告。
 */
import { computed, reactive, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useDetectStore } from '@/stores/detect'
import { chooseImages, isUserCancel, previewLocalImage } from '@/adapters/platform'
import { go, ROUTES } from '@/router/navigation'
import type { DetectImage } from '@/types'

type Verdict = 'pass' | 'retake' | 'unchecked'

interface QualityItem {
  path: string
  sizeText: string
  dimensionText: string
  sizeOk: boolean
  resolutionOk: boolean
  readable: boolean
  /** 具体重拍原因，按检查项逐条列出；为空表示可继续 */
  reasons: string[]
}

const MAX_SIZE = 10 * 1024 * 1024
const MIN_EDGE = 240

const appStore = useAppStore()
const detectStore = useDetectStore()
const running = ref(false)
const checked = ref(false)
const results = reactive<Record<string, QualityItem>>({})

const items = computed(() =>
  detectStore.images.map((img) => ({
    img,
    result: results[img.path] as QualityItem | undefined
  }))
)

const passCount = computed(() => items.value.filter((i) => i.result && i.result.reasons.length === 0).length)
const retakeCount = computed(() => items.value.filter((i) => i.result && i.result.reasons.length > 0).length)

const overallVerdict = computed<Verdict>(() => {
  if (!checked.value || !detectStore.images.length) return 'unchecked'
  return retakeCount.value > 0 ? 'retake' : 'pass'
})

const verdictTag = computed(() => {
  if (overallVerdict.value === 'pass') return { variant: 'green' as const, text: '本机检查通过' }
  if (overallVerdict.value === 'retake') return { variant: 'gold' as const, text: `建议重拍 ${retakeCount.value} 张` }
  return { variant: 'gray' as const, text: '尚未检查' }
})

onShow(() => {
  detectStore.loadDraft()
})

function getImageInfo(path: string): Promise<{ width: number; height: number }> {
  return new Promise((resolve) => {
    uni.getImageInfo({
      src: path,
      success: (res) => resolve({ width: res.width || 0, height: res.height || 0 }),
      fail: () => resolve({ width: 0, height: 0 })
    })
  })
}

async function addMore() {
  if (detectStore.imageCount >= 3) {
    uni.showToast({ title: '最多上传 3 张照片', icon: 'none' })
    return
  }
  const source = await askSource()
  if (!source) return
  try {
    const picked = await chooseImages(3 - detectStore.imageCount, source)
    detectStore.addImages(
      picked.map((item) => ({ path: item.path, size: item.size, source, addedAt: Date.now() }))
    )
    checked.value = false
  } catch (e) {
    if (!isUserCancel(e)) uni.showToast({ title: '未能获取照片，请检查相册或相机权限', icon: 'none' })
  }
}

function askSource(): Promise<'camera' | 'album' | null> {
  return new Promise((resolve) => {
    uni.showActionSheet({
      itemList: ['拍摄照片', '从相册选择'],
      success: (res) => resolve(res.tapIndex === 0 ? 'camera' : 'album'),
      fail: () => resolve(null)
    })
  })
}

function removeImage(img: DetectImage) {
  detectStore.removeImage(img.path)
  delete results[img.path]
  if (!detectStore.images.length) checked.value = false
}

function preview(img: DetectImage) {
  previewLocalImage(
    img.path,
    detectStore.images.map((item) => item.path)
  )
}

async function runQualityCheck() {
  if (running.value) return
  if (!detectStore.images.length) {
    uni.showToast({ title: '请先选择或拍摄至少一张照片', icon: 'none' })
    return
  }
  running.value = true
  checked.value = false
  try {
    for (const img of detectStore.images) {
      const info = await getImageInfo(img.path)
      const size = img.size || 0
      const readable = info.width > 0 && info.height > 0
      const sizeOk = !size || size <= MAX_SIZE
      const resolutionOk = readable && Math.min(info.width, info.height) >= MIN_EDGE
      const reasons: string[] = []
      if (!sizeOk) reasons.push(`文件 ${(size / 1024 / 1024).toFixed(1)} MB 超过 10 MB，请压缩或重拍`)
      if (!readable) reasons.push('无法读取图片尺寸，文件可能已损坏，请重新拍摄或换一张')
      else if (!resolutionOk) reasons.push(`短边仅 ${Math.min(info.width, info.height)}px，低于 ${MIN_EDGE}px，请靠近一些重拍`)
      results[img.path] = {
        path: img.path,
        sizeText: size ? `${(size / 1024 / 1024).toFixed(2)} MB` : '未知',
        dimensionText: readable ? `${info.width} × ${info.height}` : '无法读取',
        sizeOk,
        resolutionOk,
        readable,
        reasons
      }
    }
    checked.value = true
  } finally {
    running.value = false
  }
}

function goQuestionnaire() {
  if (overallVerdict.value === 'retake') {
    uni.showModal({
      title: '仍有照片建议重拍',
      content: '照片质量问题会影响可观察的信息量，但不会阻止你继续。你可以先重拍，也可以带着现有照片继续填写问卷。',
      confirmText: '继续填写问卷',
      cancelText: '先去重拍',
      success: (res) => {
        if (res.confirm) go(ROUTES.questionnaire)
      }
    })
    return
  }
  if (!checked.value) {
    uni.showModal({
      title: '尚未做本机检查',
      content: '建议先执行一次本机检查（大小 / 可读性 / 分辨率），确认照片可用后再继续。也可以直接继续填写问卷。',
      confirmText: '直接继续',
      cancelText: '先检查',
      success: (res) => {
        if (res.confirm) go(ROUTES.questionnaire)
        else runQualityCheck()
      }
    })
    return
  }
  go(ROUTES.questionnaire)
}
</script>

<template>
  <HbPage title="照片质量检查" :back="true">
    <view class="quality-note">
      <uni-icons type="locked" size="12" color="#8D837C" />
      <text class="quality-note__text">照片只保存在本机草稿，不会上传服务器。下方为可验证的本机检查项。</text>
    </view>

    <template v-if="detectStore.images.length">
      <view class="hb-between hb-mt-4">
        <text class="hb-card-title">已选照片 · {{ detectStore.images.length }} / 3</text>
        <text v-if="detectStore.images.length < 3" class="hb-link hb-press" @click="addMore">继续添加</text>
      </view>

      <view class="photo-grid">
        <view v-for="(item, index) in items" :key="item.img.path" class="photo">
          <image class="photo__img" :src="item.img.path" mode="aspectFill" @click="preview(item.img)" />
          <view class="photo__remove hb-press" @click.stop="removeImage(item.img)">
            <uni-icons type="closeempty" size="14" color="#FFFFFF" />
          </view>
          <view class="photo__foot">
            <text class="photo__name">照片 {{ index + 1 }}</text>
            <text class="photo__source">{{ item.img.source === 'camera' ? '拍照' : '相册' }}</text>
          </view>
          <view
            v-if="item.result"
            class="photo__badge"
            :class="item.result.reasons.length ? 'photo__badge--retake' : 'photo__badge--pass'"
          >
            {{ item.result.reasons.length ? '重拍' : '通过' }}
          </view>
        </view>
        <view v-if="detectStore.images.length < 3" class="photo-add hb-press" @click="addMore">
          <uni-icons type="plusempty" size="24" color="#C84262" />
          <text class="photo-add__text">添加照片</text>
        </view>
      </view>

      <HbCard class="hb-mt-4">
        <view class="hb-between">
          <text class="hb-card-title">本机基础检查</text>
          <HbTag :variant="verdictTag.variant">{{ verdictTag.text }}</HbTag>
        </view>
        <text class="check-desc">可验证项：文件大小、可读取性、分辨率。清晰度 / 亮度 / 过曝 / 拍摄内容相关性需要服务端图像预处理，当前阶段不判断，避免给出看似精确的假结论。</text>

        <view v-if="checked" class="verdicts">
          <view v-for="(item, index) in items" :key="item.img.path" class="verdict">
            <view class="verdict__head">
              <text class="verdict__title">照片 {{ index + 1 }}</text>
              <text class="verdict__meta">{{ item.result?.dimensionText }} · {{ item.result?.sizeText }}</text>
            </view>
            <view v-if="item.result && item.result.reasons.length === 0" class="verdict__ok">
              <uni-icons type="checkmarkempty" size="14" color="#398F71" />
              <text class="verdict__ok-text">通过：大小、可读取性与分辨率均满足要求</text>
            </view>
            <view v-else class="verdict__reasons">
              <view v-for="(reason, i) in item.result?.reasons || []" :key="i" class="verdict__reason">
                <view class="verdict__dot" />
                <text class="verdict__reason-text">{{ reason }}</text>
              </view>
            </view>
            <text class="verdict__pending">清晰度 / 亮度 / 内容相关性：待服务端检测</text>
          </view>

          <view v-if="overallVerdict === 'retake'" class="verdict-summary">
            <uni-icons type="info" size="14" color="#7C5206" />
            <text class="verdict-summary__text">
              有 {{ retakeCount }} 张建议重拍。重拍后信息量更完整；如条件不允许，也可以带着现有照片继续。
            </text>
          </view>
          <view v-else class="verdict-summary verdict-summary--pass">
            <uni-icons type="checkmarkempty" size="14" color="#398F71" />
            <text class="verdict-summary__text">{{ passCount }} 张照片通过本机基础检查，可以继续填写问卷。</text>
          </view>
        </view>

        <HbButton variant="secondary" size="md" class="hb-mt-3" :loading="running" @click="runQualityCheck">
          {{ checked ? '重新检查' : '开始质量检查' }}
        </HbButton>
      </HbCard>

      <view class="upload-actions">
        <HbButton size="lg" @click="goQuestionnaire">下一步：填写发质问卷</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.analysisProgress)">了解分析流程与阶段说明</HbButton>
      </view>
    </template>

    <HbCard v-else class="hb-mt-4">
      <HbEmpty
        title="还没有添加照片"
        desc="拍摄或从相册选择 1–3 张头发照片，建议包含头顶、发缝与发尾三个角度。"
        action-text="拍摄 / 选择照片"
        @action="addMore"
      />
      <view class="empty-alt">
        <text class="hb-link hb-press" @click="goQuestionnaire">不上传照片，直接填写问卷</text>
      </view>
    </HbCard>

    <view v-if="appStore.isDemoMode" class="demo-foot">
      <text class="demo-foot__text">演示模式：本地检查结果仅用于说明质检流程，不代表真实图像质量评估。</text>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.quality-note {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 5px;
  padding: 9px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.quality-note__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.photo-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.photo {
  position: relative;
  border-radius: var(--hb-radius-md);
  overflow: hidden;
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.photo__img {
  width: 100%;
  height: 104px;
  display: block;
  background: var(--hb-neutral-soft);
}

.photo__remove {
  position: absolute;
  top: 5px;
  right: 5px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: rgba(41, 36, 33, 0.62);
  display: flex;
  align-items: center;
  justify-content: center;
}

.photo__foot {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 6px 7px;
  gap: 4px;
}

.photo__name {
  font-size: 11px;
  font-weight: 500;
  color: var(--hb-text);
}

.photo__source {
  font-size: 11px;
  color: var(--hb-text-3);
  flex-shrink: 0;
}

.photo__badge {
  position: absolute;
  left: 5px;
  top: 5px;
  padding: 2px 6px;
  border-radius: var(--hb-radius-sm);
  font-size: 11px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--hb-surface);
}

.photo__badge--pass {
  background: var(--hb-success);
}

.photo__badge--retake {
  background: var(--hb-warning);
}

.photo-add {
  min-height: 132px;
  border-radius: var(--hb-radius-md);
  border: 1.5px dashed rgba(239, 98, 125, 0.4);
  background: var(--hb-primary-soft);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.photo-add__text {
  font-size: 11px;
  color: var(--hb-primary-dark);
}

.check-desc {
  display: block;
  margin-top: 8px;
  font-size: 11px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.verdicts {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
}

.verdict {
  padding: 10px 0;
  border-top: 1px solid var(--hb-line);
}

.verdict__head {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.verdict__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.verdict__meta {
  font-size: 11px;
  color: var(--hb-text-3);
  font-variant-numeric: tabular-nums;
}

.verdict__ok {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 5px;
  margin-top: 6px;
}

.verdict__ok-text {
  flex: 1;
  font-size: 12px;
  line-height: 1.5;
  color: var(--hb-success);
}

.verdict__reasons {
  margin-top: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.verdict__reason {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 6px;
}

.verdict__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--hb-warning);
  margin-top: 6px;
  flex-shrink: 0;
}

.verdict__reason-text {
  flex: 1;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text);
}

.verdict__pending {
  display: block;
  margin-top: 6px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.verdict-summary {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 6px;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
}

.verdict-summary--pass {
  background: var(--hb-neutral-soft);
}

.verdict-summary__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-warning-ink);
}

.verdict-summary--pass .verdict-summary__text {
  color: var(--hb-success);
}

.upload-actions {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.empty-alt {
  text-align: center;
  padding: 4px 0 6px;
}

.demo-foot {
  margin-top: 18px;
}

.demo-foot__text {
  display: block;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-3);
  text-align: center;
}
</style>
