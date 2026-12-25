<script setup lang="ts">
/**
 * 检测入口
 *
 * 设计依据 docs/ui-upgrade/PAGE_AUDIT.md §2.5：
 *  1. 首屏即出现主操作（原来主按钮在第 4 屏之后）；
 *  2. 拍摄引导与要求折叠进「拍摄须知」，首屏只保留 1 个主按钮 + 1 个次按钮；
 *  3. 原「第一阶段说明」黄块 + 隐私粉块 + 要求块三套提示 → 收敛为
 *     「演示提示（HbModeBanner）」+「一行隐私声明」两种；
 *  4. 删除死代码：shots 的 icon 二次覆盖；source 恒为 'album' 的逻辑缺陷。
 */
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useDetectStore } from '@/stores/detect'
import { go, ROUTES } from '@/router/navigation'
import { chooseImages, isUserCancel } from '@/adapters/platform'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const detectStore = useDetectStore()
const picking = ref(false)
const guideOpen = ref(false)

onShow(() => {
  detectStore.loadDraft()
  ensureSessionForMode()
})

/** 拍摄角度引导：icon 只写一次，不再被 .map() 覆盖 */
const shots = [
  { index: '01', title: '头顶部位', desc: '正上方俯拍，完整拍到头顶与发根区域。', icon: 'camera' },
  { index: '02', title: '发缝与头皮', desc: '拨开发缝，对焦头皮与发根，距离 15–20 厘米。', icon: 'image' },
  { index: '03', title: '发尾与整体', desc: '拍下发中至发尾，便于观察毛躁与分叉。', icon: 'images' }
]

const rules = [
  '自然光或均匀白光，避免逆光与强烈顶光',
  '头发保持干燥，避免刚洗完的湿发',
  '关闭美颜与滤镜，避免明显色偏',
  '清晰对焦，避免过曝与模糊',
  '尽量只拍头发与头皮局部，不拍完整面部'
]

