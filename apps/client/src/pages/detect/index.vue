<script setup lang="ts">
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import HbSectionHead from '@/components/HbSectionHead.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useDetectStore } from '@/stores/detect'
import { go, ROUTES } from '@/router/navigation'
import { chooseImages, isUserCancel } from '@/adapters/platform'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const detectStore = useDetectStore()
const picking = ref(false)

onShow(() => {
  detectStore.loadDraft()
  ensureSessionForMode()
})

const shots = [
  { index: '01', title: '头顶部位照片', desc: '从正上方俯拍，完整拍到头顶与发根区域。', icon: 'camera' },
  { index: '02', title: '发缝及头皮局部', desc: '拨开发缝，对焦头皮与发根，距离约 15-20 厘米。', icon: 'image' },
  { index: '03', title: '发尾及整体发丝', desc: '拍下发中至发尾的整体状态，便于观察毛躁与分叉。', icon: 'photos' }
].map((item, i) => ({ ...item, icon: ['camera', 'image', 'images'][i] }))

const rules = [
  '自然光或均匀白光环境，避免逆光与强烈顶光',
  '头发处于正常干燥状态，避免刚洗完湿发拍摄',
  '关闭美颜与滤镜，避免明显色偏',
  '照片清晰对焦，避免过度曝光与模糊',
  '尽量只拍头发与头皮局部，不拍摄完整面部'
]

async function pickPhotos() {
  if (picking.value) return
  if (!appStore.privacyAccepted) {
    uni.showModal({
      title: '需要先确认隐私授权',
      content: '上传照片前，请先阅读并同意照片处理说明。',
      confirmText: '去确认',
      cancelText: '取消',
      success: (res) => {
        if (res.confirm) go(ROUTES.privacyConsent)
      }
    })
    return
  }
  picking.value = true
  try {
    const remaining = Math.max(1, 3 - detectStore.imageCount)
    const picked = await chooseImages(remaining, 'both')
    if (picked.length) {
      detectStore.addImages(
        picked.map((item, index) => ({
          path: item.path,
          size: item.size,
          source: index >= 0 ? 'album' : 'camera',
          addedAt: Date.now()
        }))
      )
      go(ROUTES.uploadQuality)
    }
  } catch (e: any) {
    if (!isUserCancel(e)) {
      uni.showToast({ title: '无法打开相机或相册，请检查系统权限后重试', icon: 'none', duration: 2400 })
    }
  } finally {
    picking.value = false
  }
}

function goQuestionnaire() {
  go(ROUTES.questionnaire)
}
</script>

