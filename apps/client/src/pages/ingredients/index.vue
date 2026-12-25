<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import HbSearchBar from '@/components/HbSearchBar.vue'
import { INGREDIENTS, findIngredient, type IngredientItem } from '@/constants/ingredients'
import { go, ROUTES } from '@/router/navigation'
import { getStorage, setStorage } from '@/utils/storage'

/** 成分对比候选（最多 2 个）；键名在页面内本地定义，不改共享 storage 常量文件 */
const COMPARE_KEY = 'hb_ingredient_compare_v1'

const keyword = ref('')
const category = ref('全部')
const compareIds = ref<string[]>([])
const compareOpen = ref(false)

onShow(() => {
  compareIds.value = getStorage<string[]>(COMPARE_KEY, [])
})

const categories = computed(() => ['全部', ...Array.from(new Set(INGREDIENTS.map((item) => item.category)))])

const results = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return INGREDIENTS.filter((item) => {
    if (category.value !== '全部' && item.category !== category.value) return false
    if (!kw) return true
    return [item.name, item.enName, item.inci, item.category, item.applicable, ...item.aliases]
      .join(' ')
      .toLowerCase()
      .includes(kw)
  })
})

const comparedItems = computed(() =>
  compareIds.value.map((id) => findIngredient(id)).filter((item): item is IngredientItem => Boolean(item))
)

/** 对比表的行：全部来自已有字段，未提供的项如实标注 */
const compareRows = computed(() => {
  const items = comparedItems.value
  return [
    { label: 'INCI', values: items.map((i) => i.inci) },
    { label: '分类', values: items.map((i) => i.category) },
    { label: '主要功能', values: items.map((i) => i.functionDesc) },
    { label: '适用条件', values: items.map((i) => i.applicable) },
    { label: '注意事项', values: items.map((i) => i.caution) },
    { label: '别名', values: items.map((i) => i.aliases.join(' / ')) }
  ]
})

function openDetail(id: string) {
  go(`${ROUTES.ingredientDetail}?id=${id}`)
}

function clearSearch() {
  keyword.value = ''
  category.value = '全部'
}

function toggleCompare(id: string) {
  if (compareIds.value.includes(id)) {
    compareIds.value = compareIds.value.filter((item) => item !== id)
    setStorage(COMPARE_KEY, compareIds.value)
    return
  }
  if (compareIds.value.length >= 2) {
    uni.showToast({ title: '最多同时对比 2 个成分', icon: 'none' })
    return
  }
  compareIds.value = [...compareIds.value, id]
  setStorage(COMPARE_KEY, compareIds.value)
  uni.showToast({ title: '已加入对比', icon: 'none' })
}

function removeCompare(id: string) {
  compareIds.value = compareIds.value.filter((item) => item !== id)
  setStorage(COMPARE_KEY, compareIds.value)
}

function clearCompare() {
  compareIds.value = []
  setStorage(COMPARE_KEY, [])
}

/** 一句话结论只复用 functionDesc + applicable，不新增功效描述 */
function conclusion(item: IngredientItem): string {
  return `${item.functionDesc}适用：${item.applicable}。`
}
</script>

