<script setup lang="ts">
import { computed, ref } from "vue";
import { api } from "@/services";
import type { ProductWithFit, Product } from "@/types";
import ShelfPhoto from "./ShelfPhoto.vue";
import {
  f,
  selected,
  toggle,
  unit,
  cost,
  score,
  names,
  scent,
  hits,
  inBudget,
  priced,
  labels,
  source,
  demo,
  money,
  needs,
  matches,
} from "./shelf";
const modal = ref<HTMLDialogElement>(),
  rows = ref<ProductWithFit[]>([]),
  loading = ref(false),
  error = ref(false);
let token = 0;
async function open() {
  modal.value?.showModal();
  const n = ++token;
  error.value = false;
  loading.value = true;
  try {
    const results = await Promise.all(
      selected.value.map((id) => api.getProduct(id)),
    );
    if (n === token) rows.value = results;
  } catch {
    if (n === token) error.value = true;
  } finally {
    if (n === token) loading.value = false;
  }
}
function remove(id: string) {
  toggle(id);
  rows.value = rows.value.filter((r) => r.product.id !== id);
  if (selected.value.length < 2) modal.value?.close();
}
function avoid(p: Product) {
  return f.avoid.trim()
    ? hits(p, f.avoid, true).join("、") || "已列资料未命中"
    : "未设置";
}
const metrics: [string, (i: ProductWithFit) => string][] = [
  ["品牌", (i) => i.product.brand],
  ["售价", (i) => money(i.product)],
  ["容量", (i) => i.product.capacity],
  ["每 100 ml", (i) => cost(i.product)],
  [demo ? "问卷匹配" : "匿名推荐分", score],
  ["主要成分", (i) => names(i.product)],
  ["洗护需求", (i) => labels(i.product)],
  ["香味", (i) => scent(i.product)],
  ["避用命中", (i) => avoid(i.product)],
  ["注意事项", (i) => i.product.caution || "待确认"],
  ["数据来源", () => source],
];
const safe = computed(() =>
  rows.value.filter((i) => !hits(i.product, f.avoid, true).length),
);
function best(items: ProductWithFit[], value: (i: ProductWithFit) => number) {
  const low = Math.min(...items.map(value));
  return (
    items
      .filter((i) => value(i) === low)
      .map((i) => i.product.shortName)
      .join("、") || "无可判断项"
  );
}
const suggestions = computed(() => {
  const items = safe.value;
  const fit = items.filter(
    (i) => i.fitScore > 0 && f.needs.every((k) => matches(i.product, k)),
  );
  return [
    [
      f.budget ? "预算内最低价" : "最低售价",
      best(
        items.filter((i) => priced(i.product) && inBudget(i.product)),
        (i) => i.product.price,
      ),
    ],
    [
      "单位成本最低",
      best(
        items.filter((i) => unit(i.product) != null),
        (i) => unit(i.product)!,
      ),
    ],
    [
      (f.needs.map((k) => needs[k]).join("、") || (demo ? "问卷" : "匿名")) + "匹配最高",
      best(fit, (i) => -i.fitScore),
    ],
    [
      "需再确认",
      rows.value
        .map(
          ({ product: p }) =>
            p.shortName +
            "（" +
            [
              hits(p, f.avoid, true).join("、"),
              scent(p) === "未标注" ? "香味" : "",
              unit(p) == null ? "价格或容量" : "",
              "完整配方",
            ]
              .filter(Boolean)
              .join("、") +
            "）",
        )
        .join("、"),
    ],
  ];
});
</script>
<template>
  <button class="compare" @click="open">
    商品对比 · {{ selected.length }}/3
  </button>
  <dialog ref="modal" aria-label="商品对比">
    <header>
      <h2>商品对比</h2>
      <button @click="modal?.close()">关闭 ×</button>
    </header>
    <p>{{ source }}。选择 2 至 3 款，窄屏可左右滑动。</p>
    <p v-if="!selected.length">请在商品下方点击「加入对比」。</p>
    <p v-else-if="loading">正在核对商品资料…</p>
    <div v-else-if="error">
      读取失败。<button @click="open">重试</button> ·
      <button
        @click="
          selected = [];
          modal?.close();
        "
      >
        清空选择
      </button>
    </div>
    <template v-else>
      <div class="scroll" tabindex="0">
        <table>
          <thead>
            <tr>
              <th>商品</th>
              <th v-for="i in rows" :key="i.product.id">
                <ShelfPhoto :p="i.product" />{{ i.product.name }}<br /><button
                  @click="remove(i.product.id)"
                >
                  移除
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="[label, get] in metrics" :key="label">
              <th scope="row">{{ label }}</th>
              <td v-for="i in rows" :key="i.product.id">{{ get(i) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <template v-if="rows.length >= 2"
        ><h3>选择建议</h3>
        <p>仅比较已知值，排除避用词命中项。关键词未命中仍需核对包装全成分。</p>
        <p v-for="[title, msg] in suggestions" :key="title">
          <b>{{ title }}</b
          >　{{ msg }}
        </p></template
      >
      <RouterLink to="/products" @click="modal?.close()">继续挑选 →</RouterLink>
    </template>
  </dialog>
</template>
<style scoped>
.compare {
  border-bottom: 1px solid var(--bee-gold);
  min-height: 40px;
  color: var(--bee-bronze);
}
dialog {
  width: min(920px, 96vw);
  max-height: 90dvh;
  background: var(--bee-paper);
  color: var(--bee-ink);
  margin: auto;
  border: none;
  padding: 0 clamp(14px, 3vw, 36px) 24px;
  overscroll-behavior: contain;
  font-size: 14px;
  line-height: 1.7;
}
dialog::backdrop {
  background: #291d1799;
}
header {
  position: sticky;
  top: 0;
  z-index: 4;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--bee-paper);
  padding: 10px 0;
  border-bottom: 1px solid var(--bee-rule);
}
h2,
h3 {
  font: normal 25px var(--bee-display);
}
p,
h3 {
  margin: 14px 0;
}
dialog button,
a {
  color: var(--bee-bronze);
  min-height: 40px;
  text-decoration: underline;
}
.scroll {
  overflow: auto;
  max-height: 48dvh;
}
table {
  width: 100%;
  border-spacing: 0;
  text-align: left;
  table-layout: auto;
}
th,
td {
  min-width: 168px;
  border-bottom: 1px solid var(--bee-rule);
  padding: 11px;
  vertical-align: top;
  font-weight: 400;
}
th:first-child {
  position: sticky;
  left: 0;
  background: var(--bee-sand);
  min-width: 88px;
  width: 100px;
  padding: 10px 6px;
  z-index: 2;
}
.photo {
  width: 90px;
  margin-bottom: 9px;
}
</style>
