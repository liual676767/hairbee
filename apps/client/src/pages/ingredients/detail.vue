<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import { INGREDIENTS, findIngredient } from '@/constants/ingredients'
import { useAppStore } from '@/stores/app'
import { go, ROUTES } from '@/router/navigation'
import { getStorage, setStorage } from '@/utils/storage'
import { ensureSessionForMode } from '@/utils/session'

const COMPARE_KEY = 'hb_ingredient_compare_v1'

const appStore = useAppStore()
const id = ref('')
const compareIds = ref<string[]>([])

onLoad((query) => {
  id.value = query?.id ? decodeURIComponent(String(query.id)) : ''
})

onShow(() => {
  compareIds.value = getStorage<string[]>(COMPARE_KEY, [])
  // 直接进入本页（非从百科列表跳转）时也需要演示快照，否则「相关商品联动」会误判为无关联
  ensureSessionForMode()
})

const item = computed(() => findIngredient(id.value))

const inCompare = computed(() => compareIds.value.includes(id.value))

/** 相关商品联动：演示商品只有需求匹配依据，按成分「适用条件」文字命中，命中不到就如实说明 */
const relatedProducts = computed(() => {
  if (!item.value || !appStore.isDemoMode || !appStore.demoOverview) return []
  const needle = item.value.applicable
  const words = ['控油', '保湿', '蓬松', '烫染', '温和', '去屑', '发尾', '油', '干'].filter((word) => needle.includes(word))
  if (!words.length) return []
  return appStore.demoOverview.recommendations.filter((rec) => {
    const text = [rec.name, rec.reason, ...rec.match_basis].join(' ')
    return words.some((word) => text.includes(word))
  })
})

const sections = computed(() => {
  if (!item.value) return []
  return [
    {
      key: 'function',
      title: '功效',
      rows: [
        { label: '主要功能', value: item.value.functionDesc },
        { label: '常见用途', value: item.value.usage }
      ]
    },
    {
      key: 'usage',
      title: '适用与禁忌',
      rows: [
        { label: '适用条件', value: item.value.applicable },
        { label: '注意事项', value: item.value.caution }
      ]
    },
    {
      key: 'meta',
      title: '资料来源',
      rows: [
        { label: '来源', value: item.value.source },
        { label: '审核状态', value: item.value.reviewStatus }
      ]
    }
  ]
})

function toggleCompare() {
  if (!item.value) return
  if (compareIds.value.includes(id.value)) {
    compareIds.value = compareIds.value.filter((row) => row !== id.value)
    setStorage(COMPARE_KEY, compareIds.value)
    uni.showToast({ title: '已移出对比', icon: 'none' })
    return
  }
  if (compareIds.value.length >= 2) {
    uni.showToast({ title: '最多同时对比 2 个成分', icon: 'none' })
    return
  }
  compareIds.value = [...compareIds.value, id.value]
  setStorage(COMPARE_KEY, compareIds.value)
  uni.showToast({ title: '已加入对比，可在成分百科查看对比表', icon: 'none' })
}

function openRelated(rank: number) {
  go(`${ROUTES.productDetail}?id=demo-${rank}`)
}
</script>

