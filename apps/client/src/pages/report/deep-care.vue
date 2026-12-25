<script setup lang="ts">
/**
 * 深度洗护建议
 *
 * 设计依据 PAGE_AUDIT.md §2.14 + 任务要求：
 *  - 把原来 5 张等权重「长段文字卡」重组为 3 组：清洁 / 护理 / 避雷；
 *  - 数据全部来自演示快照的 care_advice 与 ingredient_focus，不新增内容。
 */
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const demo = computed(() => appStore.demoOverview)

onShow(() => {
  ensureSessionForMode()
})

const groups = computed(() => {
  const a = demo.value?.report.care_advice
  if (!a) return []
  return [
    {
      key: 'cleanse',
      title: '清洁',
      caption: '洗头这一步做对了，后面才有效',
      icon: 'font',
      tone: 'brand' as const,
      items: [{ label: '推荐清洁方式', value: a.cleansing }]
    },
    {
      key: 'care',
      title: '护理',
      caption: '护发素与发尾，决定手感与顺滑度',
      icon: 'compose',
      tone: 'gold' as const,
      items: [
        { label: '护发素使用建议', value: a.conditioner },
        { label: '发尾护理建议', value: a.ends_care },
        { label: '日常护理习惯', value: a.daily_habits }
      ]
    },
    {
      key: 'avoid',
      title: '避雷',
      caption: '这些常见做法可能让状态反复',
      icon: 'clear',
      tone: 'warn' as const,
      items: [{ label: '需要避免的误区', value: a.avoid }]
    }
  ]
})
</script>

<template>
  <HbPage title="深度洗护建议" :back="true">
    <template v-if="appStore.isDemoMode && demo">
      <view class="deep-head">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">演示数据</HbTag>
          <HbTag variant="gray">基于演示报告</HbTag>
        </view>
        <text class="deep-head__title">把建议落到每一次洗护</text>
        <text class="deep-head__desc">按「清洁 / 护理 / 避雷」三组整理，先做对一步，再谈叠加。以下为演示内容，不构成医疗建议。</text>
      </view>

      <view class="groups">
        <view v-for="group in groups" :key="group.key" class="group" :class="`group--${group.tone}`">
          <view class="group__head">
            <view class="group__icon">
              <uni-icons :type="group.icon" size="16" :color="group.tone === 'warn' ? '#AA6B12' : '#C84262'" />
            </view>
            <view class="hb-flex-1">
              <text class="group__title">{{ group.title }}</text>
              <text class="group__caption">{{ group.caption }}</text>
            </view>
          </view>

          <view class="group__body">
            <view v-for="(item, index) in group.items" :key="item.label" class="advice" :class="{ 'advice--first': index === 0 }">
              <text class="advice__label">{{ item.label }}</text>
              <text class="advice__value">{{ item.value }}</text>
            </view>
          </view>
        </view>
      </view>

      <view class="hb-mt-5">
        <view class="hb-between">
          <text class="hb-card-title">成分关注清单</text>
          <text class="hb-link hb-press" @click="go(ROUTES.ingredients)">成分查询</text>
        </view>
        <HbCard class="hb-mt-3">
          <view v-for="(item, index) in demo.report.ingredient_focus" :key="index" class="focus">
            <text class="focus__name">{{ item.name }}</text>
            <text class="focus__reason">{{ item.reason }}</text>
          </view>
        </HbCard>
        <text class="deep-note">不会将常规化妆品成分简单认定为有害；如需排除特定成分，请在问卷与偏好中告知，推荐时会优先过滤。</text>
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
          desc="深度洗护建议会基于你的真实发质报告生成。当前报告生成链路尚未接入。"
          action-text="了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
      <HbCard class="hb-mt-4">
        <text class="hb-card-title">你将看到什么</text>
        <text class="deep-list-desc">
          按清洁 / 护理 / 避雷三组给出的具体做法，并明确区分来自问卷、照片、知识库的信息与仍无法确认的部分。
        </text>
      </HbCard>
    </template>
  </HbPage>
</template>

<style lang="scss" scoped>
.deep-head {
  padding: 2px 0 0;
}

.deep-head__title {
  display: block;
  margin-top: 12px;
  font-family: var(--hb-font-serif);
  font-size: 22px;
  line-height: 1.4;
  font-weight: 700;
  color: var(--hb-text);
}

.deep-head__desc {
  display: block;
  margin-top: 7px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.groups {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.group {
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-card);
  overflow: hidden;
}

.group__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  padding: 13px 15px;
  background: var(--hb-primary-soft);
}

.group--gold .group__head {
  background: var(--hb-accent-soft);
}

.group--warn .group__head {
  background: var(--hb-warning-soft);
}

.group__icon {
  width: 30px;
  height: 30px;
  border-radius: var(--hb-radius-sm);
  background: rgba(255, 255, 255, 0.8);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.group__title {
  display: block;
  font-size: 17px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--hb-text);
}

.group__caption {
  display: block;
  margin-top: 1px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--hb-text-2);
}

.group__body {
  padding: 4px 15px 14px;
}

.advice {
  padding-top: 12px;
  margin-top: 12px;
  border-top: 1px solid var(--hb-line);
}

.advice--first {
  margin-top: 0;
  border-top: none;
}

.advice__label {
  display: block;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--hb-text-2);
}

.advice__value {
  display: block;
  margin-top: 3px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--hb-text);
}

.focus {
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
}

.focus:first-child {
  padding-top: 0;
}

.focus:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.focus__name {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.focus__reason {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.deep-note {
  display: block;
  margin-top: 8px;
  font-size: 11px;
  line-height: 1.6;
  color: var(--hb-text-3);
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
  font-size: 12px;
  line-height: 1.65;
  color: var(--hb-text-2);
}
</style>
