<script setup lang="ts">
import { personal } from "@/components/personal/data";
import PersonalPanel from "@/components/personal/PersonalPanel.vue";
import { computed, onMounted, onBeforeUnmount, ref, watch } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowUpRight,
  Check,
  ChevronDown,
  FlaskConical,
  Search,
  Sparkles,
  TriangleAlert,
  X,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import { api } from "@/services";
import { productPalettes } from "@/theme/palettes";
import type { AnalysisReport, IngredientFaq, ProductWithFit } from "@/types";

const router = useRouter();
const query = ref("");
const verdict = ref<"all" | "good" | "caution">("all");
const items = ref<IngredientFaq[]>([]);
const allItems = ref<IngredientFaq[]>([]);
const loading = ref(true);
const expandedId = ref<string>("");
const spotlightId = ref("panthenol");
const report = ref<AnalysisReport | null>(null);

/** 是否处于「搜索或筛选」状态：任一成立即让 spotlight 让位给结果 */
const searching = computed(() => query.value.trim().length > 0 || verdict.value !== "all");

const counts = computed(() => ({
  all: allItems.value.length,
  good: allItems.value.filter((item) => item.verdict === "good").length,
  caution: allItems.value.filter((item) => item.verdict === "caution").length,
}));

const spotlight = computed<IngredientFaq | null>(
  () => allItems.value.find((item) => item.id === spotlightId.value) ?? allItems.value.find((item) => item.id === "panthenol") ?? null,
);

/** 本地产品索引（仅用于成分关联商品的名称/配色展示） */
const relatedProducts = (ids: string[]) =>
  ids.map((id) => allProductsMap.value[id]).filter(Boolean);

const allProductsMap = ref<Record<string, { id: string; name: string; brand: string; visual: { palette: keyof typeof productPalettes } }>>({});

let timer = 0, requestId = 0;
onBeforeUnmount(()=>{ clearTimeout(timer); requestId++; });
const load = async () => {
  const id=++requestId;
  loading.value = true;
  try {
    const result = await api.listIngredients({ q: query.value, verdict: verdict.value });
    if(id===requestId) items.value = result.items;
  } catch {
    // remote 模式下成分检索需要登录态；失败时保留空列表，不用示例数据顶替
    if(id===requestId) items.value = [];
  } finally {
    if(id===requestId) loading.value = false;
  }
};

watch(query, () => {
  window.clearTimeout(timer);
  timer = window.setTimeout(load, 150);
});
watch(verdict, load);

onMounted(async () => {
  const [all, reportRes, productList] = await Promise.all([
    api.listIngredients().catch(() => ({ items: [] as IngredientFaq[], total: 0 })),
    api.getReport().catch(() => ({ report: null })),
    api.listProducts({}).catch(() => ({ items: [] as ProductWithFit[], total: 0 })),
  ]);
  allItems.value = all.items;
  items.value = all.items;
  report.value = "isDemo" in reportRes && reportRes.isDemo ? null : reportRes.report;
  loading.value = false;
  allProductsMap.value = Object.fromEntries(productList.items.map((item) => [item.product.id, item.product]));
});

const verdictLabel = (value: IngredientFaq["verdict"]) => (value === "good" ? "友好" : "留意");

const fitLine = (item: IngredientFaq) => {
  const profile = report.value?.source === "cloud" && !report.value.personalizationEnabled ? null : report.value?.profile;
  if (!profile) return "完成发质检测后，可查看针对你的建议。";
  if (item.suit.includes(profile.id)) return `适合你当前的「${profile.shortName}」状态，可以优先考虑。`;
  if (item.verdict === "good") return `对「${profile.shortName}」温和友好，可作为日常备选。`;
  return `对「${profile.shortName}」不是首选，若想尝试，建议降低频率并先局部测试。`;
};

const toggleExpand = (id: string) => {
  expandedId.value = expandedId.value === id ? "" : id;
};

const pickSpotlight = (id: string) => {
  spotlightId.value = id;
  expandedId.value = "";
  window.scrollTo({ top: 0, behavior: "smooth" });
};

