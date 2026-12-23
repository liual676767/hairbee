<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { goTab } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

function copyText(text: string, tip = '已复制到剪贴板') {
  uni.setClipboardData({
    data: text,
    success: () => uni.showToast({ title: tip, icon: 'none' })
  })
}

function copyCaption() {
  const text = appStore.isDemoMode
    ? '【演示数据】发小蜜 HairBee：懂你的发质，选对每一次洗护。用 AI 拍照 + 简单问卷了解头皮与发丝特点，获取个性化日常洗护参考。（示例文案，非真实检测结果）'
    : '发小蜜 HairBee：懂你的发质，选对每一次洗护。'
  copyText(text, '分享文案已复制')
}

function exportPoster() {
  uni.showModal({
    title: '海报导出将在第二阶段接入',
    content: '第一阶段提供海报版式预览与文案复制。图片导出需要使用小程序 Canvas 与相册授权，将在海报模板模块上线后启用。',
    showCancel: false,
    confirmText: '我知道了'
  })
}
</script>

<template>
  <HbPage title="分享海报" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="hb-notice hb-notice--info">
        演示数据：海报预览为演示版式，已默认隐藏手机号等身份信息，不展示医疗诊断式结论。
      </view>

      <view class="poster-wrap">
        <view class="poster">
          <view class="poster__top">
            <image class="poster__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
            <text class="poster__brand">发小蜜 HairBee</text>
            <text class="poster__slogan">懂你的发质，选对每一次洗护。</text>
          </view>
          <view class="poster__body">
            <view class="hb-row hb-gap-2">
              <HbTag variant="gold">演示数据</HbTag>
              <HbTag variant="gray">非真实检测结果</HbTag>
            </view>
            <text class="poster__title">我的发质关键词</text>
            <view class="poster__tags">
              <text v-for="tag in demo.report.tags" :key="tag" class="poster__tag">{{ tag }}</text>
            </view>
            <text class="poster__summary">{{ demo.report.core_summary }}</text>
            <view class="poster__advice">
              <text class="poster__advice-title">今日洗护小贴士</text>
              <text class="poster__advice-text">{{ demo.report.care_advice.cleansing }}</text>
            </view>
          </view>
          <view class="poster__foot">
            <text class="poster__foot-main">{{ userStore.user?.nickname || '小蜜蜂' }} 的养护记录 · {{ demo.report.generated_at }}</text>
            <text class="poster__foot-sub">日常洗护参考，不作为医疗诊断依据</text>
            <image class="poster__foot-bee" src="/static/brand/bee.png" mode="aspectFit" />
          </view>
        </view>
      </view>

      <view class="poster-actions">
        <HbButton size="lg" icon="paperplane" @click="copyCaption">复制分享文案</HbButton>
        <HbButton variant="secondary" size="md" icon="download" @click="exportPoster">保存海报图片（第二阶段接入）</HbButton>
        <HbButton variant="ghost" size="md" @click="goTab('report')">返回我的报告</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无可生成海报的报告"
          desc="完成真实检测并生成报告后，可选择海报模板生成分享海报；默认隐藏手机号等身份信息。"
          action-text="去了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <view class="hb-notice hb-notice--muted hb-mt-4">
        海报导出功能将在海报模板模块上线后启用，需要小程序 Canvas 绘制与相册授权；不会以强制分享作为获取核心报告的条件。
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.poster-wrap {
  margin-top: 16px;
  display: flex;
  justify-content: center;
}

.poster {
  width: 100%;
  max-width: 330px;
  border-radius: 24px;
  overflow: hidden;
  background: #fff;
  box-shadow: 0 16px 40px rgba(41, 36, 33, 0.12);
}

.poster__top {
  background: linear-gradient(155deg, #ffe4e8 0%, #ffd9cd 55%, #ffe9c8 100%);
  padding: 22px 20px 18px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.poster__bee {
  width: 78px;
  height: 78px;
}

.poster__brand {
  margin-top: 8px;
  font-size: 20px;
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 1px;
}

.poster__slogan {
  margin-top: 4px;
  font-size: 12px;
  color: var(--hb-text-2);
}

.poster__body {
  padding: 18px 20px 16px;
}

.poster__title {
  display: block;
  margin-top: 12px;
  font-size: 16px;
  font-weight: 600;
  color: var(--hb-text);
}

.poster__tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.poster__tag {
  font-size: 12px;
  color: var(--hb-primary-dark);
  background: rgba(239, 98, 125, 0.09);
  border-radius: 999px;
  padding: 5px 11px;
  font-weight: 500;
}

.poster__summary {
  display: block;
  margin-top: 12px;
  font-size: 13px;
  line-height: 1.75;
  color: var(--hb-text-2);
}

.poster__advice {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #fff7e8;
}

.poster__advice-title {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: #8a5a00;
}

.poster__advice-text {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.65;
  color: #7c5206;
}

.poster__foot {
  position: relative;
  padding: 14px 20px 18px;
  border-top: 1px dashed var(--hb-line);
  padding-right: 74px;
}

.poster__foot-main {
  display: block;
  font-size: 11px;
  color: var(--hb-text-2);
}

.poster__foot-sub {
  display: block;
  margin-top: 3px;
  font-size: 10px;
  color: var(--hb-text-3);
}

.poster__foot-bee {
  position: absolute;
  right: 14px;
  bottom: 10px;
  width: 48px;
  height: 48px;
}

.poster-actions {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
