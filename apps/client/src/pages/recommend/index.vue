<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import HbTag from '@/components/HbTag.vue'
import HbChip from '@/components/HbChip.vue'
import HbSearchBar from '@/components/HbSearchBar.vue'
import HbProductCard from '@/components/HbProductCard.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'
import { STORAGE_KEYS, getStorage, setStorage } from '@/utils/storage'
import { ensureSessionForMode } from '@/utils/session'
import type { DemoRecommendation } from '@/types'

type TabKey = 'personal' | 'all'
type SortKey = 'match' | 'price-asc' | 'price-desc'
type PriceBand = 'all' | 'low' | 'mid' | 'high'

const appStore = useAppStore()
const userStore = useUserStore()
const demo = computed(() => appStore.demoOverview)

const activeTab = ref<TabKey>('personal')
const category = ref('全部')
const sort = ref<SortKey>('match')
const priceBand = ref<PriceBand>('all')
const selectedBrands = ref<string[]>([])
const selectedEffects = ref<string[]>([])
const sheetOpen = ref(false)
/** 只读搜索框占位（真正的输入在独立搜索页） */
const searchPlaceholder = ref('')
const favorites = ref<string[]>([])

/** 8 个需求分类（就地筛选；关键词只用于在演示数据中检索，不虚构商品） */
const categories = [
  { label: '全部', keywords: [] as string[] },
  { label: '控油清洁', keywords: ['控油', '清洁'] },
  { label: '保湿柔顺', keywords: ['保湿', '柔顺', '修护'] },
  { label: '温和洗护', keywords: ['温和'] },
  { label: '去屑洗护', keywords: ['去屑'] },
  { label: '蓬松丰盈', keywords: ['蓬松', '扁塌', '贴伏'] },
  { label: '烫染护理', keywords: ['烫染'] },
  { label: '无香偏好', keywords: ['无香', '香精'] },
  { label: '平价精选', keywords: ['平价', '预算'] }
]

const sorts: { key: SortKey; label: string }[] = [
  { key: 'match', label: '匹配度优先' },
  { key: 'price-asc', label: '价格从低到高' },
  { key: 'price-desc', label: '价格从高到低' }
]

const priceBands: { key: PriceBand; label: string; min: number; max: number }[] = [
  { key: 'all', label: '不限价格', min: 0, max: Infinity },
  { key: 'low', label: '¥80 以下', min: 0, max: 8000 },
  { key: 'mid', label: '¥80 – ¥120', min: 8000, max: 12000 },
  { key: 'high', label: '¥120 以上', min: 12000, max: Infinity }
]

/** 功效 / 需求关键词：只用来在演示商品的名称、理由与匹配依据里检索 */
const effectOptions = ['温和清洁', '控油', '发尾保湿', '蓬松', '烫染护理', '去屑', '无香']

onShow(() => {
  favorites.value = getStorage<string[]>(STORAGE_KEYS.demoFavorites, [])
  ensureSessionForMode()
})

function demoId(item: DemoRecommendation): string {
  return `demo-${item.rank}`
}

function textOf(item: DemoRecommendation): string {
  return [item.brand, item.name, item.reason, item.spec, ...item.match_basis].join(' ')
}

const brands = computed(() => {
  const list = demo.value?.recommendations || []
  return Array.from(new Set(list.map((item) => item.brand)))
})