const pickVerdict = (value: "all" | "good" | "caution") => {
  verdict.value = value;
  expandedId.value = "";
};

const clearAll = () => {
  query.value = "";
  verdict.value = "all";
  expandedId.value = "";
};

const paletteBg = (item: { visual: { palette: keyof typeof productPalettes } }) => {
  const p = productPalettes[item.visual.palette];
  return `linear-gradient(140deg, ${p.bg1}, ${p.bg2})`;
};
</script>

<template>
  <div class="page ingredients">
    <PageHeader title="成分速查" eyebrow="Ingredient Index" fallback="/home">
      <template #right>
        <span class="ing-head-count num">{{ counts.all }} 种</span>
      </template>
    </PageHeader>

    <header class="ing-intro page-pad">
      <h1 class="display">看懂瓶身上的<br />每一个名字。</h1>
      <p>{{ api.mode === "mock" ? "成分资料及关联商品为本地示例，不能用于确认真实配方。" : "成分资料由接口提供，仅作参考。" }}</p>

      <label class="field ing-search">
        <Search :size="17" :stroke-width="1.9" />
        <input v-model="query" type="search" placeholder="搜成分名或英文，如「水杨酸」「B5」" aria-label="搜索成分" />
        <button v-if="query" type="button" aria-label="清空搜索" @click="query = ''"><X :size="14" :stroke-width="2.2" /></button>
      </label>
    </header>

    <details class="page-pad"><summary>我的成分记录与避用偏好</summary><PersonalPanel mode="ingredients" :query="query" /></details>
    <!-- 本期手帖 -->
    <!-- 搜索/筛选/展开条目时隐藏 spotlight，避免与结果区信息竞争 -->
    <section v-if="spotlight && !searching && !expandedId" class="page-pad ing-spot">
      <div class="spot">
        <div class="spot__top">
          <span class="eyebrow eyebrow--light">Ingredient of the issue</span>
          <span class="spot__verdict" :class="`spot__verdict--${spotlight.verdict}`">
            {{ verdictLabel(spotlight.verdict) }}
          </span>
        </div>
        <div class="spot__head">
          <div>
            <h2 class="spot__name display">{{ spotlight.name }}</h2>
            <span class="spot__inci num">{{ spotlight.inci }}</span>
          </div>
          <span class="spot__glyph num">{{ spotlight.id === "panthenol" ? "B5" : spotlight.name.slice(0, 1) }}</span>
        </div>
        <p class="spot__short">{{ spotlight.short }}</p>
        <p class="spot__what">{{ spotlight.what }}</p>
        <div class="spot__fit">
          <BeeAvatar :size="28" />
          <p><b>对你的发质：</b>{{ fitLine(spotlight) }}</p>
        </div>
        <p class="spot__note">{{ spotlight.note }}</p>
        <div v-if="relatedProducts(spotlight.relatedProductIds).length" class="spot__related">
          <span>含于</span>
          <button
            v-for="p in relatedProducts(spotlight.relatedProductIds)"
            :key="p.id"
            type="button"
            class="spot__product"
            @click="router.push(`/product/${p.id}`)"
          >
            <i :style="{ background: paletteBg(p as any) }"></i>
            {{ p.name }}
            <ArrowUpRight :size="12" :stroke-width="2.2" />
          </button>
        </div>
      </div>
    </section>

    <!-- 列表 -->
    <section class="page-pad ing-list">
      <div class="ing-tabs">
        <button
          v-for="tab in ([
            { id: 'all', label: '全部' },
            { id: 'good', label: '友好' },
            { id: 'caution', label: '留意' },
          ] as const)"
          :key="tab.id"
          type="button"
          class="ing-tab"
          :class="{ 'is-active': verdict === tab.id }"
          @click="pickVerdict(tab.id)"
        >
          {{ tab.label }}
          <span class="num">{{ counts[tab.id] }}</span>
        </button>
      </div>

      <div class="ing-listhead">
        <span>{{ searching ? "搜索结果" : "成分档案" }}</span>
        <span class="num">{{ items.length }} 项</span>
      </div>
      <p v-if="searching" class="ing-searchhint">
        正在按「{{ query || "当前筛选" }}」查看 {{ items.length }} 条结果；清空搜索即可回到成分档案与本期的成分手帖。
        <button type="button" class="ing-searchhint__reset" @click="clearAll">清空搜索与筛选</button>
      </p>

      <TransitionGroup name="acc" tag="div" class="ing-rows">
        <article
          v-for="item in items"
          :key="item.id"
          class="ing"
          :class="{ 'is-open': expandedId === item.id, 'is-good': item.verdict === 'good' }"
        >
          <button type="button" class="ing__head" :aria-expanded="expandedId === item.id" @click="toggleExpand(item.id)">
            <span class="ing__mark" :class="`ing__mark--${item.verdict}`">
              <Check v-if="item.verdict === 'good'" :size="14" :stroke-width="2.6" />
              <TriangleAlert v-else :size="14" :stroke-width="2.2" />
            </span>
            <span class="ing__main">
              <span class="ing__name">{{ item.name }}<em>{{ verdictLabel(item.verdict) }}</em></span>
              <span class="ing__inci num">{{ item.inci }}</span>
              <span class="ing__short">{{ item.short }}</span>
            </span>
            <ChevronDown :size="17" :stroke-width="2" class="ing__chev" />
          </button>

          <Transition name="expand">
            <div v-if="expandedId === item.id" class="ing__body">
              <button class="ing__spotlink" @click="personal.data.favoriteIngredients = personal.data.favoriteIngredients.includes(item.name) ? personal.data.favoriteIngredients.filter(x=>x!==item.name) : [...personal.data.favoriteIngredients,item.name]">{{ personal.data.favoriteIngredients.includes(item.name) ? '取消收藏' : '收藏此成分' }}</button>
              <div class="ing__block">
                <span>它是什么</span>
                <p>{{ item.what }}</p>
              </div>
              <div class="ing__block">
                <span>小蜜提醒</span>
                <p>{{ item.note }}</p>
              </div>
              <div class="ing__fit">
                <Sparkles :size="13" :stroke-width="2" />
                <p>{{ fitLine(item) }}</p>
              </div>
              <p v-if="api.mode === 'mock'">以下为演示商品关联，非真实配方信息。</p><div v-if="relatedProducts(item.relatedProductIds).length" class="ing__related">
                <button
                  v-for="p in relatedProducts(item.relatedProductIds)"
                  :key="p.id"
                  type="button"
                  @click="router.push(`/product/${p.id}`)"
                >
                  {{ p.name }}
                  <ArrowUpRight :size="12" :stroke-width="2.2" />
                </button>
              </div>
              <button v-if="!searching && expandedId !== spotlightId" type="button" class="ing__spotlink" @click="pickSpotlight(item.id)">
                设为上方「本期手帖」<ArrowUpRight :size="12" :stroke-width="2" />
              </button>
            </div>
          </Transition>
        </article>
      </TransitionGroup>

      <div v-if="!loading && items.length === 0" class="ing-empty">
        <BeeAvatar :size="66" ring />
        <h3 class="display">这个词，小蜜还在查</h3>
        <p>暂时没有找到「{{ query }}」的解读。可以试试搜索「水杨酸」「泛醇」「硅油」或清空筛选。</p>
        <button type="button" class="btn btn--primary btn--sm" @click="clearAll">查看全部成分</button>
      </div>

      <div class="ing-note">
        <FlaskConical :size="14" :stroke-width="1.9" />
        <p>成分解读仅作日常护理科普，不替代医生或药师的建议。头皮出现明显红斑、破损、渗液或突然大量脱发时，请及时就医。</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.ingredients {
  padding-bottom: 44px;
}

