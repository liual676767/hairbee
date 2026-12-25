<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  ArrowRight,
  Heart,
  Info,
  ShieldCheck,
  Share2,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SheetModal from "@/components/SheetModal.vue";
import ProductHero from "@/components/product/ProductHero.vue";
import ProductMatchCard from "@/components/product/ProductMatchCard.vue";
import ProductSpecPanel from "@/components/product/ProductSpecPanel.vue";
import ProductRitualReviews from "@/components/product/ProductRitualReviews.vue";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import type { ProductDetailResult } from "@/services/types";

const route = useRoute();
const router = useRouter();
const detail = ref<ProductDetailResult | null>(null);
const loading = ref(true);
const error = ref("");
const purchaseOpen = ref(false);

const product = computed(() => detail.value?.product ?? null);
const favorite = computed(() => (product.value ? store.favorites.includes(product.value.id) : false));
const hasPurchaseLink = computed(() => {
  // 演示/当前数据契约里没有购买链接字段；只有明确提供链接时才允许点击「前往购买」
  const candidate = product.value as (Record<string, unknown> | null) | undefined;
  const link = candidate?.purchaseUrl;
  return typeof link === "string" && link.length > 0;
});

/** 需求标签文案沿用既有页面映射，不引入新的商品数据 */
const tagLabels: Record<string, string> = {
  oil_control: "控油净澈",
  sensitive_care: "舒缓敏感",
  anti_dandruff: "净屑调理",
  repair_damaged: "修护强韧",
  volume_balance: "蓬松轻盈",
};
const tagLabel = (tag: string) => tagLabels[tag] ?? tag;

/** 防止快速切换商品时旧请求覆盖新结果 */
let requestToken = 0;
let alive = true;
const load = async () => {
  const id = String(route.params.id);
  const token = ++requestToken;
  loading.value = true;
  error.value = "";
  try {
    const result = await api.getProduct(id);
    if (token !== requestToken || !alive) return;
    detail.value = result;
  } catch (err) {
    if (token !== requestToken || !alive) return;
    detail.value = null;
    error.value = err instanceof Error ? err.message : "商品加载失败";
  } finally {
    if (token === requestToken && alive) loading.value = false;
  }
};

onMounted(load);
onBeforeUnmount(() => {
  alive = false;
});
watch(
  () => route.params.id,
  (next) => {
    if (!next || String(next) === product.value?.id) return;
    void load();
  },
);

const toggleFavorite = async () => {
  if (!product.value) return;
  const result = await api.toggleFavorite(product.value.id);
  store.favorites = result.favorites;
  toast(result.favorite ? "已收藏，可在个人中心查看" : "已取消收藏", "success");
};

const share = async () => {
  try {
    await navigator.clipboard.writeText(window.location.href);
    toast("商品链接已复制", "success");
  } catch {
    toast("长按地址栏可复制当前链接");
  }
};

/** 无购买链接时按钮禁用，点击只打开如实说明，不产生任何成功反馈 */
const openPurchaseNotice = () => {
  if (!product.value) return;
  purchaseOpen.value = true;
};

const goAdvisor = () => router.push("/advisor");
const goIngredients = () => router.push("/ingredients");
const openRelated = (id: string) => router.push(`/product/${id}`);
</script>

