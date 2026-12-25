<script setup lang="ts">
/**
 * 分享海报
 *
 * 设计依据 PAGE_AUDIT.md §2.14：
 *  「保存海报图片（第二阶段接入）」按钮为禁用态，但样式与可用按钮一致 → 必须区分。
 *  处理：禁用按钮改为 HbButton disabled + 虚线描边卡式外观 + 下方原因说明，
 *  与主操作（复制分享文案）在层级、颜色、可点击性上明确不同。
 */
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

function explainDisabled() {
  uni.showModal({
    title: '保存海报图片尚未开放',
    content: '导出海报需要小程序 Canvas 绘制与相册授权，当前版本未实现，因此按钮保持禁用。我们不会用一个可点击的按钮假装功能已可用。',
    showCancel: false,
    confirmText: '我知道了'
  })
}
</script>

<template>
  <HbPage title="分享海报" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="poster-head">
        <HbTag variant="gold">演示数据</HbTag>
        <text class="poster-head__text">海报为演示版式，已默认隐藏手机号等身份信息</text>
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
            <text class="poster__foot-main">
              {{ userStore.user?.nickname || '小蜜蜂' }} 的养护记录 · {{ demo.report.generated_at }}
            </text>
            <text class="poster__foot-sub">日常洗护参考，不作为医疗诊断依据</text>
            <image class="poster__foot-bee" src="/static/brand/bee.png" mode="aspectFit" />
          </view>
        </view>
      </view>

      <view class="poster-actions">
        <HbButton size="lg" icon="paperplane" @click="copyCaption">复制分享文案</HbButton>

        <!-- 禁用态：与可用按钮在视觉与交互上明确区分 -->
        <view class="disabled-action">
          <view class="disabled-action__btn">
            <uni-icons type="download" size="16" color="#8D837C" />
            <text class="disabled-action__label">保存海报图片</text>
            <text class="disabled-action__badge">未开放</text>
          </view>
          <view class="disabled-action__reason hb-press" @click="explainDisabled">
            <uni-icons type="info" size="12" color="#8D837C" />
            <text class="disabled-action__reason-text">需要 Canvas 绘制与相册授权，当前版本未实现 · 查看原因</text>
          </view>
        </view>

        <HbButton variant="ghost" size="md" @click="goTab('report')">返回我的报告</HbButton>
      </view>

      <view class="poster-note">
        <text class="poster-note__text">
          海报不会展示手机号、用户 ID 等身份信息；不以强制分享作为查看报告的条件。
        </text>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无可生成海报的报告"
          desc="完成真实检测并生成报告后，可选择海报模板生成分享海报；默认隐藏手机号等身份信息。"
          action-text="了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <view class="poster-note hb-mt-4">
        <text class="poster-note__text">
          海报导出功能需小程序 Canvas 绘制与相册授权，当前版本未实现，因此不提供可点击的导出按钮。
        </text>
      </view>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.poster-head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.poster-head__text {
  flex: 1;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-2);
}

.poster-wrap {
  margin-top: 16px;
  display: flex;
  justify-content: center;
}

.poster {
  width: 100%;
  max-width: 330px;
  border-radius: var(--hb-radius-lg);
  overflow: hidden;
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
}

.poster__top {
  background: var(--hb-gradient-warm);
  padding: 22px 20px 18px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.poster__bee {
  width: 72px;
  height: 72px;
}

.poster__brand {
  margin-top: 8px;
  font-family: var(--hb-font-serif);
  font-size: 20px;
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 0.06em;
}

.poster__slogan {
  margin-top: 4px;
  font-size: 11px;
  color: var(--hb-text-2);
}

.poster__body {
  padding: 18px 20px 16px;
}

.poster__title {
  display: block;
  margin-top: 12px;
  font-size: 15px;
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
  padding: 5px 11px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary-soft);
  font-size: 11px;
  font-weight: 500;
  color: var(--hb-primary-dark);
}

.poster__summary {
  display: block;
  margin-top: 12px;
  font-size: 12px;
  line-height: 1.75;
  color: var(--hb-text-2);
}

.poster__advice {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-accent-soft);
}

.poster__advice-title {
  display: block;
  font-size: 11px;
  font-weight: 600;
  color: var(--hb-gold-ink);
}

.poster__advice-text {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-warning-ink);
}

.poster__foot {
  position: relative;
  padding: 14px 20px 18px;
  padding-right: 74px;
  border-top: 1px dashed var(--hb-line);
}

.poster__foot-main {
  display: block;
  font-size: 11px;
  color: var(--hb-text-2);
}

.poster__foot-sub {
  display: block;
  margin-top: 3px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.poster__foot-bee {
  position: absolute;
  right: 14px;
  bottom: 10px;
  width: 46px;
  height: 46px;
  opacity: 0.9;
}

.poster-actions {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* 禁用动作：虚线框 + 灰文字 + 明确徽标，与主按钮完全不同 */
.disabled-action {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.disabled-action__btn {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 48px;
  padding: 0 16px;
  border-radius: var(--hb-radius-pill);
  border: 1.5px dashed var(--hb-line);
  background: var(--hb-neutral-soft);
  opacity: 0.85;
}

.disabled-action__label {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text-3);
}

.disabled-action__badge {
  padding: 2px 7px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-surface);
  font-size: 11px;
  font-weight: 600;
  color: var(--hb-text-3);
}

.disabled-action__reason {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 5px;
  padding: 0 4px;
}

.disabled-action__reason-text {
  flex: 1;
  font-size: 11px;
  line-height: 1.55;
  color: var(--hb-text-3);
}

.poster-note {
  margin-top: 16px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
}

.poster-note__text {
  font-size: 11px;
  line-height: 1.65;
  color: var(--hb-text-2);
}
</style>