.ing-head-count {
  padding: 6px 11px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface);
  font-size: 11px;
  color: var(--ink-3);
  white-space: nowrap;
}

.ing-intro {
  padding-top: 8px;
}

.ing-intro h1 {
  font-size: clamp(28px, 7.8vw, 33px);
  line-height: 1.28;
}

.ing-intro p {
  margin-top: 10px;
  max-width: 318px;
  font-size: 12.3px;
  line-height: 1.72;
  color: var(--ink-3);
  text-wrap: pretty;
}

.ing-search {
  margin-top: 16px;
  height: 48px;
  border-radius: 16px;
  background: rgba(255, 253, 249, 0.92);
}

.ing-search svg {
  color: var(--muted);
  flex-shrink: 0;
}

.ing-search input {
  appearance: none;
  -webkit-appearance: none;
  font-size: 13px;
}

.ing-search input::-webkit-search-cancel-button {
  display: none;
}

.ing-search button {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--surface-3);
  color: var(--ink-3);
  flex-shrink: 0;
}

/* 本期手帖 */
.ing-spot {
  margin-top: 18px;
}

.spot {
  position: relative;
  padding: 17px 17px 16px;
  border-radius: 28px;
  color: #fff3e2;
  overflow: hidden;
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(224, 146, 68, 0.38) 0%, rgba(224, 146, 68, 0) 60%),
    linear-gradient(155deg, #352016 0%, #2a1810 56%, #22130c 100%);
  box-shadow: 0 26px 46px -28px rgba(44, 26, 17, 0.68);
}