const filtered = computed<DemoRecommendation[]>(() => {
  const list = demo.value?.recommendations || []
  const activeCategory = categories.find((item) => item.label === category.value)
  const band = priceBands.find((item) => item.key === priceBand.value) || priceBands[0]
  const rows = list.filter((item) => {
    const text = textOf(item)
    if (activeCategory && activeCategory.keywords.length) {
      const hit = activeCategory.keywords.some((word) => text.includes(word))
      if (!hit) return false
    }
    if (selectedBrands.value.length && !selectedBrands.value.includes(item.brand)) return false
    if (selectedEffects.value.length) {
      const hit = selectedEffects.value.some((word) => text.includes(word))
      if (!hit) return false
    }
    if (priceBand.value !== 'all' && (item.price_cents < band.min || item.price_cents >= band.max)) return false
    return true
  })

  const sorted = [...rows]
  if (sort.value === 'price-asc') sorted.sort((a, b) => a.price_cents - b.price_cents)
  else if (sort.value === 'price-desc') sorted.sort((a, b) => b.price_cents - a.price_cents)
  else sorted.sort((a, b) => b.match_score - a.match_score)
  return sorted
})

const activeFilterCount = computed(() => {
  let count = selectedBrands.value.length + selectedEffects.value.length
  if (priceBand.value !== 'all') count += 1
  if (category.value !== '全部') count += 1
  return count
})

const sortLabel = computed(() => sorts.find((item) => item.key === sort.value)?.label || '匹配度优先')

const emptyTitle = computed(() => {
  if (activeFilterCount.value) return '当前筛选下没有演示商品'
  return '演示数据暂未加载'
})

function toggleIn(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value]
}

function pickCategory(label: string) {
  category.value = category.value === label ? '全部' : label
}

function toggleBrand(brand: string) {
  selectedBrands.value = toggleIn(selectedBrands.value, brand)
}

function toggleEffect(effect: string) {
  selectedEffects.value = toggleIn(selectedEffects.value, effect)
}

function resetFilters() {
  category.value = '全部'
  selectedBrands.value = []
  selectedEffects.value = []
  priceBand.value = 'all'
  sort.value = 'match'
}

function openDetail(item: DemoRecommendation) {
  go(`${ROUTES.productDetail}?id=${demoId(item)}`)
}

function toggleFavorite(item: DemoRecommendation) {
  const id = demoId(item)
  if (favorites.value.includes(id)) {
    favorites.value = favorites.value.filter((row) => row !== id)
    uni.showToast({ title: '已取消演示收藏', icon: 'none' })
  } else {
    favorites.value = [...favorites.value, id]
    uni.showToast({ title: '已加入演示收藏（保存在本机）', icon: 'none' })
  }
  setStorage(STORAGE_KEYS.demoFavorites, favorites.value)
}

function addCompare(item: DemoRecommendation) {
  const id = demoId(item)
  const ids = getStorage<string[]>(STORAGE_KEYS.compareIds, [])
  if (ids.includes(id)) {
    go(ROUTES.compare)
    return
  }
  if (ids.length >= 3) {
    uni.showToast({ title: '最多同时对比 3 款商品', icon: 'none' })
    return
  }
  setStorage(STORAGE_KEYS.compareIds, [...ids, id])
  uni.showToast({ title: '已加入对比', icon: 'none' })
}

/**
 * 演示数据里只有需求匹配依据（match_basis），按语义拆成「适合发质 / 主要功效」两组展示。
 * 预算类是匹配条件而非功效，既不属于功效也不属于发质，这里直接跳过（价格已在卡片上体现）。
 */
const SUITABLE_WORDS = ['头皮', '发尾', '发根', '扁塌', '贴伏', '偏油', '偏干', '毛躁', '敏感']
const EFFECT_WORDS = ['清洁', '控油', '保湿', '修护', '柔顺', '去屑', '蓬松', '烫染', '温和', '无香']
const BUDGET_WORDS = ['预算', '价格', '元']

function splitBasis(item: DemoRecommendation): { effects: string[]; suitable: string[] } {
  const suitable: string[] = []
  const effects: string[] = []
  item.match_basis.forEach((basis) => {
    if (BUDGET_WORDS.some((word) => basis.includes(word)) && !/功效|清洁|保湿/.test(basis)) return
    if (SUITABLE_WORDS.some((word) => basis.includes(word))) suitable.push(basis)
    else if (EFFECT_WORDS.some((word) => basis.includes(word))) effects.push(basis)
  })
  return { effects, suitable }
}

