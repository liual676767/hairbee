<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { ArrowDownWideNarrow, Check, ChevronRight, Info, Search, X } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import DemoBanner from "@/components/DemoBanner.vue";
import ProductCard from "@/components/ProductCard.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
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

const sortOptions: Array<{ id: "match" | "price-asc" | "price-desc"; label: string; hint: string }> = [
  { id: "match", label: "匹配度优先", hint: "按你的发质报告与商品质量分排序" },
  { id: "price-asc", label: "价格从低到高", hint: "同价位内仍按匹配度排列" },
  { id: "price-desc", label: "价格从高到低", hint: "想看高单价产品时使用" },
];
const sortSheetOpen = ref(false);
const sortLabel = computed(() => sortOptions.find((item) => item.id === sort.value)?.label ?? "匹配度优先");

const categoryLabel = computed(() => categories.find((item) => item.id === category.value)?.label ?? "全部");

let timer = 0;
const load = async () => {
  loading.value = true;
  try {
    const result = await api.listProducts({ q: query.value, category: category.value, sort: sort.value });
    items.value = result.items;
  } catch (err) {
    // remote 模式下商品接口需要登录态；失败时保留空列表并提示，不用假数据填充
    if (api.mode === "remote") toast(err instanceof Error ? err.message : "商品加载失败", "warn");
  } finally {
    loading.value = false;
  }
};

watch(query, () => {
  window.clearTimeout(timer);
  timer = window.setTimeout(load, 160);
});
watch([category, sort], load);

onMounted(async () => {
  // 报告只用于「按你的发质排序」的说明文案；没有报告（或未登录）时不影响商品列表
  const [reportRes] = await Promise.all([
    api.getReport().catch(() => ({ report: null })),
    load(),
  ]);
  report.value = reportRes.report;
});

const pickSort = (id: "match" | "price-asc" | "price-desc") => {
  sort.value = id;
  sortSheetOpen.value = false;
};

const openProduct = (id: string) => router.push(`/product/${id}`);
const toggleFavorite = async (id: string) => {
  const result = await api.toggleFavorite(id);
  store.favorites = result.favorites;
  items.value = items.value.map((item) =>
    item.product.id === id ? { ...item, favorite: result.favorite } : item,
  );
  toast(result.favorite ? "已收藏，可在个人中心查看" : "已取消收藏", "success");
};
const clearFilters = () => {
  query.value = "";
  category.value = "all";
  sort.value = "match";
};
</script>