.spot__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.spot__verdict {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.spot__verdict--good {
  background: rgba(143, 190, 154, 0.2);
  color: #b9dcbe;
}

.spot__verdict--caution {
  background: rgba(246, 201, 109, 0.18);
  color: #f6c96d;
}

.spot__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-top: 11px;
}

.spot__name {
  color: #fff6e8;
  font-size: 26px;
  line-height: 1.25;
}

.spot__inci {
  display: block;
  margin-top: 5px;
  font-size: 10px;
  letter-spacing: 0.06em;
  color: rgba(255, 240, 222, 0.55);
}

.spot__glyph {
  font-size: 54px;
  font-style: italic;
  font-weight: 700;
  line-height: 1;
  color: rgba(246, 201, 109, 0.16);
  flex-shrink: 0;
  margin-top: 2px;
}

.spot__short {
  margin-top: 10px;
  font-family: var(--font-serif);
  font-size: 14.5px;
  font-weight: 700;
  color: #f4c977;
  line-height: 1.5;
}

.spot__what {
  margin-top: 7px;
  font-size: 12px;
  line-height: 1.74;
  color: rgba(255, 242, 228, 0.82);
  text-wrap: pretty;
}

.spot__fit {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 13px;
  padding: 9px 10px;
  border-radius: 14px;
  background: rgba(255, 244, 228, 0.07);
  border: 1px solid rgba(255, 244, 228, 0.1);
}

.spot__fit p {
  font-size: 11px;
  line-height: 1.6;
  color: rgba(255, 242, 228, 0.86);
}

.spot__fit b {
  color: #f6c96d;
  font-weight: 600;
}

.spot__note {
  margin-top: 10px;
  font-size: 11px;
  line-height: 1.7;
  color: rgba(255, 240, 222, 0.58);
}

.spot__related {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 244, 228, 0.12);
}

.spot__related > span {
  font-size: 10px;
  color: rgba(255, 240, 222, 0.46);
  margin-right: 2px;
}

.spot__product {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  padding: 5px 9px 5px 6px;
  border-radius: 999px;
  background: rgba(255, 244, 228, 0.1);
  color: #ffe9c8;
  font-size: 10.5px;
  font-weight: 500;
  white-space: nowrap;
}

.spot__product i {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  flex-shrink: 0;
}

.spot__product svg {
  flex-shrink: 0;
  opacity: 0.7;
}

/* 列表 */
.ing-list {
  margin-top: 22px;
}

.ing-tabs {
  display: flex;
  gap: 4px;
  padding: 4px;
  background: var(--surface-3);
  border-radius: 15px;
}

.ing-tab {
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 36px;
  border-radius: 11px;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-3);
  transition: all 0.2s ease;
  white-space: nowrap;
}

