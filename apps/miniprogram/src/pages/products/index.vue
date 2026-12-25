<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import PageGate from "@/components/PageGate.vue";
import ProductCard from "@/components/ProductCard.vue";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import { useRemoteAuthWatch } from "@/composables/useRemoteAuthWatch";
import type { AnalysisReport, ProductWithFit } from "@/types";

const router = useRouter();
const query = ref("");
const category = ref("all");
const sort = ref<"match" | "price-asc" | "price-desc">("match");
const loading = ref(true);
const items = ref<ProductWithFit[]>([]);
const report = ref<AnalysisReport | null>(null);

const categories = [
  { id: "all", label: "全部" },
  { id: "oil_control", label: "控油净澈" },
  { id: "sensitive_care", label: "舒缓敏感" },
  { id: "anti_dandruff", label: "净屑调理" },
  { id: "repair_damaged", label: "修护强韧" },
  { id: "volume_balance", label: "蓬松轻盈" },
];

const sortOrder: Array<"match" | "price-asc" | "price-desc"> = ["match", "price-asc", "price-desc"];
const sortLabel = computed(() => {
  if (sort.value === "price-asc") return "价格从低到高";
  if (sort.value === "price-desc") return "价格从高到低";
  return "匹配度优先";
});

const categoryLabel = computed(() => categories.find((item) => item.id === category.value)?.label ?? "全部");

const loadError = ref("");

let timer = 0;
const load = async () => {
  loading.value = true;
  loadError.value = "";
  try {
    const result = await api.listProducts({ q: query.value, category: category.value, sort: sort.value });
    items.value = result.items;
  } catch (err) {
    items.value = [];
    loadError.value = err instanceof Error ? err.message : "商品加载失败";
  } finally {
    loading.value = false;
  }
};

watch(query, () => {
  clearTimeout(timer);
  timer = setTimeout(load, 160);
});
watch([category, sort], load);

onMounted(async () => {
  try {
    const reportRes = await api.getReport();
    report.value = reportRes.report;
  } catch {
    // 远端未登录 / 尚未生成报告：不显示示例报告，改按商品库质量分展示
    report.value = null;
  }
  await load();
});
useRemoteAuthWatch(load);

const cycleSort = () => {
  const index = sortOrder.indexOf(sort.value);
  sort.value = sortOrder[(index + 1) % sortOrder.length];
};

const openProduct = (id: string) => router.push(`/product/${id}`);
const toggleFavorite = async (id: string) => {
  try {
    const result = await api.toggleFavorite(id);
    store.favorites = result.favorites;
    items.value = items.value.map((item) =>
      item.product.id === id ? { ...item, favorite: result.favorite } : item,
    );
    toast(result.favorite ? "已收藏，可在个人中心查看" : "已取消收藏", "success");
  } catch (err) {
    toast(err instanceof Error ? err.message : "收藏失败，请稍后再试", "warn");
  }
};
const clearFilters = () => {
  query.value = "";
  category.value = "all";
  sort.value = "match";
};
</script>

