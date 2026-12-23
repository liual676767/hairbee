<script setup lang="ts">
import { computed } from 'vue'
import type { Photo, Requirements } from '@/types'
import { PHOTO_VIEWS } from '@/constants'
import { photoFileUrl } from '@/api/client'

const props = defineProps<{
  analysisId: string
  photos: Photo[]
  requirements: Requirements
  uploadingView: string | null
  disabled?: boolean
}>()

const emit = defineEmits<{
  (e: 'pick', view: string): void
  (e: 'remove', photoId: string): void
  (e: 'reupload', view: string, photoId: string): void
}>()

const passedPhotos = computed(() => props.photos.filter((p) => p.quality_passed))
const requiredViews = computed(() =>
  PHOTO_VIEWS.filter((v) => props.requirements.required_views.includes(v.value)),
)

function latestFor(view: string): Photo | null {
  const list = props.photos.filter((p) => p.view_type === view)
  return list.length ? list[list.length - 1] : null
}

function viewDone(view: string): boolean {
  return passedPhotos.value.some((p) => p.view_type === view)
}

function requiredHint(view: string): string {
  if (props.requirements.required_views.includes(view)) {
    return viewDone(view) ? '必需 · 已就绪' : '必需 · 待完成'
  }
  return viewDone(view) ? '可选 · 已上传' : '可选'
}

function statusText(photo: Photo): string {
  if (!photo.quality_passed) return '未通过质检'
  if (photo.quality_status === 'warn') return '可用 · 建议优化'
  return '质检通过'
}

function statusTone(photo: Photo): string {
  if (!photo.quality_passed) return 'danger'
  return photo.quality_status === 'warn' ? 'amber' : 'sage'
}

function formatBytes(n: number): string {
  if (n >= 1024 * 1024) return `${(n / 1024 / 1024).toFixed(1)} MB`
  return `${Math.max(1, Math.round(n / 1024))} KB`
}

const cards = computed(() =>
  PHOTO_VIEWS.map((view) => {
    const photo = latestFor(view.value)
    return {
      view,
      photo,
      done: viewDone(view.value),
      hint: requiredHint(view.value),
      statusText: photo ? statusText(photo) : '',
      statusTone: photo ? statusTone(photo) : 'neutral',
      busy: props.uploadingView === view.value,
    }
  }),
)
</script>