.ing-tab span {
  font-size: 10px;
  opacity: 0.62;
}

.ing-tab.is-active {
  background: var(--surface);
  color: var(--ink);
  font-weight: 700;
  box-shadow: 0 5px 12px -8px rgba(96, 58, 34, 0.4);
}

.ing-searchhint {
  margin: 6px 0 10px;
  padding: 9px 12px;
  border-radius: 12px;
  background: var(--rose-soft);
  font-size: 11px;
  line-height: 1.65;
  color: var(--rose-deep);
}

.ing-searchhint__reset {
  display: inline;
  margin-left: 6px;
  padding: 0;
  font-size: 11px;
  font-weight: 600;
  color: var(--rose-deep);
  text-decoration: underline;
  background: none;
  border: none;
}

.ing-listhead {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 16px 2px 9px;
  font-size: 10.5px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.ing-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ing {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 20px;
  box-shadow: 0 10px 22px -22px rgba(96, 58, 34, 0.4);
  overflow: hidden;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.ing.is-open {
  border-color: rgba(70, 42, 24, 0.18);
  box-shadow: var(--shadow-1);
}

.ing__head {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  width: 100%;
  padding: 13px 14px;
  text-align: left;
}

.ing__mark {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 10px;
  flex-shrink: 0;
  margin-top: 1px;
}

.ing__mark--good {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.ing__mark--caution {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.ing__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.ing__name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.4;
}

.ing__name em {
  font-family: var(--font-sans);
  font-style: normal;
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.06em;
  padding: 2px 6px;
  border-radius: 6px;
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.ing.is-good .ing__name em {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.ing__inci {
  margin-top: 2px;
  font-size: 9px;
  letter-spacing: 0.04em;
  color: var(--faint);
  line-height: 1.4;
}

.ing__short {
  margin-top: 4px;
  font-size: 11.8px;
  color: var(--ink-3);
  line-height: 1.5;
}

.ing__chev {
  flex-shrink: 0;
  margin-top: 6px;
  color: var(--faint);
  transition: transform 0.26s var(--ease);
}

.ing.is-open .ing__chev {
  transform: rotate(180deg);
  color: var(--ink-3);
}

.ing__body {
  padding: 0 14px 15px 55px;
}

.ing__block {
  padding-top: 10px;
  border-top: 1px solid var(--line);
}

.ing__block span {
  display: block;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--honey-deep);
  margin-bottom: 3px;
}

.ing__block p {
  font-size: 12px;
  line-height: 1.72;
  color: var(--ink-3);
  text-wrap: pretty;
}

.ing__fit {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 10px;
  padding: 8px 10px;
  border-radius: 12px;
  background: var(--rose-tint);
  color: var(--rose-deep);
}

.ing__fit svg {
  flex-shrink: 0;
  margin-top: 2px;
}

.ing__fit p {
  font-size: 11px;
  line-height: 1.6;
  color: var(--ink-2);
}

.ing__related {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.ing__related button {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 6px 10px;
  border-radius: 999px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  font-size: 10.5px;
  font-weight: 500;
  color: var(--ink-2);
}

.ing__spotlink {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-top: 11px;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--honey-deep);
}

.expand-enter-active,
.expand-leave-active {
  transition: opacity 0.24s ease, transform 0.26s var(--ease);
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

.ing-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 34px 22px 30px;
  border-radius: 24px;
  border: 1px dashed var(--line-strong);
  background: var(--surface);
}

.ing-empty h3 {
  margin-top: 12px;
  font-size: 19px;
}

.ing-empty p {
  margin: 7px 0 14px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--muted);
  max-width: 255px;
}

.ing-note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin-top: 18px;
  padding: 12px 13px;
  border-radius: 16px;
  background: rgba(247, 238, 227, 0.66);
  color: var(--muted);
}

.ing-note svg {
  flex-shrink: 0;
  margin-top: 2px;
}

.ing-note p {
  font-size: 10.5px;
  line-height: 1.7;
}
</style>