<template>
  <div class="page detail">
    <PageHeader title="商品详情" eyebrow="Product Ritual" fallback="/products">
      <template #right>
        <button type="button" class="icon-btn" aria-label="分享商品" @click="share">
          <Share2 :size="17" :stroke-width="1.9" />
        </button>
      </template>
    </PageHeader>

    <div v-if="loading" class="detail-state page-pad">
      <div class="detail-skeleton"></div>
      <p>正在翻开这瓶的配方档案…</p>
    </div>

    <div v-else-if="error || !detail || !product" class="detail-state page-pad">
      <BeeAvatar :size="70" ring />
      <h2 class="display">这瓶暂时找不到</h2>
      <p>{{ error || "商品可能已下架，去看看其它匹配款吧。" }}</p>
      <button type="button" class="btn btn--primary btn--sm" @click="router.replace('/products')">回到精选货架</button>
    </div>

    <template v-else>
      <!-- 主视觉 -->
      <ProductHero :product="product" :fit-score="detail.fitScore" :in-top-three="detail.inTopThree" />

      <!-- 品牌、名称与价格 -->
      <section class="detail-intro page-pad">
        <div class="detail-brandrow">
          <span class="detail-brand">{{ product.brand }}</span>
          <span class="detail-branden">{{ product.brandEn }}</span>
          <span class="detail-series">{{ product.series }}</span>
        </div>
        <h1 class="detail-name display">{{ product.name }}</h1>
        <p class="detail-desc">{{ product.descriptor }}</p>
        <div class="detail-pricerow">
          <div class="detail-price">
            <span class="detail-currency">¥</span>
            <span class="detail-amount num">{{ product.price }}</span>
            <span v-if="product.originalPrice" class="detail-original num">¥{{ product.originalPrice }}</span>
            <span class="detail-cap">{{ product.capacity }}</span>
          </div>
          <button
            type="button"
            class="detail-fav"
            :class="{ 'is-on': favorite }"
            :aria-pressed="favorite"
            @click="toggleFavorite"
          >
            <Heart :size="17" :stroke-width="2" :fill="favorite ? 'currentColor' : 'none'" />
            {{ favorite ? "已收藏" : "收藏" }}
          </button>
        </div>
        <p class="detail-demo">
          <Info :size="13" :stroke-width="2.1" />
          演示数据 · 品牌与价格为虚构，无购买链接
        </p>
        <div class="detail-tags">
          <span class="detail-tags__label">适用发质</span>
          <span v-for="tag in product.tags" :key="tag" class="tag tag--rose">{{ tagLabel(tag) }}</span>
          <span v-if="product.commercial" class="tag tag--line">含合作推广（演示）</span>
        </div>
      </section>

      <!-- 匹配解读 -->
      <ProductMatchCard
        :fit-score="detail.fitScore"
        :reasons="detail.reasons"
        :matched-ingredients="detail.matchedIngredients"
        @ask="goAdvisor"
      />

      <!-- 规格 / 配方 / 注意 -->
      <ProductSpecPanel :product="product" />

      <!-- 使用方法 / 评价 / 相关 -->
      <ProductRitualReviews
        :usage="product.usage"
        :reviews="product.reviews"
        :related="detail.related"
        @open="openRelated"
      />

      <!-- 披露 -->
      <section class="page-pad detail-block">
        <div class="disclosure">
          <ShieldCheck :size="15" :stroke-width="1.9" />
          <div>
            <p>
              本页商品来自发小蜜合成演示数据集：品牌、名称、价格、成分与评价均为虚构，不是真实在售商品，也不构成购买建议。页面未接入任何购买链接，不会产生佣金。
            </p>
            <p v-if="product.commercial">「含合作推广（演示）」仅用于展示标识样式，不代表真实商业合作。</p>
          </div>
        </div>
      </section>

      <div class="detail-spacer"></div>

      <!-- 底部操作条：无链接时「前往购买」禁用并附说明 -->
      <div class="buybar">
        <button
          type="button"
          class="buybar__fav icon-btn"
          :class="{ 'is-on': favorite }"
          :aria-label="favorite ? '取消收藏' : '收藏'"
          @click="toggleFavorite"
        >
          <Heart :size="19" :stroke-width="2" :fill="favorite ? 'currentColor' : 'none'" />
        </button>
        <button type="button" class="buybar__ask icon-btn" aria-label="问小蜜" @click="goAdvisor">
          <Info :size="18" :stroke-width="1.9" />
        </button>
        <div class="buybar__cta-wrap">
          <button
            v-if="hasPurchaseLink"
            type="button"
            class="btn btn--primary buybar__cta"
            @click="openPurchaseNotice"
          >
            前往购买
          </button>
          <button
            v-else
            type="button"
            class="btn buybar__cta buybar__cta--disabled"
            disabled
            aria-disabled="true"
            @click="openPurchaseNotice"
          >
            前往购买
          </button>
          <button
            type="button"
            class="buybar__note"
            :class="{ 'buybar__note--link': !hasPurchaseLink }"
            :disabled="hasPurchaseLink"
            @click="openPurchaseNotice"
          >
            {{ hasPurchaseLink ? "购买渠道由商品来源方提供" : "演示数据，无真实购买链接 · 查看说明" }}
          </button>
        </div>
      </div>

      <!-- 购买说明弹层：只说明演示态，不复制、不跳转、不承诺购买 -->
      <SheetModal v-model="purchaseOpen" title="演示商品说明" sub="关于这款商品能不能买">
        <div class="purchase-sheet">
          <div class="purchase-sheet__goods">
            <div class="purchase-sheet__visual"><ProductVisual :product="product" variant="mini" /></div>
            <div class="purchase-sheet__meta">
              <span>{{ product.brand }} · {{ product.series }}</span>
              <b>{{ product.name }}</b>
              <em class="num">¥{{ product.price }} · {{ product.capacity }}</em>
            </div>
          </div>
          <p>这款商品来自发小蜜合成演示数据集：品牌、名称、价格与功效均为虚构，不是真实在售商品。</p>
          <p>当前页面没有购买链接，也不会生成购买口令，无法下单或跳转到官方旗舰店。「前往购买」按钮处于禁用状态。</p>
          <p class="purchase-sheet__hint">接入真实商品后才会提供购买入口；在那之前，可以参考成分速查或问小蜜了解护理方向。</p>
          <div class="purchase-sheet__links">
            <button type="button" class="text-link" @click="purchaseOpen = false; goIngredients()">
              去成分速查 <ArrowRight :size="13" :stroke-width="2.1" />
            </button>
            <button type="button" class="text-link" @click="purchaseOpen = false; goAdvisor()">
              问小蜜 <ArrowRight :size="13" :stroke-width="2.1" />
            </button>
          </div>
        </div>
        <template #footer>
          <button type="button" class="btn btn--primary btn--block" @click="purchaseOpen = false">知道了</button>
        </template>
      </SheetModal>
    </template>
  </div>