function retry() {
  appStore.loadDemoOverview(true).catch(() => null)
}
</script>

<template>
  <HbPage title="推荐" tab="recommend" right-text="收藏" @nav-right="go(ROUTES.favorites)">
    <HbModeBanner />

    <!-- 搜索：readonly 跳转独立搜索页，不再内嵌粉色按钮 -->
    <view class="rec-search">
      <view class="rec-search__field">
        <HbSearchBar v-model="searchPlaceholder" readonly placeholder="搜索洗发水、成分或洗护需求" @click="go(ROUTES.search)" />
      </view>
      <view class="rec-search__filter" :class="{ 'rec-search__filter--on': activeFilterCount > 0 }" @click="sheetOpen = true">
        <uni-icons type="tune" size="17" :color="activeFilterCount > 0 ? '#C84262' : '#716963'" />
        <text class="rec-search__filter-text">筛选</text>
        <text v-if="activeFilterCount" class="rec-search__filter-num">{{ activeFilterCount }}</text>
      </view>
    </view>

    <!-- 发质档案摘要 -->
    <view class="hb-mt-4">
      <view class="rec-archive">
        <view class="rec-archive__head">
          <view class="hb-col">
            <text class="rec-archive__eyebrow">MY HAIR PROFILE</text>
            <text class="rec-archive__title">发质档案摘要</text>
          </view>
          <text class="rec-archive__link" @click="goTab('report')">我的报告 ›</text>
        </view>

        <view v-if="appStore.isDemoMode && demo" class="rec-archive__body">
          <view class="hb-row hb-gap-2 hb-wrap">
            <HbTag variant="gold">演示数据</HbTag>
            <text class="rec-archive__main">{{ demo.profile.scalp_tendency }} · {{ demo.profile.hair_feature }}</text>
          </view>
          <view class="rec-archive__needs">
            <text class="rec-archive__needs-label">主要需求</text>
            <HbTag v-for="need in demo.profile.main_needs" :key="need" variant="gray">{{ need }}</HbTag>
          </view>
        </view>
        <view v-else-if="appStore.isDemoMode" class="rec-archive__body">
          <text class="hb-body">{{ appStore.demoLoading ? '正在加载演示数据…' : appStore.demoError || '演示数据暂未加载' }}</text>
          <HbButton v-if="!appStore.demoLoading && appStore.demoError" variant="soft" size="md" class="hb-mt-3" @click="retry">重新加载</HbButton>
        </view>
        <view v-else-if="userStore.isLoggedIn" class="rec-archive__body">
          <HbEmpty compact title="还没有发质档案" desc="完成一次检测后，这里会显示你的头皮倾向与主要洗护需求。" action-text="立即检测" @action="goTab('detect')" />
        </view>
        <view v-else class="rec-archive__body">
          <HbEmpty compact title="登录后同步发质档案" desc="登录后可获得基于发质报告的个性化推荐。" action-text="去登录" @action="go(ROUTES.login)" />
        </view>
      </view>
    </view>

    <!-- 分类：横向滚动 chip，就地筛选 + 查看全部入口 -->
    <view class="hb-mt-5">
      <view class="hb-between rec-cat__head">
        <text class="rec-head__title">按洗护需求</text>
        <text class="rec-head__link" @click="go(`${ROUTES.category}?name=${encodeURIComponent(category === '全部' ? '全部商品' : category)}`)">
          查看分类页 ›
        </text>
      </view>
      <scroll-view class="rec-cat" scroll-x :show-scrollbar="false">
        <view class="rec-cat__inner">
          <HbChip
            v-for="item in categories"
            :key="item.label"
            :label="item.label"
            :active="category === item.label"
            @click="pickCategory(item.label)"
          />
        </view>
      </scroll-view>
    </view>

    <!-- 分段控件（transform 滑动指示条） -->
    <view class="hb-mt-5">
      <view class="rec-seg">
        <view class="rec-seg__indicator" :class="{ 'rec-seg__indicator--right': activeTab === 'all' }" />
        <view class="rec-seg__item" :class="{ 'rec-seg__item--on': activeTab === 'personal' }" @click="activeTab = 'personal'">
          个性化推荐
        </view>
        <view class="rec-seg__item" :class="{ 'rec-seg__item--on': activeTab === 'all' }" @click="activeTab = 'all'">全部商品</view>
      </view>

      <!-- 排序 -->
      <view class="rec-sort">
        <HbChip
          v-for="item in sorts"
          :key="item.key"
          :label="item.label"
          size="sm"
          :active="sort === item.key"
          @click="sort = item.key"
        />
      </view>

      <view class="rec-summary">
        <text class="rec-summary__text">
          {{ appStore.isDemoMode && demo ? `共 ${filtered.length} 款演示商品 · ${sortLabel}` : '演示数据暂未加载' }}
        </text>
        <text v-if="activeFilterCount" class="rec-summary__reset" @click="resetFilters">清除筛选</text>
      </view>

      <template v-if="appStore.isDemoMode && demo">
        <view class="rec-demo-note">
          <text class="rec-demo-note__text">
            以下为演示数据（{{ demo.recommendations.length }} 条）：品牌、价格与匹配分均为演示内容，不代表真实在售商品，也不含真实购买链接。
            {{ activeTab === 'personal' ? '个性化推荐按演示匹配分排序并展示匹配理由。' : '全部商品展示同一份演示数据的全部条目。' }}
          </text>
        </view>

        <view v-if="filtered.length" class="rec-list" :class="{ 'rec-list--grid': false }">
          <HbProductCard
            v-for="item in filtered"
            :key="item.rank"
            :product="{
              id: demoId(item),
              name: item.name,
              brand: item.brand,
              price: item.price_cents / 100,
              capacity: item.spec,
              descriptor: item.reason,
              palette: item.rank === 1 ? 'blush' : item.rank === 2 ? 'sage' : 'honey'
            }"
            :fit-score="activeTab === 'personal' ? item.match_score : 0"
            :fit-reason="item.reason"
            fit-caption="演示匹配分 · 规则推导"
            :price-note="`每 100ml ${formatPrice(item.price_per_100ml_cents)}`"
            :favorite="favorites.includes(demoId(item))"
            :effects="splitBasis(item).effects"
            :suitable="splitBasis(item).suitable"
            layout="list"
            @click="openDetail(item)"
            @toggle-favorite="toggleFavorite(item)"
            @compare="addCompare(item)"
          />
        </view>
        <HbCard v-else class="hb-mt-3">
          <HbEmpty
            compact
            :title="emptyTitle"
            desc="演示商品只有 3 条，先清除筛选或换一个需求分类看看。接入真实商品库后这里会按完整筛选条件返回结果。"
            action-text="清除筛选"
            @action="resetFilters"
          />
        </HbCard>
      </template>

      <HbCard v-else class="hb-mt-3">
        <HbEmpty
          :title="appStore.demoLoading ? '正在加载演示数据…' : emptyTitle"
          :desc="
            appStore.demoLoading
              ? '正在从后端读取演示快照。'
              : '正式环境的商品库尚未接入，当前不会用虚构商品冒充真实推荐。可先查看成分科普。'
          "
          :action-text="appStore.demoLoading ? '' : '先查洗护成分'"
          @action="go(ROUTES.ingredients)"
        />
      </HbCard>
    </view>

    <view class="rec-links">
      <HbButton variant="ghost" size="md" icon="tune" @click="go(ROUTES.compare)">商品对比</HbButton>
      <HbButton variant="ghost" size="md" icon="heart" @click="go(ROUTES.favorites)">我的收藏</HbButton>
    </view>

    <!-- 筛选弹层：品牌 / 功效 / 价格 -->
    <view v-if="sheetOpen" class="rec-mask" @click="sheetOpen = false">
      <view class="rec-sheet" @click.stop>
        <view class="rec-sheet__bar" />
        <view class="rec-sheet__head">
          <text class="rec-sheet__title">筛选条件</text>
          <view class="rec-sheet__close" @click="sheetOpen = false">
            <uni-icons type="closeempty" size="18" color="#716963" />
          </view>
        </view>

        <view class="rec-sheet__body">
          <view class="rec-sheet__group">
            <text class="rec-sheet__label">品牌</text>
            <view class="rec-sheet__chips">
              <HbChip
                v-for="brand in brands"
                :key="brand"
                :label="brand"
                size="sm"
                :active="selectedBrands.includes(brand)"
                @click="toggleBrand(brand)"
              />
              <text v-if="!brands.length" class="rec-sheet__hint">演示数据加载后才能筛选品牌</text>
            </view>
          </view>

          <view class="rec-sheet__group">
            <text class="rec-sheet__label">功效 / 需求</text>
            <view class="rec-sheet__chips">
              <HbChip
                v-for="effect in effectOptions"
                :key="effect"
                :label="effect"
                size="sm"
                :active="selectedEffects.includes(effect)"
                @click="toggleEffect(effect)"
              />
            </view>
            <text class="rec-sheet__hint">功效标签用于在演示商品文字中检索；选不到结果的组合会如实提示。</text>
          </view>

          <view class="rec-sheet__group">
            <text class="rec-sheet__label">价格区间（演示定价）</text>
            <view class="rec-sheet__chips">
              <HbChip
                v-for="band in priceBands"
                :key="band.key"
                :label="band.label"
                size="sm"
                :active="priceBand === band.key"
                @click="priceBand = band.key"
              />
            </view>
          </view>

          <view class="rec-sheet__group">
            <text class="rec-sheet__label">排序</text>
            <view class="rec-sheet__chips">
              <HbChip v-for="item in sorts" :key="item.key" :label="item.label" size="sm" :active="sort === item.key" @click="sort = item.key" />
            </view>
            <text class="rec-sheet__hint">演示数据没有销量字段，因此不提供销量排序。</text>
          </view>
        </view>

        <view class="rec-sheet__foot">
          <view class="rec-sheet__reset" @click="resetFilters">重置</view>
          <view class="rec-sheet__apply" @click="sheetOpen = false">查看 {{ filtered.length }} 款演示商品</view>
        </view>
      </view>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