/**
 * 选图：先让用户明确选择「拍照 / 相册」，再把用户的选择作为 source 传给适配层。
 * 适配层不返回来源信息，若用 'both' 就无法准确标记，因此这里不做猜测。
 */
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
  const source = await askSource()
  if (!source) return
  picking.value = true
  try {
    const remaining = Math.max(1, 3 - detectStore.imageCount)
    const picked = await chooseImages(remaining, source)
    if (picked.length) {
      detectStore.addImages(
        picked.map((item) => ({
          path: item.path,
          size: item.size,
          source,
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

function askSource(): Promise<'camera' | 'album' | null> {
  return new Promise((resolve) => {
    uni.showActionSheet({
      itemList: ['拍摄照片', '从相册选择'],
      success: (res) => resolve(res.tapIndex === 0 ? 'camera' : 'album'),
      fail: () => resolve(null)
    })
  })
}
</script>

<template>
  <HbPage title="AI 发质检测" tab="detect">
    <HbModeBanner text="演示模式 · 检测流程为界面与交互预览，未接入真实 AI 分析" />

    <!-- 首屏：品牌标题 + 一句话 + 取景示意 + 主/次操作 -->
    <view class="entry">
      <view class="entry__head">
        <text class="entry__eyebrow">AI HAIR DIAGNOSIS</text>
        <text class="entry__title">拍下头发状态，{{ '\n' }}让分析更有依据。</text>
        <text class="entry__desc">拍照 + 8 道小题，了解头皮与发丝特点。不拍照也可以只做问卷。</text>
      </view>

      <view class="frame">
        <view class="frame__corner frame__corner--tl" />
        <view class="frame__corner frame__corner--tr" />
        <view class="frame__corner frame__corner--bl" />
        <view class="frame__corner frame__corner--br" />
        <view class="frame__parting">
          <view class="frame__parting-line" />
          <view class="frame__parting-line frame__parting-line--right" />
        </view>
        <image class="frame__bee" src="/static/brand/bee.png" mode="aspectFit" />
        <text class="frame__hint">将发缝对准取景框中央</text>
        <text class="frame__meta">{{ detectStore.imageCount }} / 3 张 · 仅本机预览</text>
      </view>

      <view class="entry__actions">
        <HbButton size="lg" icon="camera" :loading="picking" @click="pickPhotos">拍摄 / 上传头发照片</HbButton>
        <HbButton variant="secondary" size="md" icon="compose" @click="go(ROUTES.questionnaire)">仅填写问卷，跳过照片</HbButton>
      </view>

      <view class="entry__privacy">
        <uni-icons type="locked" size="12" color="#8D837C" />
        <text class="entry__privacy-text">照片只在本次授权内用于分析，默认分析后删除原始照片。</text>
        <text class="entry__privacy-link hb-press" @click="go(ROUTES.privacyAuth)">隐私说明</text>
      </view>
    </view>

    <!-- 拍摄须知：折叠 -->
    <view class="hb-mt-5">
      <view class="guide-head hb-press" @click="guideOpen = !guideOpen">
        <view class="hb-flex-1">
          <text class="guide-head__title">拍摄须知</text>
          <text class="guide-head__sub">3 个角度 + 5 条要求，拍对了分析才有依据</text>
        </view>
        <uni-icons :type="guideOpen ? 'up' : 'down'" size="16" color="#C84262" />
      </view>

      <view v-if="guideOpen" class="guide-body hb-fade-in">
        <HbCard padding="16px">
          <view class="hb-row hb-gap-2">
            <HbTag variant="brand">建议角度</HbTag>
            <text class="hb-muted">拍不到 3 张也没关系，1 张就能开始</text>
          </view>
          <view class="shot-list">
            <view v-for="shot in shots" :key="shot.index" class="shot">
              <view class="shot__icon">
                <uni-icons :type="shot.icon" size="20" color="#C84262" />
              </view>
              <view class="hb-flex-1">
                <view class="hb-row hb-gap-2">
                  <text class="shot__index">{{ shot.index }}</text>
                  <text class="shot__title">{{ shot.title }}</text>
                </view>
                <text class="shot__desc">{{ shot.desc }}</text>
              </view>
            </view>
          </view>
        </HbCard>

        <HbCard class="hb-mt-3" padding="16px">
          <HbTag variant="gold">拍摄要求</HbTag>
          <view v-for="(rule, index) in rules" :key="index" class="rule">
            <uni-icons type="checkmarkempty" size="14" color="#398F71" />
            <text class="rule__text">{{ rule }}</text>
          </view>
        </HbCard>

        <view class="guide-stage">
          <uni-icons type="info" size="14" color="#8D837C" />
          <text class="guide-stage__text">当前阶段：照片仅保存在本机草稿，不会上传服务器，也不会生成真实 AI 报告；上传与云端质检将在链路打通后启用。</text>
        </view>
      </view>
    </view>

    <view v-if="detectStore.hasDraft" class="draft hb-press" @click="go(ROUTES.uploadQuality)">
      <uni-icons type="info" size="15" color="#C84262" />
      <view class="hb-flex-1">
        <text class="draft__title">有未提交的检测草稿</text>
        <text class="draft__desc">{{ detectStore.imageCount }} 张照片 · 点击继续</text>
      </view>
      <uni-icons type="right" size="14" color="#C84262" />
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.entry {
  padding-top: 4px;
}

.entry__eyebrow {
  display: block;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.18em;
  color: var(--hb-gold-ink);
}

.entry__title {
  display: block;
  margin-top: 10px;
  font-family: var(--hb-font-serif);
  font-size: 26px;
  line-height: 1.32;
  font-weight: 700;
  color: var(--hb-text);
  white-space: pre-line;
  letter-spacing: 0.01em;
}

.entry__desc {
  display: block;
  margin-top: 9px;
  font-size: 14px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

/* 取景框（纯 CSS，不依赖图片资源） */
.frame {
  position: relative;
  height: 168px;
  margin-top: 18px;
  border-radius: var(--hb-radius-lg);
  overflow: hidden;
  background: var(--hb-gradient-warm);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.frame__corner {
  position: absolute;
  width: 20px;
  height: 20px;
  border: 0 solid rgba(255, 255, 255, 0.92);
}

.frame__corner--tl {
  top: 12px;
  left: 12px;
  border-top-width: 2px;
  border-left-width: 2px;
  border-top-left-radius: 8px;
}

.frame__corner--tr {
  top: 12px;
  right: 12px;
  border-top-width: 2px;
  border-right-width: 2px;
  border-top-right-radius: 8px;
}

.frame__corner--bl {
  bottom: 12px;
  left: 12px;
  border-bottom-width: 2px;
  border-left-width: 2px;
  border-bottom-left-radius: 8px;
}

.frame__corner--br {
  bottom: 12px;
  right: 12px;
  border-bottom-width: 2px;
  border-right-width: 2px;
  border-bottom-right-radius: 8px;
}

.frame__parting {
  position: absolute;
  top: 26px;
  bottom: 30px;
  left: 50%;
  width: 34px;
  margin-left: -17px;
  display: flex;
  flex-direction: row;
  gap: 2px;
  opacity: 0.55;
}

.frame__parting-line {
  flex: 1;
  border-radius: 8px;
  background: linear-gradient(180deg, rgba(200, 66, 98, 0) 0%, rgba(200, 66, 98, 0.34) 45%, rgba(200, 66, 98, 0) 100%);
}

.frame__parting-line--right {
  opacity: 0.7;
}

.frame__bee {
  width: 74px;
  height: 74px;
  opacity: 0.95;
}

.frame__hint {
  position: absolute;
  left: 50%;
  bottom: 26px;
  transform: translateX(-50%);
  padding: 5px 12px;
  border-radius: var(--hb-radius-pill);
  background: rgba(255, 255, 255, 0.82);
  font-size: 11px;
  font-weight: 500;
  color: var(--hb-primary-dark);
  white-space: nowrap;
}

.frame__meta {
  position: absolute;
  top: 14px;
  right: 40px;
  font-size: 11px;
  color: var(--hb-text-2);
  opacity: 0.8;
}

.entry__actions {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.entry__privacy {
  margin-top: 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  gap: 4px;
  flex-wrap: wrap;
}

.entry__privacy-text {
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
}

.entry__privacy-link {
  font-size: 11px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}

/* 拍摄须知 */
.guide-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.guide-head__title {
  display: block;
  font-size: 17px;
  font-weight: 600;
  line-height: 1.35;
  color: var(--hb-text);
}

.guide-head__sub {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-3);
}

.guide-body {
  margin-top: 12px;
}

.shot-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
}

.shot {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--hb-line);
}

.shot:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.shot__icon {
  width: 40px;
  height: 40px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-primary-soft);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.shot__index {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: var(--hb-primary-dark);
}

.shot__title {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.shot__desc {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.rule {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 8px;
  padding: 6px 0;
}

.rule__text {
  flex: 1;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.guide-stage {
  margin-top: 12px;
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 6px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.guide-stage__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.draft {
  margin-top: 16px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-primary-soft);
}

.draft__title {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.draft__desc {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-2);
}

@media (max-width: 340px) {
  .entry__title {
    font-size: 23px;
  }

  .frame {
    height: 148px;
  }
}
</style>