</template>

<style scoped>
.detail {
  padding-bottom: 108px;
}

.detail-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding-top: 80px;
  gap: 12px;
}

.detail-state h2 {
  font-size: 22px;
}

.detail-state p {
  font-size: 12.5px;
  color: var(--muted);
  line-height: 1.7;
  max-width: 250px;
  margin-bottom: 6px;
}

.detail-skeleton {
  width: 100%;
  height: 320px;
  border-radius: 28px;
  background: linear-gradient(100deg, var(--hb-neutral-soft) 20%, var(--hb-bg) 40%, var(--hb-neutral-soft) 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

.detail-intro {
  padding-top: 18px;
}

.detail-brandrow {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--honey-deep);
  text-transform: uppercase;
}

.detail-brand {
  font-size: 11px;
  letter-spacing: 0.06em;
}

.detail-branden {
  padding-left: 8px;
  border-left: 1px solid var(--line-strong);
  color: var(--honey-deep);
  opacity: 0.82;
}

.detail-series {
  padding-left: 8px;
  border-left: 1px solid var(--line-strong);
  letter-spacing: 0.04em;
  font-weight: 500;
  color: var(--muted);
  text-transform: none;
  font-size: 10.5px;
}

.detail-name {
  margin-top: 8px;
  font-size: clamp(23px, 6.4vw, 27px);
  line-height: 1.32;
  text-wrap: balance;
}

.detail-desc {
  margin-top: 6px;
  font-size: 13px;
  color: var(--ink-3);
  line-height: 1.6;
}

.detail-pricerow {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
}

.detail-price {
  display: flex;
  align-items: baseline;
  min-width: 0;
  color: var(--ink);
}

.detail-currency {
  font-family: var(--font-num);
  font-size: 15px;
  font-weight: 700;
  margin-right: 2px;
}

.detail-amount {
  font-size: 32px;
  font-weight: 700;
  line-height: 1;
}

.detail-original {
  margin-left: 7px;
  font-size: 12px;
  color: var(--faint);
  text-decoration: line-through;
}

.detail-cap {
  margin-left: 8px;
  font-size: 11px;
  color: var(--muted);
  white-space: nowrap;
}

.detail-fav {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
  height: 36px;
  padding: 0 13px;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-3);
  white-space: nowrap;
  transition: all 0.2s ease;
}