<template>
  <view class="page page--tab products">
    <view class="products-head page-pad">
      <view class="products-head__row">
        <view class="products-head__title">
          <text class="eyebrow">Curated Shelf · 小蜜精选</text>
          <view class="display">只留适合你的。</view>
        </view>
        <BeeAvatar :size="50" ring />
      </view>
      <view class="products-head__sub">
        按你的发质报告排序，而不是按广告出价。每一款都写清楚匹配理由与使用提醒，不合适就不推。
      </view>

      <text class="field products-search">
        <HbIcon name="search" :size="17"  class="products-search__icon"  />
        <input v-model="query" type="search" placeholder="搜索成分、功效或品牌，如「泛醇」" />
        <view v-if="query" class="products-search__clear" @tap.prevent="query = ''">
          <HbIcon name="x" :size="14"   />
        </view>
      </text>
    </view>

    <view class="products-cats scroll-x">
      <view
        v-for="item in categories"
        :key="item.id"
        class="chip"
        :class="{ 'is-active': category === item.id }"
        @tap="category = item.id"
      >
        {{ item.label }}
      </view>
    </view>

    <view class="products-meta page-pad">
      <view v-if="report" class="products-basis" @tap="router.push('/report')">
        <BeeAvatar :size="22" />
        <text>依据报告：{{ report.title }}</text>
        <HbIcon name="chevron-right" :size="13"   />
      </view>
      <text v-else class="products-basis">按商品库质量分展示</text>
      <view class="products-sort" :class="{ 'is-alt': sort !== 'match' }" @tap="cycleSort">
        <HbIcon name="arrow-down-wide-narrow" :size="14"   />
        {{ sortLabel }}
      </view>
    </view>

    <view v-if="loadError" class="gate-slot">
      <PageGate tone="error" title="货架暂时打不开" :text="loadError" action-text="重新加载" @action="load" />
    </view>

    <view class="products-list page-pad">
      <view class="products-count">
        <text>共 <text class="num">{{ items.length }}</text> 款</text>
        <text></text>
        <text>{{ categoryLabel }}</text>
        <text v-if="query" class="products-count__q">「{{ query }}」</text>
      </view>

      
        <ProductCard
          v-for="(item, index) in items"
          :key="item.product.id"
          :item="item"
          :rank="sort === 'match' ? index + 1 : null"
          @open="openProduct"
          @toggle-favorite="toggleFavorite"
        />
      

      <view v-if="!loading && !loadError && items.length === 0" class="empty">
        <BeeAvatar :size="72" ring />
        <view class="display">这一格暂时空着</view>
        <view>没有找到同时满足「{{ categoryLabel }}」与「{{ query || "当前关键词" }}」的产品。换个说法，或者看看全部精选。</view>
        <view class="btn btn--primary btn--sm" @tap="clearFilters">清空筛选</view>
      </view>

      <view class="products-note">
        <view>推荐按「发质匹配度」排序。标有“含合作推广”的商品不影响匹配分计算，购买前请以官方页面信息为准。</view>
      </view>
    </view>
  </view>
</template>

<style scoped>
.products {
  padding-bottom: calc(var(--tabbar-space) + 8px);
}

.products-head {
  padding-top: calc(env(safe-area-inset-top, 0px) + 22px);
}

.products-head__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.products-head__title {
  min-width: 0;
}

.products-head__title h1 {
  margin-top: 9px;
  font-size: 30px;
  line-height: 1.24;
  white-space: nowrap;
}

.products-head__sub {
  margin-top: 10px;
  max-width: 312px;
  font-size: 12.3px;
  line-height: 1.72;
  color: var(--ink-3);

}

.products-search {
  margin-top: 16px;
  height: 48px;
  border-radius: 16px;
  background: rgba(255, 253, 249, 0.92);
}

.products-search__icon {
  color: var(--muted);
  flex-shrink: 0;
}

.products-search input {
  appearance: none;
  -webkit-appearance: none;
  font-size: 13px;
}

.products-search input::-webkit-search-cancel-button {
  display: none;
}

.products-search__clear {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--surface-3);
  color: var(--ink-3);
  flex-shrink: 0;
}

.products-cats {
  margin-top: 14px;
  padding: 2px 18px 4px;
}

.products-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 12px;
}

.products-basis {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  max-width: 66%;
  font-size: 10.8px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.products-basis span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.products-sort {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  padding: 7px 11px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface);
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-3);
  white-space: nowrap;
}

.products-sort.is-alt {
  color: var(--rose-deep);
  border-color: rgba(223, 91, 108, 0.28);
  background: var(--rose-tint);
}

.products-list {
  margin-top: 14px;
}

.products-count {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 10px;
  font-size: 11px;
  color: var(--muted);
  letter-spacing: 0.02em;
}

.products-count b {
  color: var(--ink);
  font-weight: 700;
  font-size: 12.5px;
}

.products-count i {
  width: 2px;
  height: 2px;
  border-radius: 50%;
  background: var(--faint);
}

.products-count__q {
  color: var(--ink-3);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.products-rows {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.list-enter-active,
.list-leave-active {
  transition: opacity 0.25s ease, transform 0.28s var(--ease);
}

.list-enter-from,
.list-leave-to {
  opacity: 0;
  transform: translateY(10px);
}

.list-leave-active {
  position: absolute;
  width: 100%;
}

.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 40px 24px 34px;
  background: var(--surface);
  border: 1px dashed var(--line-strong);
  border-radius: 26px;
}

.empty h3 {
  margin-top: 14px;
  font-size: 20px;
}

.empty p {
  margin: 8px 0 16px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--muted);
  max-width: 260px;
}

.products-note {
  margin-top: 22px;
  padding: 12px 14px;
  border-radius: 16px;
  background: rgba(247, 238, 227, 0.66);
}

.products-note p {
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--muted);
}
</style>