/* ---------- 搜索 + 筛选 ---------- */
.rec-search {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
}

.rec-search__field {
  flex: 1;
  min-width: 0;
}

.rec-search__filter {
  position: relative;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 4px;
  height: 46px;
  padding: 0 14px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
  flex-shrink: 0;
}

.rec-search__filter--on {
  border-color: var(--hb-primary);
  background: var(--hb-primary-soft);
}

.rec-search__filter-text {
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
}

.rec-search__filter--on .rec-search__filter-text {
  color: var(--hb-primary-dark);
  font-weight: 600;
}

.rec-search__filter-num {
  min-width: 16px;
  height: 16px;
  padding: 0 3px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
  color: var(--hb-surface);
  font-size: var(--hb-font-xs);
  line-height: 16px;
  text-align: center;
}

/* ---------- 档案摘要 ---------- */
.rec-archive {
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 14px 16px;
}

.rec-archive__head {
  display: flex;
  flex-direction: row;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px;
}

.rec-archive__eyebrow {
  font-size: 9px;
  letter-spacing: 0.18em;
  color: var(--hb-text-3);
  text-transform: uppercase;
}

.rec-archive__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.3;
}

.rec-archive__link {
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
  font-weight: 500;
  flex-shrink: 0;
}

.rec-archive__body {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--hb-line);
}

