<script setup lang="ts">
import { computed, ref, watch, onMounted, onBeforeUnmount } from "vue";
import { SlidersHorizontal, Search } from "lucide-vue-next";
import BeeMark from "@/components/atelier/BeeMark.vue";
import ShelfPhoto from "@/components/product/ShelfPhoto.vue";
import ShelfActions from "@/components/product/ShelfActions.vue";
import ShelfCompare from "@/components/product/ShelfCompare.vue";
import {
  source,
  f,
  defaults,
  budgets,
  range,
  passes,
  needs,
  names,
  cost,
  score,
  money,
  lite,
  scent,
} from "@/components/product/shelf";
import { api } from "@/services";
import type { ProductWithFit } from "@/types";
const items = ref<ProductWithFit[]>([]),
  loading = ref(true),
  error = ref(false),
  expanded = ref(false);
const report = ref("");
const brands = computed(() => [
  ...new Set(items.value.map((i) => i.product.brand)),
]);
const sizes = computed(() => [
  ...new Set(items.value.map((i) => i.product.capacity)),
]);
const scents = computed(() => [
  ...new Set([
    "无香",
    "淡香",
    "花香",
    "木质香",
    ...items.value.map((i) => scent(i.product)),
  ]),
]);
const invalid = computed(() => range()[0] < 0 || range()[0] > range()[1]);
const results = computed(() => items.value.filter((i) => passes(i.product)));
let token = 0,
  timer = 0;
async function load() {
  const n = ++token;
  loading.value = true;
  error.value = false;
  try {
    const result = await api.listProducts({
      q: f.q,
      category: "all",
      sort: f.sort,
    });
    if (n === token) items.value = result.items;
  } catch {
    if (n === token) error.value = true;
  } finally {
    if (n === token) loading.value = false;
  }
}
watch(
  () => [f.q, f.sort],
  () => {
    token++;
    loading.value = true;
    clearTimeout(timer);
    timer = window.setTimeout(load, 160);
  },
);
onMounted(() => {
  load();
  api
    .getReport()
    .then((r) => (report.value = (r.isDemo ? "示例问卷 · " : "") + r.report.title))
    .catch(() => {});
});
onBeforeUnmount(() => {
  token++;
  clearTimeout(timer);
});
function reset() {
  Object.assign(f, defaults());
}
</script>
<template>
  <main class="shelf" :class="{ lite }">
    <nav>
      <RouterLink to="/home" class="mark"><BeeMark /> HairBee</RouterLink
      ><ShelfCompare />
    </nav>
    <header>
      <small>THE HAIRCARE EDIT</small>
      <h1>洗护精选</h1>
      <p>{{ source }}</p>
      <RouterLink v-if="report" to="/report"
        >查看匹配依据 · {{ report }} →</RouterLink
      >
    </header>
    <section class="controls" aria-label="商品筛选">
      <div class="bar">
        <label class="search"
          ><Search :size="17" /><input
            v-model.trim="f.q"
            type="search"
            aria-label="搜索商品"
            placeholder="搜索品牌、成分或功效"
        /></label>
        <button :aria-expanded="expanded" @click="expanded = !expanded">
          <SlidersHorizontal :size="16" />
          {{ expanded ? "收起筛选" : "智能筛选" }}
        </button>
        <select v-model="f.sort" aria-label="排序">
          <option value="match">匹配度优先</option>
          <option value="price-asc">价格从低到高</option>
          <option value="price-desc">价格从高到低</option>
        </select>
      </div>
      <div class="budgets">
        <b>预算</b
        ><button
          v-for="(b, i) in budgets"
          :key="i"
          :aria-pressed="i === f.budget"
          @click="f.budget = i"
        >
          {{ b }}
        </button>
      </div>
      <div v-if="f.budget === 6" class="custom">
        <input
          type="number"
          min="0"
          v-model="f.min"
          aria-label="最低价"
          placeholder="最低价"
        />
        至
        <input
          type="number"
          min="0"
          v-model="f.max"
          aria-label="最高价"
          placeholder="最高价"
        />
        元
      </div>
      <Transition name="reveal"
        ><div class="filters" v-if="expanded">
          <div class="checks">
            <b>发质需求</b
            ><label v-for="(v, k) in needs" :key="k"
              ><input type="checkbox" :value="k" v-model="f.needs" />
              {{ v }}</label
            >
          </div>
          <label
            >品牌<select v-model="f.brand">
              <option value="">全部品牌</option>
              <option v-for="v in brands" :key="v">{{ v }}</option>
            </select></label
          >
          <label
            >容量<select v-model="f.size">
              <option value="">全部容量</option>
              <option v-for="v in sizes" :key="v">{{ v }}</option>
            </select></label
          >
          <label
            >香味偏好<select v-model="f.scent">
              <option value="">不限香味</option>
              <option v-for="v in scents" :key="v">{{ v }}</option>
            </select></label
          >
          <label
            >成分偏好<input v-model="f.prefer" placeholder="如 泛醇"
          /></label>
          <label
            >避用成分<input v-model="f.avoid" placeholder="如 水杨酸"
          /></label>
          <p>
            多选需求须同时符合。柔顺、染烫与香味按商品文字筛选，不从评论推断。成分用逗号分隔，避用词也检查注意事项。资料不全，请以包装为准。
          </p>
        </div></Transition
      >
    </section>
    <div class="meta">
      <span role="status"
        >{{
          loading
            ? "正在挑选…"
            : error
              ? "加载中断"
              : "共 " + results.length + " 款"
        }}
        {{
          expanded
            ? ""
            : " · " +
              [
                ...f.needs.map((k) => needs[k]),
                f.brand,
                f.size,
                f.scent,
                f.prefer,
                f.avoid ? "避开 " + f.avoid : "",
              ]
                .filter(Boolean)
                .join(" / ")
        }}</span
      ><button @click="reset">重置筛选</button>
    </div>
    <div v-if="error" class="state">
      商品暂时无法加载 <button @click="load">重试</button>
    </div>
    <div v-else-if="!loading && !results.length" class="state">
      {{
        invalid
          ? "请输入非负且由低到高的预算"
          : "没有符合条件的商品，试试放宽预算或减少条件。"
      }}
      <button @click="reset">查看全部</button>
    </div>
    <TransitionGroup
      v-else
      class="catalog"
      tag="section"
      name="reveal"
      :aria-busy="loading"
    >
      <article v-for="item in loading ? [] : results" :key="item.product.id">
        <RouterLink :to="'/product/' + item.product.id">
          <ShelfPhoto :p="item.product" />
          <div class="line">
            <small>{{ item.product.brand }}</small
            ><strong>匹配 {{ score(item) }}</strong>
          </div>
          <h2>{{ item.product.name }}</h2>
          <div class="line">
            <em>{{ money(item.product) }}</em
            >{{ item.product.capacity }} · {{ cost(item.product) }} / 100 ml
          </div>
        </RouterLink>
        <p>{{ item.reasons[0] || "暂未提供匹配理由" }}</p>
        <p>核心成分　{{ names(item.product) }}</p>
        <p class="note">留意　{{ item.product.caution || "待确认" }}</p>
        <ShelfActions :item="item" />
      </article>
    </TransitionGroup>
  </main>