<template>
  <HbPage title="成分百科" :back="true">
    <view class="ig-search">
      <HbSearchBar v-model="keyword" placeholder="搜索成分中文名、英文名或 INCI" />
    </view>

    <view class="ig-cats">
      <scroll-view class="ig-cats__scroll" scroll-x :show-scrollbar="false">
        <view class="ig-cats__inner">
          <HbChip
            v-for="item in categories"
            :key="item"
            :label="item"
            size="sm"
            :active="category === item"
            @click="category = category === item ? '全部' : item"
          />
        </view>
      </scroll-view>
    </view>

    <view class="ig-bar">
      <text class="ig-bar__count">
        {{ keyword || category !== '全部' ? `筛选结果 ${results.length} 项` : `基础成分条目 ${INGREDIENTS.length} 项` }}
      </text>
      <view class="ig-bar__compare" :class="{ 'ig-bar__compare--on': compareIds.length > 0 }" @click="compareOpen = true">
        <uni-icons type="tune" size="14" :color="compareIds.length ? '#C84262' : '#716963'" />
        <text class="ig-bar__compare-text">对比{{ compareIds.length ? `（${compareIds.length}/2）` : '' }}</text>
      </view>
    </view>

    <view v-if="compareIds.length" class="ig-picked">
      <HbChip v-for="id in compareIds" :key="id" :label="findIngredient(id)?.name || id" size="sm" active closable @close="removeCompare(id)" />
      <text class="ig-picked__hint">{{ compareIds.length === 2 ? '可以查看对比表了' : '再选 1 个成分即可对比' }}</text>
    </view>

    <view v-if="results.length" class="ig-list">
      <view v-for="item in results" :key="item.id" class="ig-card" @click="openDetail(item.id)">
        <view class="ig-card__head">
          <view class="ig-card__titles">
            <text class="ig-card__name">{{ item.name }}</text>
            <text class="ig-card__inci">{{ item.inci }}</text>
          </view>
          <view class="ig-card__compare" :class="{ 'ig-card__compare--on': compareIds.includes(item.id) }" @click.stop="toggleCompare(item.id)">
            <uni-icons
              :type="compareIds.includes(item.id) ? 'checkmarkempty' : 'plusempty'"
              size="13"
              :color="compareIds.includes(item.id) ? '#C84262' : '#8D837C'"
            />
            <text class="ig-card__compare-text">{{ compareIds.includes(item.id) ? '已选' : '对比' }}</text>
          </view>
        </view>

        <view class="ig-card__tags">
          <HbTag variant="brand">{{ item.category }}</HbTag>
          <HbTag v-for="alias in item.aliases.slice(0, 2)" :key="alias" variant="gray">{{ alias }}</HbTag>
        </view>

        <text class="ig-card__conclusion">{{ conclusion(item) }}</text>

        <view class="ig-card__foot">
          <text class="ig-card__hair">适用：{{ item.applicable }}</text>
          <text class="ig-card__more">详情 ›</text>
        </view>
      </view>
    </view>

    <HbCard v-else class="hb-mt-3">
      <HbEmpty
        compact
        title="没有找到匹配的成分条目"
        desc="当前仅收录少量基础科普条目，可换一个关键词或分类；完整成分库需经知识库审核后接入。"
        action-text="查看全部条目"
        @action="clearSearch"
      />
    </HbCard>

    <view class="hb-notice hb-notice--muted hb-mt-4">
      第一阶段仅提供少量基础成分科普条目（待知识库审核流程统一审核入库）。成分信息仅用于洗护知识参考，不会将常规化妆品成分简单认定为有害。
    </view>

    <view class="ig-links">
      <HbButton variant="ghost" size="md" @click="go(ROUTES.profile)">去设置我的排除成分</HbButton>
      <HbButton variant="ghost" size="md" @click="go(ROUTES.advisor)">问一问 AI 洗护顾问</HbButton>
    </view>

    <!-- 成分对比弹层 -->
    <view v-if="compareOpen" class="ig-mask" @click="compareOpen = false">
      <view class="ig-sheet" @click.stop>
        <view class="ig-sheet__bar" />
        <view class="ig-sheet__head">
          <text class="ig-sheet__title">成分对比</text>
          <view class="ig-sheet__close" @click="compareOpen = false">
            <uni-icons type="closeempty" size="18" color="#716963" />
          </view>
        </view>

        <view v-if="comparedItems.length === 2" class="ig-sheet__body">
          <view class="ig-compare__heads">
            <text class="ig-compare__corner">对比项</text>
            <view v-for="item in comparedItems" :key="item.id" class="ig-compare__head">
              <text class="ig-compare__name">{{ item.name }}</text>
              <text class="ig-compare__inci">{{ item.inci }}</text>
            </view>
          </view>
          <view v-for="row in compareRows" :key="row.label" class="ig-compare__row">
            <text class="ig-compare__key">{{ row.label }}</text>
            <view v-for="(value, index) in row.values" :key="index" class="ig-compare__val">
              <text class="ig-compare__text">{{ value }}</text>
            </view>
          </view>
          <text class="ig-compare__note">
            对比仅并列展示已验证的基础字段，不生成「哪个更好」的结论；成分是否适合需结合完整配方与个人头皮状况判断。
          </text>
        </view>

        <view v-else class="ig-sheet__empty">
          <text class="ig-sheet__empty-text">请先选择 2 个成分（当前 {{ comparedItems.length }}/2）。</text>
          <text class="ig-sheet__empty-desc">在列表卡片右侧点「对比」即可加入；已选的成分会显示在页面顶部。</text>
        </view>

        <view class="ig-sheet__foot">
          <view class="ig-sheet__reset" @click="clearCompare">清空</view>
          <view class="ig-sheet__done" @click="compareOpen = false">完成</view>
        </view>
      </view>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.ig-search {
  margin-top: 2px;
}