.rec-archive__main {
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
}

.rec-archive__needs {
  margin-top: 8px;
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.rec-archive__needs-label {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  margin-right: 2px;
}

/* ---------- 分类 ---------- */
.rec-cat__head {
  margin-bottom: 8px;
}

.rec-head__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.rec-head__link {
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
  font-weight: 500;
}

.rec-cat {
  width: 100%;
  white-space: nowrap;
}

.rec-cat__inner {
  display: inline-flex;
  flex-direction: row;
  gap: 8px;
  padding: 2px 0 4px;
}

/* ---------- 分段控件 ---------- */
.rec-seg {
  position: relative;
  display: flex;
  flex-direction: row;
  height: 40px;
  padding: 4px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
}

.rec-seg__indicator {
  position: absolute;
  top: 4px;
  left: 4px;
  width: calc(50% - 4px);
  height: 32px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-surface);
  box-shadow: 0 2px 8px rgba(41, 36, 33, 0.06);
  transform: translateX(0);
  transition: transform var(--hb-motion-base) var(--hb-motion-ease);
}

.rec-seg__indicator--right {
  transform: translateX(100%);
}

.rec-seg__item {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--hb-font-sm);
  color: var(--hb-text-2);
  transition: color var(--hb-motion-fast) var(--hb-motion-ease);
}