</template>
<style scoped src="../components/product/shelf.css"></style>
<style scoped>
header {
  padding: 34px 0 26px;
}
header a {
  display: inline-block;
  margin-top: 9px;
  color: var(--bee-bronze);
}
.controls {
  border-block: 1px solid var(--bee-rule);
  padding: 12px 0;
}
.bar,
.budgets,
.checks,
.bar button,
.search,
.custom {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 18px;
}
.bar button,
.search {
  gap: 8px;
  flex-wrap: nowrap;
}
.search {
  flex: 1;
  min-width: 190px;
}
.search input {
  width: 100%;
  min-width: 0;
}
input,
select {
  background: none;
  border: 0;
  min-height: 40px;
  accent-color: var(--bee-bronze);
}
button,
select,
.checks label {
  cursor: pointer;
}
.budgets {
  margin-top: 8px;
  gap: 0 17px;
}
.budgets button {
  color: var(--bee-muted);
  border-bottom: 2px solid transparent;
}
.budgets [aria-pressed="true"] {
  color: var(--bee-bronze);
  border-color: var(--bee-gold);
  font-weight: 600;
}
.filters {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  margin-top: 12px;
  background: var(--bee-sand);
  padding: 16px;
}
.filters > label input,
.filters select,
.custom input {
  display: block;
  width: 100%;
  border-bottom: 1px solid var(--bee-rule);
}
.custom input {
  width: 30%;
}
.checks,
.filters p {
  grid-column: 1/-1;
}
.checks label {
  display: flex;
  align-items: center;
  gap: 6px;
}
.meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 0 16px;
}
.meta button {
  flex-shrink: 0;
  color: var(--bee-bronze);
}
.catalog {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 52px 4%;
}
article {
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.line {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 14px;
  color: var(--bee-muted);
  font-size: 13px;
}
strong {
  color: #476450;
  font-weight: 500;
}
.note {
  font-size: 13px;
  padding-bottom: 10px;
}
.reveal-enter-active,
.reveal-leave-active,
.reveal-move {
  transition:
    opacity 0.24s,
    transform 0.32s var(--bee-ease);
}
.reveal-enter-from,
.reveal-leave-to {
  opacity: 0;
  transform: translateY(8px);
}
.reveal-leave-active {
  display: none;
}
@media (min-width: 560px) and (max-width: 1023px) {
  :global(.app-frame:has(> .shelf)) {
    max-width: 960px;
  }
}
@media (max-width: 650px) {
  .catalog {
    grid-template-columns: 1fr;
  }
  .filters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .search {
    flex-basis: 100%;
    border-bottom: 1px solid var(--bee-rule);
  }
  .bar {
    justify-content: space-between;
  }
  .budgets {
    gap: 0 14px;
    font-size: 13px;
  }
  header {
    padding: 22px 0;
  }
}
</style>