<template>
  <view class="hb-card hb-photos">
    <view class="hb-photos__head">
      <view class="hb-photos__intro">
        <text class="hb-eyebrow">Photo Check</text>
        <text class="hb-h2">先拍两张清晰照片</text>
        <text class="hb-sub">
          至少 {{ requirements.min_photos }} 张，需包含「头顶 / 发缝」与「前额发际线」。上传后立即做本地技术质检
          （分辨率、清晰度、亮度），质检不是 AI 结论。
        </text>
      </view>
      <view class="hb-photos__req">
        <view v-for="v in requiredViews" :key="v.value" class="hb-req-chip" :class="{ 'is-done': viewDone(v.value) }">
          <text class="hb-req-chip__mark">{{ viewDone(v.value) ? '✓' : '·' }}</text>
          <text>{{ v.title }}</text>
        </view>
      </view>
    </view>

    <view class="hb-photo-grid">
      <view v-for="card in cards" :key="card.view.value" class="hb-photo-card">
        <view class="hb-photo-card__top">
          <view class="hb-photo-card__title-wrap">
            <text class="hb-photo-card__idx">{{ card.view.mark }}</text>
            <view class="hb-photo-card__titles">
              <text class="hb-photo-card__title">{{ card.view.title }}</text>
              <text class="hb-photo-card__hint">{{ card.view.subtitle }}</text>
            </view>
          </view>
          <view
            class="hb-pill"
            :class="card.done ? 'hb-pill--sage' : card.view.required ? 'hb-pill--amber' : 'hb-pill--neutral'"
          >
            {{ card.hint }}
          </view>
        </view>

        <view v-if="card.photo" class="hb-photo-card__body">
          <view class="hb-photo-card__preview">
            <image
              class="hb-photo-card__img"
              :src="photoFileUrl(analysisId, card.photo.id)"
              mode="aspectFill"
            />
            <view class="hb-photo-card__badge" :class="`hb-photo-card__badge--${card.statusTone}`">
              <text>{{ card.statusText }}</text>
            </view>
          </view>

          <view class="hb-quality">
            <text class="hb-quality__summary">{{ card.photo.quality.summary }}</text>
            <view class="hb-quality__metrics">
              <text class="hb-metric">{{ card.photo.width }}×{{ card.photo.height }}</text>
              <text class="hb-metric">清晰度 {{ card.photo.quality.metrics.sharpness }}</text>
              <text class="hb-metric">亮度 {{ Math.round(card.photo.quality.metrics.brightness) }}</text>
              <text class="hb-metric">{{ formatBytes(card.photo.size_bytes) }}</text>
            </view>
            <view v-if="card.photo.quality.issues.length" class="hb-quality__issues">
              <text
                v-for="(issue, idx) in card.photo.quality.issues"
                :key="idx"
                class="hb-quality__issue"
                :class="issue.severity === 'fail' ? 'is-fail' : 'is-warn'"
              >
                {{ issue.message }}
              </text>
            </view>
            <text class="hb-quality__note">
              本地技术质检 · 非 AI 诊断 · {{ card.photo.quality.method }}
            </text>
          </view>

          <view class="hb-photo-card__actions">
            <view
              v-if="!card.photo.quality_passed"
              class="hb-btn hb-btn--primary hb-btn--sm"
              :class="{ 'is-disabled': disabled || card.busy }"
              @click="!disabled && !card.busy && emit('reupload', card.view.value, card.photo.id)"
            >
              {{ card.busy ? '上传质检中…' : '重新上传' }}
            </view>
            <view
              class="hb-btn hb-btn--ghost hb-btn--sm"
              :class="{ 'is-disabled': disabled || !!uploadingView }"
              @click="!disabled && !uploadingView && emit('remove', card.photo.id)"
            >
              移除
            </view>
          </view>
        </view>

        <view v-else class="hb-photo-card__empty" :class="{ 'is-busy': card.busy }">
          <view class="hb-photo-card__frame">
            <view class="hb-photo-card__frame-icon">
              <view class="hb-frame-line hb-frame-line--h" />
              <view class="hb-frame-line hb-frame-line--v" />
            </view>
            <text class="hb-photo-card__frame-text">
              {{ card.busy ? '正在上传并质检…' : '还没有照片' }}
            </text>
          </view>
          <view
            class="hb-btn hb-btn--soft hb-btn--sm hb-photo-card__pick"
            :class="{ 'is-disabled': disabled || !!uploadingView }"
            @click="!disabled && !uploadingView && emit('pick', card.view.value)"
          >
            {{ card.busy ? '处理中…' : '选择照片' }}
          </view>
        </view>
      </view>
    </view>

    <view class="hb-photos__foot">
      <text>拍摄建议：光线均匀、对焦清晰、让头皮自然露出；不要美颜或过度磨皮。</text>
      <text>照片会在服务端去除 EXIF 等元数据并重编码；仅用于本次分析。</text>
    </view>
  </view>
</template>

<style scoped>
.hb-photos { padding: 28px 30px; }
.hb-photos__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 22px;
}
.hb-photos__intro { display: flex; flex-direction: column; align-items: flex-start; max-width: 640px; }
.hb-photos__req { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }
.hb-req-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(74, 52, 30, 0.06);
  color: var(--hb-muted);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}
