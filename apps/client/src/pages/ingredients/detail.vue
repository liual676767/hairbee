<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { findIngredient } from '@/constants/ingredients'
import { go, ROUTES } from '@/router/navigation'

const id = ref('')
const item = computed(() => findIngredient(id.value))

onLoad((query) => {
  id.value = query?.id ? decodeURIComponent(String(query.id)) : ''
})

const sections = computed(() => {
  if (!item.value) return []
  return [
    { label: '主要功能', value: item.value.functionDesc },
    { label: '常见用途', value: item.value.usage },
    { label: '注意事项', value: item.value.caution },
    { label: '适用条件', value: item.value.applicable },
    { label: '资料来源', value: item.value.source }
  ]
})
</script>

<template>
  <HbPage title="成分详情" :back="true">
    <template v-if="item">
      <view class="ing-hero">
        <view class="hb-row hb-gap-2">
          <HbTag variant="gold">{{ item.category }}</HbTag>
          <HbTag variant="gray">{{ item.reviewStatus }}</HbTag>
        </view>
        <text class="ing-hero__name">{{ item.name }}</text>
        <text class="ing-hero__en">{{ item.enName }}</text>
        <text class="ing-hero__inci">INCI：{{ item.inci }}</text>
      </view>

      <HbCard class="hb-mt-4">
        <view v-for="(section, index) in sections" :key="section.label" class="ing-section" :class="{ 'ing-section--last': index === sections.length - 1 }">
          <text class="ing-section__label">{{ section.label }}</text>
          <text class="ing-section__value">{{ section.value }}</text>
        </view>
      </HbCard>

      <HbCard class="hb-mt-4">
        <text class="hb-card-title">成分别名</text>
        <view class="ing-aliases">
          <HbTag v-for="alias in item.aliases" :key="alias" variant="gray">{{ alias }}</HbTag>
        </view>
      </HbCard>

      <view class="hb-notice hb-notice--muted hb-mt-4">
        本条目为通用成分基础科普，尚未经过知识库人工审核流程，不作为功效承诺或医疗建议；不会将常规化妆品成分简单认定为有害。正式成分库与来源追溯将在第三阶段上线。
      </view>

      <view class="ing-actions">
        <HbButton size="lg" @click="go(ROUTES.profile)">在偏好中设置排除成分</HbButton>
        <HbButton variant="secondary" size="md" @click="go(ROUTES.ingredients)">继续查询其他成分</HbButton>
        <HbButton variant="ghost" size="md" @click="go(ROUTES.advisor)">问一问 AI 洗护顾问</HbButton>
      </view>
    </template>

    <HbCard v-else class="hb-mt-3">
      <HbEmpty
        title="未找到该成分条目"
        desc="当前仅收录少量基础科普条目，请返回成分查询重新选择。"
        action-text="返回成分查询"
        @action="go(ROUTES.ingredients)"
      />
    </HbCard>
  </HbPage>
</template>

<style lang="scss" scoped>
.ing-hero {
  border-radius: 20px;
  padding: 18px 16px;
  background: linear-gradient(150deg, #fff2ec 0%, #fff6e6 100%);
}

.ing-hero__name {
  display: block;
  margin-top: 12px;
  font-size: 25px;
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.35;
}

.ing-hero__en {
  display: block;
  margin-top: 4px;
  font-size: 13px;
  color: var(--hb-text-2);
}

.ing-hero__inci {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: var(--hb-text-3);
}

.ing-section {
  padding: 12px 0;
  border-bottom: 1px solid var(--hb-line);
}

.ing-section:first-child {
  padding-top: 0;
}

.ing-section--last {
  border-bottom: none;
  padding-bottom: 0;
}

.ing-section__label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.ing-section__value {
  display: block;
  margin-top: 4px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--hb-text-2);
}

.ing-aliases {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.ing-actions {
  margin-top: 20px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