.ig-cats {
  margin-top: 10px;
}

.ig-cats__scroll {
  width: 100%;
  white-space: nowrap;
}

.ig-cats__inner {
  display: inline-flex;
  flex-direction: row;
  gap: 8px;
  padding: 2px 0 4px;
}

.ig-bar {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 12px;
}

.ig-bar__count {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.ig-bar__compare {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 4px;
  height: 30px;
  padding: 0 12px;
  border-radius: var(--hb-radius-pill);
  border: 1px solid var(--hb-line);
  background: var(--hb-surface);
}

.ig-bar__compare--on {
  border-color: var(--hb-primary);
  background: var(--hb-primary-soft);
}

.ig-bar__compare-text {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-text-2);
}

.ig-bar__compare--on .ig-bar__compare-text {
  color: var(--hb-primary-dark);
}

.ig-picked {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
}

.ig-picked__hint {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.ig-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ig-card {
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 14px;
}

.ig-card__head {
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.ig-card__titles {
  flex: 1;
  min-width: 0;
}

.ig-card__name {
  font-size: var(--hb-font-md);
  font-weight: 600;
  color: var(--hb-text);
}

.ig-card__inci {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  letter-spacing: 0.02em;
}

.ig-card__compare {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 3px;
  height: 26px;
  padding: 0 9px;
  border-radius: var(--hb-radius-pill);
  border: 1px solid var(--hb-line);
  flex-shrink: 0;
}

.ig-card__compare--on {
  border-color: var(--hb-primary);
  background: var(--hb-primary-soft);
}

.ig-card__compare-text {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.ig-card__compare--on .ig-card__compare-text {
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.ig-card__tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.ig-card__conclusion {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.ig-card__foot {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--hb-line);
}

.ig-card__hair {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  flex: 1;
  min-width: 0;
}

.ig-card__more {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-primary-dark);
  flex-shrink: 0;
}

.ig-links {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* ---------- 对比弹层 ---------- */
.ig-mask {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 90;
  background: rgba(41, 36, 33, 0.42);
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
}

.ig-sheet {
  width: 100%;
  max-width: var(--hb-max-width);
  margin: 0 auto;
  max-height: 84vh;
  border-radius: var(--hb-radius-lg) var(--hb-radius-lg) 0 0;
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-sheet);
  display: flex;
  flex-direction: column;
  padding-bottom: env(safe-area-inset-bottom);
}

.ig-sheet__bar {
  width: 36px;
  height: 4px;
  border-radius: 2px;
  background: var(--hb-line);
  margin: 8px auto 0;
}

.ig-sheet__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px 6px;
}

.ig-sheet__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.ig-sheet__close {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--hb-neutral-soft);
}

.ig-sheet__body {
  flex: 1;
  overflow-y: auto;
  padding: 6px 16px 12px;
}

.ig-compare__heads {
  display: flex;
  flex-direction: row;
  gap: 6px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--hb-line);
}

.ig-compare__corner {
  width: 64px;
  flex-shrink: 0;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.ig-compare__head {
  flex: 1;
  min-width: 0;
}

.ig-compare__name {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.4;
}

.ig-compare__inci {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.ig-compare__row {
  display: flex;
  flex-direction: row;
  gap: 6px;
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
}

.ig-compare__key {
  width: 64px;
  flex-shrink: 0;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.ig-compare__val {
  flex: 1;
  min-width: 0;
}

.ig-compare__text {
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-2);
}

.ig-compare__note {
  display: block;
  margin-top: 12px;
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-text-3);
}

.ig-sheet__empty {
  padding: 20px 16px 12px;
}

.ig-sheet__empty-text {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
}

.ig-sheet__empty-desc {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-sm);
  line-height: 1.65;
  color: var(--hb-text-2);
}

.ig-sheet__foot {
  display: flex;
  flex-direction: row;
  gap: 10px;
  padding: 10px 16px 16px;
  border-top: 1px solid var(--hb-line);
}

.ig-sheet__reset,
.ig-sheet__done {
  flex: 1;
  height: 44px;
  border-radius: var(--hb-radius-pill);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--hb-font-base);
}

.ig-sheet__reset {
  border: 1px solid var(--hb-line);
  color: var(--hb-text-2);
}

.ig-sheet__done {
  background: var(--hb-primary);
  color: var(--hb-surface);
  font-weight: 600;
}

@media (prefers-reduced-motion: reduce) {
  .ig-card,
  .ig-sheet {
    transition: none;
  }
}
</style>