.hb-req-chip.is-done { background: var(--hb-sage-soft); color: #3f5a46; }
.hb-req-chip__mark { font-size: 11px; }

.hb-photo-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}
.hb-photo-card {
  border: 1px solid var(--hb-line);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.52);
  padding: 16px;
  display: flex;
  flex-direction: column;
  min-height: 300px;
}
.hb-photo-card__top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}
.hb-photo-card__title-wrap { display: flex; align-items: flex-start; gap: 9px; min-width: 0; }
.hb-photo-card__titles { min-width: 0; }
.hb-photo-card__idx {
  font-family: var(--hb-font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--hb-honey-deep);
  line-height: 1.3;
  flex-shrink: 0;
}
.hb-photo-card__title { display: block; font-size: 14.5px; font-weight: 700; color: var(--hb-ink); line-height: 1.35; }
.hb-photo-card__hint { display: block; font-size: 11.5px; color: var(--hb-muted); line-height: 1.5; margin-top: 2px; }
.hb-photo-card__top .hb-pill { font-size: 11px; padding: 4px 9px; flex-shrink: 0; }

.hb-photo-card__body { display: flex; flex-direction: column; gap: 10px; flex: 1; }
.hb-photo-card__preview {
  position: relative;
  border-radius: 14px;
  overflow: hidden;
  background: #e9dfd0;
  aspect-ratio: 4 / 3;
}
.hb-photo-card__img { width: 100%; height: 100%; display: block; }
.hb-photo-card__badge {
  position: absolute;
  left: 8px;
  top: 8px;
  padding: 4px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  background: rgba(255, 250, 242, 0.92);
  backdrop-filter: blur(6px);
}
.hb-photo-card__badge--sage { color: #38533f; }
.hb-photo-card__badge--amber { color: #805214; }
.hb-photo-card__badge--danger { color: var(--hb-danger); }

.hb-quality { display: flex; flex-direction: column; gap: 6px; }
.hb-quality__summary { font-size: 12px; line-height: 1.55; color: var(--hb-ink-soft); }
.hb-quality__metrics { display: flex; flex-wrap: wrap; gap: 5px; }
.hb-metric {
  font-size: 10.5px;
  padding: 3px 7px;
  border-radius: 6px;
  background: rgba(74, 52, 30, 0.06);
  color: var(--hb-muted);
  white-space: nowrap;
}
.hb-quality__issues { display: flex; flex-direction: column; gap: 4px; }
.hb-quality__issue { font-size: 11.5px; line-height: 1.5; padding: 6px 8px; border-radius: 8px; }
.hb-quality__issue.is-fail { background: var(--hb-danger-soft); color: #7e281e; }
.hb-quality__issue.is-warn { background: var(--hb-amber-soft); color: #6d4711; }
.hb-quality__note { font-size: 10.5px; color: var(--hb-muted); line-height: 1.4; }
.hb-photo-card__actions { display: flex; gap: 8px; margin-top: auto; padding-top: 4px; }

.hb-photo-card__empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  border: 1.5px dashed var(--hb-line-strong);
  border-radius: 14px;
  padding: 18px 12px;
  background: rgba(246, 239, 227, 0.45);
  min-height: 205px;
}
.hb-photo-card__empty.is-busy { border-color: var(--hb-honey); background: var(--hb-honey-soft); }
.hb-photo-card__frame { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.hb-photo-card__frame-icon {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: var(--hb-honey-soft);
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
}
.hb-frame-line { position: absolute; background: #b47420; border-radius: 2px; }
.hb-frame-line--h { width: 18px; height: 2px; }
.hb-frame-line--v { width: 2px; height: 18px; }
.hb-photo-card__frame-text { font-size: 12.5px; color: var(--hb-muted); }
.hb-photo-card__pick { margin-top: 2px; }

.hb-photos__foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px 24px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--hb-line);
  font-size: 11.5px;
  color: var(--hb-muted);
  line-height: 1.6;
}

@media (max-width: 960px) {
  .hb-photos__head { flex-direction: column; align-items: flex-start; }
  .hb-photos__req { justify-content: flex-start; }
}
@media (max-width: 760px) {
  .hb-photos { padding: 22px 18px; }
  .hb-photo-grid { grid-template-columns: 1fr; }
  .hb-photo-card { min-height: 0; }
  .hb-photo-card__empty { min-height: 150px; }
}
</style>
