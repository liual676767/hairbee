<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useDetectStore } from '@/stores/detect'
import { chooseImages, isUserCancel, previewLocalImage } from '@/adapters/platform'
import { go, ROUTES } from '@/router/navigation'
import type { DetectImage } from '@/types'

interface QualityItem {
  path: string
  sizeText: string
  dimensionText: string
  sizeOk: boolean
  resolutionOk: boolean
  readable: boolean
}

const detectStore = useDetectStore()
const running = ref(false)
const checked = ref(false)
const results = reactive<Record<string, QualityItem>>({})

const allLocalPass = computed(() => {
  if (!checked.value || !detectStore.images.length) return false
  return detectStore.images.every((img) => {
    const item = results[img.path]
    return item && item.sizeOk && item.resolutionOk && item.readable
  })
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
  try {
    const picked = await chooseImages(3 - detectStore.imageCount, 'both')
    detectStore.addImages(
      picked.map((item) => ({ path: item.path, size: item.size, source: 'album' as const, addedAt: Date.now() }))
    )
    checked.value = false
  } catch (e) {
    if (!isUserCancel(e)) uni.showToast({ title: '未能获取照片，请检查相册或相机权限', icon: 'none' })
  }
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
      results[img.path] = {
        path: img.path,
        sizeText: size ? `${(size / 1024 / 1024).toFixed(2)} MB` : '未知',
        dimensionText: readable ? `${info.width} × ${info.height}` : '无法读取',
        sizeOk: !size || size <= 10 * 1024 * 1024,
        resolutionOk: readable && Math.min(info.width, info.height) >= 240,
        readable
      }
    }
    checked.value = true
  } finally {
    running.value = false
  }
}

function goQuestionnaire() {
  go(ROUTES.questionnaire)
}
</script>

<template>
  <HbPage title="图片上传与质量检查" :back="true">
    <view class="hb-notice">
      隐私提示：照片仅用于本次授权分析。当前阶段照片只保存在本机草稿中，不会上传到服务器；真实上传、方向校正、EXIF 清理与云端质量检测将在第二阶段接入。
    </view>

    <template v-if="detectStore.images.length">
      <view class="hb-between hb-mt-4">
        <text class="hb-card-title">已选择照片（{{ detectStore.images.length }} / 3）</text>
        <text class="hb-link hb-press" @click="addMore">继续添加</text>
      </view>

      <view class="photo-grid">
        <view v-for="(img, index) in detectStore.images" :key="img.path" class="photo-item">
          <image class="photo-item__img" :src="img.path" mode="aspectFill" @click="preview(img)" />
          <view class="photo-item__remove hb-press" @click.stop="removeImage(img)">
            <uni-icons type="closeempty" size="15" color="#FFFFFF" />
          </view>
          <view class="photo-item__label">
            <text class="photo-item__name">照片 {{ index + 1 }}</text>
            <text class="photo-item__size">{{ img.size ? (img.size / 1024 / 1024).toFixed(2) + ' MB' : '本机照片' }}</text>
          </view>
        </view>
        <view v-if="detectStore.images.length < 3" class="photo-add hb-press" @click="addMore">
          <uni-icons type="plusempty" size="26" color="#C84262" />
          <text class="photo-add__text">添加照片</text>
        </view>
      </view>

      <HbCard class="hb-mt-4">
        <view class="hb-between">
          <text class="hb-card-title">本机基础自检</text>
          <HbTag :variant="checked ? (allLocalPass ? 'green' : 'gold') : 'gray'">
            {{ checked ? (allLocalPass ? '本机检查通过' : '存在需处理项') : '尚未检查' }}
          </HbTag>
        </view>
        <text class="check-desc">本机可检查文件大小、可读取性与分辨率；清晰度、亮度、过曝与头发内容相关性需要服务端图像预处理，第二阶段接入。</text>

        <view v-if="checked" class="check-list">
          <view v-for="(img, index) in detectStore.images" :key="img.path" class="check-row">
            <text class="check-row__title">照片 {{ index + 1 }} · {{ results[img.path]?.dimensionText }} · {{ results[img.path]?.sizeText }}</text>
            <view class="check-row__tags">
              <HbTag :variant="results[img.path]?.sizeOk ? 'green' : 'brand'">
                {{ results[img.path]?.sizeOk ? '大小合规（≤10MB）' : '文件过大，请压缩或重拍' }}
              </HbTag>
              <HbTag :variant="results[img.path]?.resolutionOk ? 'green' : 'brand'">
                {{ results[img.path]?.resolutionOk ? '分辨率可用' : '分辨率过低，建议重新拍摄' }}
              </HbTag>
              <HbTag variant="gray">清晰度 / 亮度 / 内容：待服务端检测</HbTag>
            </view>
          </view>
          <view v-if="!allLocalPass" class="hb-notice hb-notice--info hb-mt-3">
            有照片未通过本机基础检查，请根据提示重新拍摄或更换照片后再继续。
          </view>
        </view>

        <HbButton variant="secondary" size="md" class="hb-mt-3" :loading="running" @click="runQualityCheck">
          {{ checked ? '重新检查' : '开始质量检查' }}
        </HbButton>
      </HbCard>

      <view class="upload-actions">
        <HbButton size="lg" :disabled="checked && !allLocalPass" @click="goQuestionnaire">下一步：填写发质问卷</HbButton>
        <HbButton variant="ghost" size="md" @click="go('/pages/detect/progress')">
          了解 AI 分析进度与多智能体分工
        </HbButton>
      </view>
    </template>

    <HbCard v-else class="hb-mt-4">
      <HbEmpty
        title="还没有添加照片"
        desc="拍摄或从相册选择 1-3 张头发照片，建议包含头顶、发缝与发尾三个角度。"
        action-text="拍摄 / 选择照片"
        @action="addMore"
      />
      <view class="empty-alt">
        <text class="hb-link hb-press" @click="goQuestionnaire">暂不上传照片，直接填写问卷</text>
      </view>
    </HbCard>
  </HbPage>
</template>

<style lang="scss" scoped>
.photo-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}

.photo-item {
  position: relative;
  border-radius: 14px;
  overflow: hidden;
  background: #fff;
  box-shadow: var(--hb-shadow-card);
}

.photo-item__img {
  width: 100%;
  height: 112px;
  display: block;
  background: #f7efea;
}

.photo-item__remove {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: rgba(41, 36, 33, 0.62);
  display: flex;
  align-items: center;
  justify-content: center;
}

.photo-item__label {
  padding: 7px 8px 8px;
  display: flex;
  flex-direction: column;
}

.photo-item__name {
  font-size: 12px;
  font-weight: 500;
  color: var(--hb-text);
}

.photo-item__size {
  font-size: 10px;
  color: var(--hb-text-3);
  margin-top: 1px;
}

.photo-add {
  height: 100%;
  min-height: 148px;
  border-radius: 14px;
  border: 1.5px dashed rgba(239, 98, 125, 0.4);
  background: #fff8f7;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.photo-add__text {
  font-size: 12px;
  color: var(--hb-primary-dark);
}

.check-desc {
  display: block;
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.check-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.check-row {
  padding: 10px 12px;
  border-radius: 12px;
  background: #fbf7f4;
}

.check-row__title {
  display: block;
  font-size: 12px;
  font-weight: 500;
  color: var(--hb-text);
  margin-bottom: 6px;
}

.check-row__tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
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
</style>