<template>
  <HbPage title="AI 拍照检测" tab="detect">
    <HbModeBanner text="演示模式 · 检测流程为界面与交互预览" />

    <view class="detect-hero">
      <view class="detect-hero__text">
        <HbTag variant="brand">AI 发质检测</HbTag>
        <text class="detect-hero__title">拍下头发状态，{{ '\n' }}让分析更有依据。</text>
        <text class="detect-hero__desc">拍照 + 8 道简单问卷，了解头皮与发丝特点。</text>
      </view>
      <image class="detect-hero__bee" src="/static/brand/bee.png" mode="aspectFit" />
    </view>

    <view class="hb-notice hb-mt-3">
      第一阶段说明：拍照、本地预览、问卷草稿保存已可用；图片上传接口与 AI 分析任务将在第二阶段接入，当前不会生成真实 AI 报告。
    </view>

    <view class="hb-mt-5">
      <HbSectionHead title="拍摄引导" subtitle="建议拍摄 3 个角度" />
      <view class="shot-list">
        <view v-for="shot in shots" :key="shot.index" class="shot-item">
          <view class="shot-item__visual">
            <uni-icons :type="shot.icon" size="24" color="#C84262" />
          </view>
          <view class="hb-flex-1">
            <view class="hb-row hb-gap-2">
              <text class="shot-item__index">{{ shot.index }}</text>
              <text class="shot-item__title">{{ shot.title }}</text>
            </view>
            <text class="shot-item__desc">{{ shot.desc }}</text>
          </view>
        </view>
      </view>
    </view>

    <view class="hb-mt-5">
      <HbSectionHead title="拍摄要求" />
      <HbCard variant="flat" padding="14px 16px">
        <view v-for="(rule, index) in rules" :key="index" class="rule-row">
          <uni-icons type="checkmarkempty" size="15" color="#398F71" />
          <text class="rule-row__text">{{ rule }}</text>
        </view>
      </HbCard>
    </view>

    <view class="hb-mt-5">
      <HbSectionHead title="照片处理与隐私" />
      <HbCard variant="warm" padding="16px">
        <text class="hb-body privacy-note">照片仅用于本次授权范围内的分析，默认分析结束后删除原始照片；如需保存照片，我们会单独征求你的授权。上传前你可以随时查看数据用途与删除方式。</text>
        <view class="hb-row hb-between hb-mt-3">
          <text class="hb-link hb-press" @click="go(ROUTES.privacyAuth)">查看隐私与授权管理</text>
          <text class="hb-muted">当前草稿照片：{{ detectStore.imageCount }} / 3 张</text>
        </view>
      </HbCard>
    </view>

    <view class="detect-actions">
      <HbButton size="lg" icon="camera" :loading="picking" @click="pickPhotos">拍摄 / 上传头发照片</HbButton>
      <HbButton variant="secondary" size="md" icon="compose" @click="goQuestionnaire">暂不上传照片，仅填写问卷</HbButton>
      <text class="detect-actions__hint">仅基于问卷的分析结果会明确标注“仅基于问卷”，不会冒充照片分析。</text>
    </view>

    <view v-if="detectStore.hasDraft" class="draft-bar hb-press" @click="go(ROUTES.uploadQuality)">
      <uni-icons type="info" size="16" color="#C84262" />
      <text class="draft-bar__text">你有未提交的检测草稿，点击继续</text>
      <uni-icons type="right" size="14" color="#C84262" />
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.detect-hero {
  position: relative;
  overflow: hidden;
  border-radius: 22px;
  padding: 20px 18px;
  background: linear-gradient(150deg, #fff1ec 0%, #ffe6e6 100%);
  display: flex;
  flex-direction: row;
  align-items: center;
}

.detect-hero__text {
  flex: 1;
  min-width: 0;
  padding-right: 8px;
}

.detect-hero__title {
  display: block;
  margin-top: 10px;
  font-size: 23px;
  line-height: 1.4;
  font-weight: 700;
  color: var(--hb-text);
  white-space: pre-line;
}

.detect-hero__desc {
  display: block;
  margin-top: 8px;
  font-size: 13px;
  color: var(--hb-text-2);
}

.detect-hero__bee {
  width: 104px;
  height: 104px;
  flex-shrink: 0;
}

.shot-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.shot-item {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  background: #fff;
  border-radius: 16px;
  padding: 12px 14px;
  box-shadow: var(--hb-shadow-card);
}

.shot-item__visual {
  width: 50px;
  height: 50px;
  border-radius: 14px;
  background: linear-gradient(160deg, #fff3f2 0%, #fdeee2 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.shot-item__index {
  font-size: 11px;
  font-weight: 700;
  color: var(--hb-primary);
  letter-spacing: 0.5px;
}

.shot-item__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.shot-item__desc {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.rule-row {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 5px 0;
}

.rule-row__text {
  font-size: 13px;
  line-height: 1.55;
  color: var(--hb-text-2);
  flex: 1;
}

.privacy-note {
  display: block;
  font-size: 13px;
}

.detect-actions {
  margin-top: 22px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.detect-actions__hint {
  text-align: center;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-3);
}

.draft-bar {
  margin-top: 14px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(239, 98, 125, 0.08);
}

.draft-bar__text {
  flex: 1;
  font-size: 13px;
  color: var(--hb-primary-dark);
  font-weight: 500;
}
</style>