<template>
  <div class="page page--tab products">
    <div class="page-pad products-demo-banner">
      <DemoBanner />
    </div>
    <header class="products-head page-pad">
      <div class="products-head__row">
        <div class="products-head__title">
          <span class="eyebrow">Curated Shelf · 小蜜精选</span>
          <h1 class="display">只留适合你的。</h1>
        </div>
        <BeeAvatar :size="50" ring />
      </div>
      <p class="products-head__sub">
        按你的发质报告排序，而不是按广告出价。每一款都写清楚匹配理由与使用提醒，不合适就不推。
      </p>
      <p class="products-demo">
        <Info :size="13" :stroke-width="2.1" />
        演示数据集：品牌、价格与功效均为虚构，无购买链接
      </p>

      <label class="field products-search">
        <Search :size="17" :stroke-width="1.9" class="products-search__icon" />
        <input v-model="query" type="search" placeholder="搜索成分、功效或品牌，如「泛醇」" aria-label="搜索商品" />
        <button v-if="query" type="button" class="products-search__clear" aria-label="清空搜索" @click.prevent="query = ''">
          <X :size="14" :stroke-width="2.2" />
        </button>
      </label>
    </header>

    <div class="products-cats scroll-x">
      <button
        v-for="item in categories"
        :key="item.id"
        type="button"
        class="chip"
        :class="{ 'is-active': category === item.id }"
        @click="category = item.id"
      >
        {{ item.label }}
      </button>
    </div>

    <div class="products-meta page-pad">
      <button v-if="report" type="button" class="products-basis" @click="router.push('/report')">
        <BeeAvatar :size="22" />
        <span>依据报告：{{ report.title }}</span>
        <ChevronRight :size="13" :stroke-width="2" />
      </button>
      <span v-else class="products-basis">按商品库质量分展示</span>
      <button type="button" class="products-sort" :class="{ 'is-alt': sort !== 'match' }" @click="sortSheetOpen = true">
        <ArrowDownWideNarrow :size="14" :stroke-width="2" />
        {{ sortLabel }}
      </button>
    </div>

    <section class="products-list page-pad" aria-live="polite">
      <div class="products-count">
        <span>共 <b class="num">{{ items.length }}</b> 款</span>
        <span class="products-count__sort">{{ sortLabel }}</span>
        <span v-if="query" class="products-count__q">「{{ query }}」</span>
      </div>

      <TransitionGroup name="list" tag="div" class="products-rows">
        <ProductCard
          v-for="(item, index) in items"
          :key="item.product.id"
          :item="item"
          :rank="sort === 'match' ? index + 1 : null"
          @open="openProduct"
          @toggle-favorite="toggleFavorite"
        />
      </TransitionGroup>

      <div v-if="!loading && items.length === 0" class="empty">
        <BeeAvatar :size="72" ring />
        <h3 class="display">这一格暂时空着</h3>
        <p>没有找到同时满足「{{ categoryLabel }}」与「{{ query || "当前关键词" }}」的产品。换个说法，或者看看全部精选。</p>
        <button type="button" class="btn btn--primary btn--sm" @click="clearFilters">清空筛选</button>
      </div>

      <div class="products-note">
        <p>推荐按「发质匹配度」排序，匹配分只由你的发质报告决定。演示数据集没有购买链接，点击卡片可查看完整说明。</p>
      </div>
    </section>

    <!-- 排序弹层：可直接选择，不再单按钮循环 -->
    <SheetModal v-model="sortSheetOpen" title="排序方式" sub="排序只影响展示顺序，不改变匹配分本身">
      <div class="sortlist">
        <button
          v-for="option in sortOptions"
          :key="option.id"
          type="button"
          class="sortlist__row"
          :class="{ 'is-active': sort === option.id }"
          @click="pickSort(option.id)"
        >
          <span class="sortlist__main">
            <b>{{ option.label }}</b>
            <em>{{ option.hint }}</em>
          </span>
          <Check v-if="sort === option.id" :size="17" :stroke-width="2.6" />
        </button>
      </div>
      <p class="sortlist__note">演示数据集没有销量字段，因此不提供「按销量排序」。</p>
    </SheetModal>
  </div>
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
  font-size: clamp(28px, 7.8vw, 33px);
  line-height: 1.24;
  white-space: nowrap;
}

.products-head__sub {
  margin-top: 10px;
  max-width: 312px;
  font-size: 12.3px;
  line-height: 1.72;
  color: var(--ink-3);
  text-wrap: pretty;
}

.products-demo {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 10px;
  padding: 5px 10px;
  border-radius: 999px;
  background: var(--honey-soft);
  border: 1px solid rgba(197, 140, 48, 0.18);
  color: var(--honey-deep);
  font-size: 10.5px;
  font-weight: 500;
  line-height: 1.4;
}

.products-demo svg {
  flex-shrink: 0;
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

.products-count__sort {
  color: var(--ink-3);
}

.sortlist {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sortlist__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 13px 14px;
  border-radius: 16px;
  border: 1px solid var(--line);
  background: var(--surface);
  text-align: left;
  color: var(--ink);
}

.sortlist__row.is-active {
  border-color: var(--rose);
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.sortlist__main {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.sortlist__main b {
  font-size: 13px;
  font-weight: 600;
}

.sortlist__main em {
  font-size: 11px;
  font-style: normal;
  color: var(--muted);
}

.sortlist__row.is-active .sortlist__main em {
  color: var(--rose-deep);
  opacity: 0.8;
}

.sortlist__note {
  margin-top: 12px;
  font-size: 11px;
  line-height: 1.65;
  color: var(--muted);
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
