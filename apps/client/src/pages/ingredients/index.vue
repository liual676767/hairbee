<script setup lang="ts">
import { computed, ref } from 'vue'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { INGREDIENTS } from '@/constants/ingredients'
import { go, ROUTES } from '@/router/navigation'

const keyword = ref('')
const searched = ref(false)

const results = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return INGREDIENTS
  return INGREDIENTS.filter((item) =>
    [item.name, item.enName, item.inci, item.category, ...item.aliases].join(' ').toLowerCase().includes(kw)
  )
})

function search() {
  searched.value = true
}

function openDetail(id: string) {
  go(`${ROUTES.ingredientDetail}?id=${id}`)
}

function clearSearch() {
  keyword.value = ''
  searched.value = false
}
</script>

<template>
  <HbPage title="成分查询" :back="true">
    <view class="ing-search">
      <view class="ing-search__box">
        <uni-icons type="search" size="18" color="#8D837C" />
        <input
          v-model="keyword"
          class="ing-search__input"
          placeholder="输入成分中文名、英文名或 INCI"
          confirm-type="search"
          maxlength="40"
          @confirm="search"
        />
        <uni-icons v-if="keyword" type="clear" size="18" color="#B9AEA7" @click="clearSearch" />
      </view>
      <HbButton size="md" :block="false" @click="search">查询</HbButton>
    </view>

    <view class="hb-notice hb-notice--muted hb-mt-3">
      第一阶段仅提供少量基础成分科普条目（待第三阶段知识库审核流程统一审核入库）。成分信息仅用于洗护知识参考，不会将常规化妆品成分简单认定为有害。
    </view>

    <view class="hb-between hb-mt-4">
      <text class="hb-card-title">{{ searched && keyword.trim() ? `查询结果（${results.length}）` : `基础成分条目（${INGREDIENTS.length}）` }}</text>
      <HbTag variant="gray">待审核入库</HbTag>
    </view>

    <view v-if="results.length" class="ing-list">
      <view v-for="item in results" :key="item.id" class="ing-item hb-press" @click="openDetail(item.id)">
        <view class="ing-item__head">
          <text class="ing-item__name">{{ item.name }}</text>
          <uni-icons type="right" size="15" color="#B9AEA7" />
        </view>
        <text class="ing-item__en">{{ item.inci }} · {{ item.category }}</text>
        <text class="ing-item__func">{{ item.functionDesc }}</text>
        <view class="ing-item__tags">
          <HbTag variant="gray">别名：{{ item.aliases.join(' / ') }}</HbTag>
        </view>
      </view>
    </view>
    <HbCard v-else class="hb-mt-4">
      <HbEmpty
        compact
        title="没有找到匹配的成分条目"
        desc="当前仅收录了少量基础科普条目，完整成分库将在第三阶段接入。"
        action-text="查看全部条目"
        @action="clearSearch"
      />
    </HbCard>

    <view class="ing-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.profile)">去设置我的排除成分</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.advisor)">问一问 AI 洗护顾问</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.ing-search {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}

.ing-search__box {
  flex: 1;
  height: 42px;
  border-radius: 999px;
  background: #fff;
  padding: 0 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  box-shadow: var(--hb-shadow-card);
}

.ing-search__input {
  flex: 1;
  height: 42px;
  font-size: 13px;
  color: var(--hb-text);
}

.ing-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 10px;
}

.ing-item {
  background: #fff;
  border-radius: 16px;
  padding: 13px 14px;
  box-shadow: var(--hb-shadow-card);
}

.ing-item__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.ing-item__name {
  font-size: 15px;
  font-weight: 600;
  color: var(--hb-text);
}

.ing-item__en {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.ing-item__func {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.ing-item__tags {
  margin-top: 8px;
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
}

.ing-links {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
</style>
