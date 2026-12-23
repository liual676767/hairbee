<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbSectionHead from '@/components/HbSectionHead.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const advice = computed(() => {
  const a = demo.value?.report.care_advice
  if (!a) return []
  return [
    { label: '推荐清洁方式', value: a.cleansing, icon: 'font' },
    { label: '护发素使用建议', value: a.conditioner, icon: 'compose' },
    { label: '发尾护理建议', value: a.ends_care, icon: 'hand-up' },
    { label: '日常护理习惯', value: a.daily_habits, icon: 'calendar' },
    { label: '需要避免的误区', value: a.avoid, icon: 'clear' }
  ]
})
</script>

<template>
  <HbPage title="深度洗护建议" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="hb-row hb-gap-2">
        <HbTag variant="gold">演示数据</HbTag>
        <HbTag variant="gray">基于演示报告</HbTag>
      </view>
      <text class="hb-h2 deep-title">把洗护建议落到每一天</text>
      <text class="hb-body deep-sub">以下建议为演示内容，用于展示报告“个性化洗护建议”模块的展开形态，不构成医疗建议。</text>

      <view class="hb-mt-4">
        <HbSectionHead title="五步洗护建议" />
        <view class="deep-list">
          <HbCard v-for="item in advice" :key="item.label" padding="14px 16px">
            <view class="hb-row hb-gap-2">
              <view class="deep-icon"><uni-icons :type="item.icon" size="17" color="#C84262" /></view>
              <text class="deep-label">{{ item.label }}</text>
            </view>
            <text class="deep-value">{{ item.value }}</text>
          </HbCard>
        </view>
      </view>

      <view class="hb-mt-5">
        <HbSectionHead title="成分关注清单" subtitle="演示数据" action-text="成分查询" @action="go(ROUTES.ingredients)" />
        <HbCard>
          <view v-for="(item, index) in demo.report.ingredient_focus" :key="index" class="focus-row">
            <text class="focus-name">{{ item.name }}</text>
            <text class="focus-reason">{{ item.reason }}</text>
          </view>
        </HbCard>
        <text class="hb-muted deep-note">不会将常规化妆品成分简单认定为有害；如你有明确不耐受成分，请在问卷与偏好中告知，推荐时会优先过滤。</text>
      </view>

      <view class="deep-actions">
        <HbButton size="lg" @click="goTab('report')">返回我的报告</HbButton>
        <HbButton variant="secondary" size="md" @click="go(ROUTES.carePlan)">加入 21 天养护计划</HbButton>
      </view>
    </template>

    <template v-else>
      <HbCard class="hb-mt-3">
        <HbEmpty
          title="暂无深度洗护建议"
          desc="深度洗护建议会基于你的真实发质报告生成。报告与检测能力将在第二阶段接入。"
          action-text="了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">你将看到什么</text>
        <text class="hb-body deep-list-desc">推荐清洁方式、护发素使用建议、发尾护理建议、日常护理习惯与需要避免的误区，并明确区分来自问卷、照片、知识库的信息。</text>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.deep-title {
  display: block;
  margin-top: 14px;
}

.deep-sub {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.deep-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.deep-icon {
  width: 30px;
  height: 30px;
  border-radius: 10px;
  background: rgba(239, 98, 125, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
}

.deep-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.deep-value {
  display: block;
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.focus-row {
  padding: 10px 0;
  border-bottom: 1px solid var(--hb-line);
}

.focus-row:first-child {
  padding-top: 0;
}

.focus-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.focus-name {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.focus-reason {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.deep-note {
  display: block;
  margin-top: 8px;
  line-height: 1.6;
}

.deep-actions {
  margin-top: 22px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.deep-list-desc {
  display: block;
  margin-top: 8px;
  font-size: 13px;
}
</style>