<template>
  <HbPage title="成分详情" :back="true">
    <template v-if="item">
      <!-- 基本信息 -->
      <view class="igd-hero">
        <view class="hb-row hb-gap-2 hb-wrap">
          <HbTag variant="gold">{{ item.category }}</HbTag>
          <HbTag variant="gray">基础科普 · 待审核</HbTag>
        </view>
        <text class="igd-hero__name">{{ item.name }}</text>
        <text class="igd-hero__en">{{ item.enName }}</text>
        <view class="igd-hero__inci-row">
          <text class="igd-hero__inci-label">INCI</text>
          <text class="igd-hero__inci">{{ item.inci }}</text>
        </view>
        <view class="igd-hero__aliases">
          <text class="igd-hero__alias-label">别名</text>
          <HbChip v-for="alias in item.aliases" :key="alias" :label="alias" size="sm" />
        </view>
      </view>

      <!-- 结构化分区 -->
      <HbCard v-for="section in sections" :key="section.key" class="hb-mt-4">
        <text class="igd-section__title">{{ section.title }}</text>
        <view v-for="row in section.rows" :key="row.label" class="igd-row">
          <text class="igd-row__key">{{ row.label }}</text>
          <text class="igd-row__val">{{ row.value }}</text>
        </view>
      </HbCard>

      <!-- 相关商品联动 -->
      <HbCard class="hb-mt-4">
        <view class="hb-between">
          <text class="igd-section__title">相关商品联动</text>
          <HbTag v-if="appStore.isDemoMode" variant="gold">演示数据</HbTag>
        </view>
        <view v-if="relatedProducts.length" class="igd-related">
          <view v-for="rec in relatedProducts" :key="rec.rank" class="igd-related__item" @click="openRelated(rec.rank)">
            <view class="igd-related__visual">
              <view class="igd-related__cap" />
              <view class="igd-related__body">{{ rec.brand.slice(-1) }}</view>
            </view>
            <view class="igd-related__main">
              <text class="igd-related__brand">{{ rec.brand }}</text>
              <text class="igd-related__name">{{ rec.name }}</text>
            </view>
            <uni-icons type="right" size="14" color="#8D837C" />
          </view>
          <text class="igd-related__note">
            仅按演示商品的匹配依据文字做了关键词关联，不代表该商品真实含有此成分（演示商品未接入真实成分表）。
          </text>
        </view>
        <text v-else class="igd-related__empty">
          当前演示数据中没有与该成分「适用条件」直接关联的商品；接入真实成分表后才能做准确的商品联动。
        </text>
      </HbCard>

      <view class="hb-notice hb-notice--muted hb-mt-4">
        本条目为通用成分基础科普，尚未经过知识库人工审核流程，不作为功效承诺或医疗建议；不会将常规化妆品成分简单认定为有害。
      </view>

      <!-- 操作区 -->
      <view class="igd-actions">
        <view class="igd-actions__compare" :class="{ 'igd-actions__compare--on': inCompare }" @click="toggleCompare">
          <uni-icons :type="inCompare ? 'checkmarkempty' : 'plusempty'" size="15" :color="inCompare ? '#C84262' : '#716963'" />
          <text class="igd-actions__compare-text">{{ inCompare ? '已加入对比' : '加入对比' }}</text>
        </view>
        <view class="igd-actions__link" @click="go(ROUTES.ingredients)">
          <text class="igd-actions__link-text">查看对比表</text>
        </view>
      </view>

      <view class="igd-buttons">
        <HbButton size="lg" @click="go(ROUTES.profile)">在偏好中设置排除成分</HbButton>
        <HbButton variant="secondary" size="md" @click="go(ROUTES.ingredients)">继续查询其他成分</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.advisor)">问一问 AI 洗护顾问</HbButton>
      </view>

      <view class="hb-mt-4">
        <text class="igd-section__title">其他基础条目</text>
        <view class="igd-others">
          <HbChip
            v-for="other in INGREDIENTS.filter((row) => row.id !== item?.id).slice(0, 6)"
            :key="other.id"
            :label="other.name"
            size="sm"
            @click="go(`${ROUTES.ingredientDetail}?id=${other.id}`)"
          />
        </view>
      </view>
    </template>

    <HbCard v-else class="hb-mt-3">
      <HbEmpty
        title="未找到该成分条目"
        desc="当前仅收录少量基础科普条目，请返回成分百科重新选择。"
        action-text="返回成分百科"
        @action="go(ROUTES.ingredients)"
      />
    </HbCard>
  </HbPage>
</template>

<style lang="scss" scoped>
.igd-hero {
  border-radius: var(--hb-radius-lg);
  padding: 18px 16px;
  background: var(--hb-gradient-warm);
}

.igd-hero__name {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-2xl);
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.35;
}

.igd-hero__en {
  display: block;
  margin-top: 3px;
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
}

.igd-hero__inci-row {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 6px;
  margin-top: 8px;
}

.igd-hero__inci-label {
  font-size: var(--hb-font-xs);
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--hb-gold-ink);
}

.igd-hero__inci {
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
}

.igd-hero__aliases {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
}

.igd-hero__alias-label {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.igd-section__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.igd-row {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: 12px;
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
}

.igd-row:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.igd-row__key {
  width: 70px;
  flex-shrink: 0;
  font-size: var(--hb-font-sm);
  color: var(--hb-text-3);
  line-height: 1.6;
}

.igd-row__val {
  flex: 1;
  min-width: 0;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.igd-related {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.igd-related__item {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  padding: 8px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-bg);
}

.igd-related__visual {
  width: 42px;
  height: 52px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-primary-soft);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.igd-related__cap {
  width: 12px;
  height: 4px;
  border-radius: 2px 2px 0 0;
  background: var(--hb-primary-dark);
}

.igd-related__body {
  width: 22px;
  height: 28px;
  border-radius: 5px 5px 6px 6px;
  background: var(--hb-primary);
  color: var(--hb-surface);
  font-size: var(--hb-font-xs);
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.igd-related__main {
  flex: 1;
  min-width: 0;
}

.igd-related__brand {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.igd-related__name {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.4;
}

.igd-related__note {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-3);
}

.igd-related__empty {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-3);
}

.igd-actions {
  display: flex;
  flex-direction: row;
  gap: 10px;
  margin-top: 16px;
}

.igd-actions__compare {
  flex: 1;
  height: 44px;
  border-radius: var(--hb-radius-pill);
  border: 1px solid var(--hb-line);
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: center;
  gap: 5px;
}

.igd-actions__compare--on {
  border-color: var(--hb-primary);
  background: var(--hb-primary-soft);
}

.igd-actions__compare-text {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text-2);
}

.igd-actions__compare--on .igd-actions__compare-text {
  color: var(--hb-primary-dark);
}

.igd-actions__link {
  flex: 1;
  height: 44px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
  display: flex;
  align-items: center;
  justify-content: center;
}

.igd-actions__link-text {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-surface);
}

.igd-buttons {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.igd-others {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
</style>
