import { reactive, ref } from "vue";
import type { Product, ProductWithFit } from "@/types";
import { api } from "@/services";
import { toast } from "@/composables/useToast";

export const demo = api.mode === "mock";
export const source = demo
  ? "演示商品库 · 虚构品牌与价格，AI 概念图"
  : "商品接口 · 匹配分来自匿名推荐，价格与配方待核实";
export const needs: Record<string, string> = {
  oil_control: "控油",
  volume_balance: "蓬松",
  sensitive_care: "舒缓敏感",
  anti_dandruff: "净屑",
  repair_damaged: "修护强韧",
  smooth: "柔顺",
  color: "染烫护理",
};
export const budgets = [
  "不限",
  "30 元以内",
  "30–60 元",
  "60–100 元",
  "100–200 元",
  "200 元以上",
  "自定义",
];
const limits = [
  [0, Infinity],
  [0, 30],
  [30, 60],
  [60, 100],
  [100, 200],
  [200, Infinity],
];
export const defaults = () => ({
  q: "",
  sort: "match" as "match" | "price-asc" | "price-desc",
  budget: 0,
  min: "" as number | "",
  max: "" as number | "",
  needs: [] as string[],
  brand: "",
  size: "",
  prefer: "",
  avoid: "",
  scent: "",
});
export const f = reactive(defaults());
export function range() {
  return (
    limits[f.budget] ?? [Number(f.min), f.max === "" ? Infinity : Number(f.max)]
  );
}
export function priced(p: Product) {
  return p.price > 0 && Number.isFinite(p.price);
}
export function inBudget(p: Product) {
  const [min, max] = range();
  return !f.budget || (priced(p) && p.price >= min && p.price <= max);
}
export const money = (p: Product) => (priced(p) ? "¥ " + p.price : "待确认");
export function unit(p: Product) {
  const ml = Number(/^(\d+(?:\.\d+)?)\s*(?:ml|毫升)$/i.exec(p.capacity)?.[1]);
  return ml > 0 && priced(p) ? (p.price * 100) / ml : null;
}
export const cost = (p: Product) =>
  unit(p) == null ? "待确认" : "¥ " + unit(p)!.toFixed(2);
export const score = (i: ProductWithFit) =>
  i.fitScore > 0 ? i.fitScore + "%" : "待确认";
export const names = (p: Product) =>
  p.ingredients.map((x) => x.name).join("、") || "未提供";
export function matches(p: Product, k: string) {
  const text = [
    p.name,
    p.descriptor,
    ...p.ingredients.map((i) => i.benefit),
  ].join(" ");
  if (k === "smooth") return /柔顺/.test(text);
  if (k === "color") return /染烫|烫染|护色/.test(text);
  return p.tags.some((t) => t === k);
}
export function labels(p: Product) {
  return (
    Object.keys(needs)
      .filter((k) => matches(p, k))
      .map((k) => needs[k])
      .join(" · ") || "未标注"
  );
}
export function scent(p: Product) {
  return (
    p.descriptor.match(/无香精|无香|低致敏香|淡香|花香|木质香|果香/)?.[0] ||
    "未标注"
  );
}
const terms = (s: string) =>
  s
    .split(/[,，、]/)
    .map((t) => t.trim().toLowerCase())
    .filter(Boolean);
export function hits(p: Product, s: string, warning = false) {
  const text = [
    ...p.ingredients.map((x) => x.name + " " + (x.inci || "")),
    warning ? p.caution : "",
  ]
    .join("|")
    .toLowerCase();
  return terms(s).filter((t) => text.includes(t));
}
export function passes(p: Product) {
  return (
    inBudget(p) &&
    (!f.brand || f.brand === p.brand) &&
    (!f.size || f.size === p.capacity) &&
    (!f.scent || scent(p).includes(f.scent)) &&
    f.needs.every((k) => matches(p, k)) &&
    hits(p, f.prefer).length === terms(f.prefer).length &&
    !hits(p, f.avoid, true).length
  );
}
// Only keep IDs between views. Refresh comparison data on open.
export const selected = ref<string[]>([]);
export function toggle(id: string) {
  if (selected.value.includes(id))
    selected.value = selected.value.filter((x) => x !== id);
  else if (selected.value.length < 3) selected.value.push(id);
  else return toast("最多对比 3 款，请先移除一款", "warn");
}
export const lite =
  (navigator.hardwareConcurrency || 8) <= 4 ||
  !!(navigator as Navigator & { connection?: { saveData?: boolean } })
    .connection?.saveData;