.detail-fav.is-on {
  color: var(--rose-deep);
  border-color: rgba(223, 91, 108, 0.35);
  background: var(--rose-soft);
}

.detail-demo {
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

.detail-demo svg {
  flex-shrink: 0;
}

.detail-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
}

.detail-tags__label {
  font-size: 10.5px;
  color: var(--muted);
  letter-spacing: 0.04em;
  margin-right: 1px;
}

.detail-block {
  margin-top: 26px;
}

.disclosure {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 12px 13px;
  border-radius: 16px;
  background: var(--hb-neutral-soft);
  color: var(--muted);
}

.disclosure svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--ink-3);
}

.disclosure p {
  font-size: 10.5px;
  line-height: 1.7;
}

.disclosure p + p {
  margin-top: 5px;
}

.detail-spacer {
  height: 12px;
}

/* 购买说明弹层 */
.purchase-sheet {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.purchase-sheet__goods {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px;
  border-radius: 18px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.purchase-sheet__visual {
  width: 58px;
  height: 66px;
  border-radius: 12px;
  overflow: hidden;
  flex-shrink: 0;
}

.purchase-sheet__meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.purchase-sheet__meta span {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: var(--honey-deep);
}

.purchase-sheet__meta b {
  font-family: var(--font-serif);
  font-size: 14px;
  color: var(--ink);
  line-height: 1.4;
}

.purchase-sheet__meta em {
  font-style: normal;
  font-size: 11px;
  color: var(--muted);
}

.purchase-sheet p {
  font-size: 12px;
  line-height: 1.72;
  color: var(--ink-2);
}

.purchase-sheet__hint {
  color: var(--muted) !important;
}

.purchase-sheet__links {
  display: flex;
  gap: 16px;
  padding-top: 4px;
}

.purchase-sheet__links .text-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 11.5px;
  font-weight: 600;
}

/* 底部操作条 */
.buybar {
  position: fixed;
  left: 50%;
  bottom: 0;
  transform: translateX(-50%);
  z-index: 55;
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  max-width: 480px;
  padding: 10px 16px calc(env(safe-area-inset-bottom, 0px) + 10px);
  background: rgba(255, 252, 247, 0.94);
  backdrop-filter: blur(20px) saturate(1.2);
  -webkit-backdrop-filter: blur(20px) saturate(1.2);
  border-top: 1px solid rgba(70, 42, 24, 0.08);
  box-shadow: 0 -16px 34px -24px rgba(70, 42, 24, 0.42);
}

.buybar__fav,
.buybar__ask {
  width: 46px;
  height: 46px;
  border-radius: 15px;
  background: var(--surface);
  border: 1px solid var(--line);
  color: var(--ink-2);
  flex-shrink: 0;
}

.buybar__fav.is-on {
  color: var(--rose);
  background: var(--rose-soft);
  border-color: rgba(223, 91, 108, 0.3);
}

.buybar__cta-wrap {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.buybar__cta {
  width: 100%;
  min-height: 44px;
  padding: 0 16px;
  font-size: 13.5px;
}

.buybar__cta--disabled,
.buybar__cta--disabled[disabled] {
  background: var(--hb-neutral-soft);
  color: var(--muted);
  border: 1px solid var(--line);
  opacity: 0.9;
  cursor: not-allowed;
}

.buybar__note {
  font-size: 9.5px;
  color: var(--muted);
  text-align: center;
  line-height: 1.3;
  background: none;
  border: 0;
  padding: 0;
  width: 100%;
}

/* 演示态：说明本身作为可点的说明入口（禁用按钮不能承载点击） */
.buybar__note--link {
  color: var(--rose-deep);
  text-decoration: underline;
  text-underline-offset: 2px;
  cursor: pointer;
}
</style>