.rec-seg__item--on {
  color: var(--hb-primary-dark);
  font-weight: 600;
}

/* ---------- 排序 ---------- */
.rec-sort {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 12px;
  overflow-x: auto;
}

.rec-summary {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 12px;
}

.rec-summary__text {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.rec-summary__reset {
  font-size: var(--hb-font-xs);
  color: var(--hb-primary-dark);
  font-weight: 500;
  flex-shrink: 0;
}

.rec-demo-note {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-warning-soft);
}

.rec-demo-note__text {
  font-size: var(--hb-font-xs);
  line-height: 1.6;
  color: var(--hb-warning-ink);
}

.rec-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* ---------- 底部链接 ---------- */
.rec-links {
  margin-top: 20px;
  display: flex;
  flex-direction: row;
  gap: 10px;
}

/* ---------- 筛选弹层 ---------- */
.rec-mask {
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

.rec-sheet {
  width: 100%;
  max-width: var(--hb-max-width);
  margin: 0 auto;
  max-height: 82vh;
  border-radius: var(--hb-radius-lg) var(--hb-radius-lg) 0 0;
  background: var(--hb-surface);
  box-shadow: var(--hb-shadow-sheet);
  display: flex;
  flex-direction: column;
  padding-bottom: env(safe-area-inset-bottom);
}

.rec-sheet__bar {
  width: 36px;
  height: 4px;
  border-radius: 2px;
  background: var(--hb-line);
  margin: 8px auto 0;
}

.rec-sheet__head {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px 6px;
}

.rec-sheet__title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.rec-sheet__close {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: var(--hb-neutral-soft);
}

.rec-sheet__body {
  flex: 1;
  overflow-y: auto;
  padding: 4px 16px 12px;
}

.rec-sheet__group {
  margin-top: 14px;
}

.rec-sheet__label {
  display: block;
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-text-2);
  letter-spacing: 0.04em;
  margin-bottom: 8px;
}

.rec-sheet__chips {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
}

.rec-sheet__hint {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-3);
}

.rec-sheet__foot {
  display: flex;
  flex-direction: row;
  gap: 10px;
  padding: 10px 16px 16px;
  border-top: 1px solid var(--hb-line);
}

.rec-sheet__reset {
  width: 96px;
  height: 44px;
  border-radius: var(--hb-radius-pill);
  border: 1px solid var(--hb-line);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--hb-font-base);
  color: var(--hb-text-2);
}

.rec-sheet__apply {
  flex: 1;
  height: 44px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-surface);
}

@media (prefers-reduced-motion: reduce) {
  .rec-seg__indicator,
  .rec-seg__item {
    transition: none;
  }
}
</style>
