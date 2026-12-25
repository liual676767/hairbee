<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  ArrowRight,
  Check,
  ChevronRight,
  Heart,
  Info,
  MessageCircle,
  Share2,
  ShieldCheck,
  Sparkles,
  Star,
  TriangleAlert,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SectionHead from "@/components/SectionHead.vue";
import SheetModal from "@/components/SheetModal.vue";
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
// 同一路由只换参数（相关商品跳转）时，若组件被复用必须重新拉取；
// 当前 App.vue 用 fullPath 作 key 会重建组件，这里是兜底，避免将来去掉 key 后内容不更新。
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

/**
 * 购买入口：演示商品没有购买链接，也没有购买口令。
 * 这里只打开一段如实说明，不复制任何内容、不跳转外部渠道，避免伪造成功反馈。
 */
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
      <section class="detail-hero page-pad">
        <div class="detail-stage">
          <ProductVisual :product="product" variant="hero" />
          <span class="detail-match">
            <Sparkles :size="12" :stroke-width="2.2" />
            匹配度 <b class="num">{{ detail.fitScore }}%</b>
          </span>
          <span v-if="detail.inTopThree" class="detail-top">小蜜推荐</span>
        </div>
      </section>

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

      <!-- 小蜜匹配解读 -->
      <section class="page-pad detail-block">
        <div class="matchcard">
          <div class="matchcard__head">
            <div class="matchcard__who">
              <BeeAvatar :size="38" ring />
              <div>
                <span class="eyebrow eyebrow--light">Why it fits</span>
                <h2 class="matchcard__title">为什么它适合你</h2>
              </div>
            </div>
            <div class="matchcard__score">
              <span class="num">{{ detail.fitScore }}</span>
              <em>/ 100</em>
            </div>
          </div>
          <div class="matchcard__bar">
            <i :style="{ width: `${detail.fitScore}%` }"></i>
          </div>
          <div v-if="detail.matchedIngredients.length" class="matchcard__hits">
            <span class="matchcard__hits-label">命中成分</span>
            <span v-for="item in detail.matchedIngredients" :key="item.name" class="matchcard__hit">{{ item.name }}</span>
          </div>
          <ul v-if="detail.reasons.length" class="matchcard__reasons">
            <li v-for="(reason, index) in detail.reasons" :key="reason">
              <span class="num">0{{ index + 1 }}</span>
              <p>{{ reason }}</p>
            </li>
          </ul>
          <p v-else class="matchcard__empty">这份推荐暂时没有更多匹配说明，完成一次发质检测后会更具体。</p>
          <div class="matchcard__foot">
            <span>匹配分来自你的最新报告与问卷；本页商品为演示数据，排序不受商业因素影响。</span>
            <button type="button" @click="goAdvisor">还有疑问 <ArrowRight :size="13" :stroke-width="2.1" /></button>
          </div>
        </div>
      </section>

      <!-- 规格与信息 -->
      <section class="page-pad detail-block">
        <SectionHead eyebrow="Details" title="规格与信息" />
        <dl class="spec">
          <div class="spec__row">
            <dt>品牌</dt>
            <dd>{{ product.brand }} · {{ product.brandEn }}</dd>
          </div>
          <div class="spec__row">
            <dt>系列</dt>
            <dd>{{ product.series }}</dd>
          </div>
          <div class="spec__row">
            <dt>规格</dt>
            <dd>{{ product.capacity }}</dd>
          </div>
          <div class="spec__row">
            <dt>演示定价</dt>
            <dd class="num">
              ¥{{ product.price }}
              <span v-if="product.originalPrice" class="spec__original">划线价 ¥{{ product.originalPrice }}</span>
            </dd>
          </div>
          <div class="spec__row">
            <dt>演示编号</dt>
            <dd class="num">{{ product.id }}</dd>
          </div>
        </dl>
      </section>

      <!-- 配方表 -->
      <section class="page-pad detail-block">
        <SectionHead eyebrow="Formula" title="配方里有什么" sub="成分与作用均来自演示数据集，仅用于展示推荐逻辑，不代表真实产品标签。" />
        <div class="formula">
          <div v-for="(item, index) in product.ingredients" :key="item.name" class="formula__row">
            <span class="formula__idx num">0{{ index + 1 }}</span>
            <div class="formula__main">
              <div class="formula__name">
                <b>{{ item.name }}</b>
                <span v-if="item.inci">{{ item.inci }}</span>
              </div>
              <p>{{ item.benefit }}</p>
            </div>
            <span class="formula__mark"><Check :size="13" :stroke-width="2.4" /></span>
          </div>
        </div>
      </section>

      <!-- 注意事项 -->
      <section class="page-pad detail-block">
        <SectionHead eyebrow="Caution" title="注意事项" />
        <div class="caution">
          <TriangleAlert :size="16" :stroke-width="2" />
          <p>{{ product.caution }}</p>
        </div>
      </section>

      <!-- 使用仪式 -->
      <section class="page-pad detail-block">
        <SectionHead eyebrow="Ritual" title="这样用，刚刚好" />
        <ol class="ritual">
          <li v-for="(step, index) in product.usage" :key="step">
            <span class="ritual__num num">{{ String(index + 1).padStart(2, "0") }}</span>
            <p>{{ step }}</p>
          </li>
        </ol>
      </section>

      <!-- 评价 -->
      <section class="detail-block detail-block--flush">
        <div class="page-pad">
          <SectionHead eyebrow="Reviews" title="示例评价" sub="以下内容来自演示数据集，不是真实用户反馈。" />
        </div>
        <div class="reviews scroll-x">
          <article v-for="review in product.reviews" :key="review.id" class="review">
            <div class="review__stars" aria-label="5 星评价">
              <Star v-for="n in review.rating" :key="n" :size="12" :stroke-width="0" fill="currentColor" />
            </div>
            <p class="review__text">{{ review.content }}</p>
            <div class="review__foot">
              <span class="review__avatar">{{ review.author.slice(0, 1) }}</span>
              <div>
                <b>{{ review.author }}</b>
                <em>{{ review.persona }} · {{ review.date }}</em>
              </div>
            </div>
          </article>
        </div>
      </section>

      <!-- 相关推荐 -->
      <section v-if="detail.related.length" class="page-pad detail-block">
        <SectionHead eyebrow="You may also like" title="同货架的其它选择" />
        <div class="related">
          <button
            v-for="item in detail.related"
            :key="item.id"
            type="button"
            class="related__item"
            :data-id="item.id"
            @click="openRelated(item.id)"
          >
            <div class="related__visual"><ProductVisual :product="item" variant="mini" /></div>
            <div class="related__main">
              <span>{{ item.brand }}</span>
              <b>{{ item.name }}</b>
              <em class="num">¥{{ item.price }} · {{ item.capacity }}</em>
            </div>
            <ChevronRight :size="16" :stroke-width="2" class="related__chev" />
          </button>
        </div>
      </section>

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

      <!-- 底部操作条 -->
      <div class="buybar">
        <button type="button" class="buybar__fav icon-btn" :class="{ 'is-on': favorite }" :aria-label="favorite ? '取消收藏' : '收藏'" @click="toggleFavorite">
          <Heart :size="19" :stroke-width="2" :fill="favorite ? 'currentColor' : 'none'" />
        </button>
        <button type="button" class="buybar__ask" aria-label="问小蜜" @click="goAdvisor">
          <MessageCircle :size="19" :stroke-width="1.9" />
        </button>
        <button type="button" class="btn btn--primary buybar__cta" @click="openPurchaseNotice">
          <Info :size="16" :stroke-width="2.1" />
          了解购买说明
        </button>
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
          <p>
            这款商品来自发小蜜合成演示数据集：品牌、名称、价格与功效均为虚构，不是真实在售商品。
          </p>
          <p>
            当前页面没有购买链接，也不会生成购买口令，无法下单或跳转到官方旗舰店。
          </p>
          <p class="purchase-sheet__hint">
            接入真实商品后才会提供购买入口；在那之前，可以参考成分速查或问小蜜了解护理方向。
          </p>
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
  background: linear-gradient(100deg, #f2e7da 20%, #fbf4ea 40%, #f2e7da 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

.detail-hero {
  padding-top: 4px;
}

.detail-stage {
  position: relative;
  height: 330px;
  border-radius: 30px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.72);
  box-shadow: 0 30px 54px -34px rgba(120, 70, 36, 0.52);
  background: #f5e6d8;
}

.detail-match {
  position: absolute;
  left: 14px;
  top: 14px;
  z-index: 4;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(255, 252, 246, 0.9);
  border: 1px solid rgba(255, 255, 255, 0.8);
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-2);
  backdrop-filter: blur(10px);
  box-shadow: 0 8px 18px -12px rgba(80, 44, 20, 0.45);
}

.detail-match svg {
  color: var(--rose);
}

.detail-match b {
  font-size: 15px;
  color: var(--rose-deep);
  font-weight: 700;
}

.detail-top {
  position: absolute;
  right: 14px;
  top: 14px;
  z-index: 4;
  padding: 6px 11px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.82);
  color: #ffe9c4;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.08em;
  backdrop-filter: blur(8px);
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

.detail-block--flush {
  margin-top: 26px;
}

/* 匹配卡 */
.matchcard {
  padding: 17px 17px 14px;
  border-radius: 26px;
  color: #fff3e2;
  background:
    radial-gradient(80% 80% at 100% 0%, rgba(224, 146, 68, 0.34) 0%, rgba(224, 146, 68, 0) 62%),
    linear-gradient(155deg, #352016 0%, #2a1810 58%, #22130c 100%);
  box-shadow: 0 26px 46px -26px rgba(44, 26, 17, 0.66);
}

.matchcard__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.matchcard__who {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.matchcard__title {
  margin-top: 3px;
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  color: #fff6e8;
  line-height: 1.3;
}

.matchcard__score {
  display: flex;
  align-items: baseline;
  gap: 2px;
  color: #f6c96d;
  flex-shrink: 0;
}

.matchcard__score span {
  font-size: 30px;
  font-weight: 700;
  line-height: 1;
}

.matchcard__score em {
  font-style: normal;
  font-size: 10px;
  opacity: 0.66;
}

.matchcard__bar {
  height: 4px;
  margin-top: 13px;
  border-radius: 999px;
  background: rgba(255, 244, 228, 0.14);
  overflow: hidden;
}

.matchcard__bar i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #e56a72, #f4c166);
}

.matchcard__hits {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
}

.matchcard__hits-label {
  font-size: 9.5px;
  letter-spacing: 0.08em;
  color: rgba(255, 240, 222, 0.56);
}

.matchcard__hit {
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(255, 244, 228, 0.1);
  border: 1px solid rgba(246, 201, 109, 0.22);
  color: #f6d9a8;
  font-size: 10px;
  line-height: 1.4;
}

.matchcard__reasons {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: 14px;
}

.matchcard__reasons li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
}

.matchcard__reasons span {
  flex-shrink: 0;
  margin-top: 1px;
  font-size: 10px;
  font-style: italic;
  color: #f0b559;
  letter-spacing: 0.04em;
}

.matchcard__reasons p {
  font-size: 12.5px;
  line-height: 1.6;
  color: rgba(255, 242, 228, 0.9);
}

.matchcard__empty {
  margin-top: 14px;
  font-size: 12px;
  line-height: 1.6;
  color: rgba(255, 242, 228, 0.72);
}

.matchcard__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 244, 228, 0.12);
}

.matchcard__foot span {
  font-size: 9.5px;
  color: rgba(255, 240, 222, 0.52);
  line-height: 1.5;
}

.matchcard__foot button {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex-shrink: 0;
  font-size: 11.5px;
  font-weight: 600;
  color: #f6c96d;
  white-space: nowrap;
}

/* 规格 */
.spec {
  margin: 0;
  padding: 4px 16px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
}

.spec__row {
  display: flex;
  align-items: baseline;
  gap: 14px;
  padding: 11px 0;
}

.spec__row + .spec__row {
  border-top: 1px solid var(--line);
}

.spec__row dt {
  flex-shrink: 0;
  width: 62px;
  font-size: 11px;
  color: var(--muted);
  letter-spacing: 0.04em;
}

.spec__row dd {
  flex: 1;
  min-width: 0;
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-2);
  line-height: 1.6;
}

.spec__original {
  margin-left: 8px;
  font-size: 10.5px;
  color: var(--faint);
  text-decoration: line-through;
}

/* 配方表 */
.formula {
  padding: 2px 16px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
}

.formula__row {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 14px 0;
}

.formula__row + .formula__row {
  border-top: 1px solid var(--line);
}

.formula__idx {
  flex-shrink: 0;
  width: 22px;
  padding-top: 2px;
  font-size: 10.5px;
  font-style: italic;
  color: var(--honey-deep);
}

.formula__main {
  min-width: 0;
  flex: 1;
}

.formula__name {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 8px;
}

.formula__name b {
  font-family: var(--font-serif);
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.4;
}

.formula__name span {
  font-family: var(--font-num);
  font-size: 9.5px;
  letter-spacing: 0.04em;
  color: var(--faint);
}

.formula__main p {
  margin-top: 3px;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--muted);
}

.formula__mark {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  margin-top: 2px;
  border-radius: 50%;
  background: var(--sage-soft);
  color: var(--sage-deep);
  flex-shrink: 0;
}

.caution {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 13px 14px;
  border-radius: 18px;
  background: var(--honey-soft);
  border: 1px solid rgba(197, 140, 48, 0.18);
  color: #6f4a15;
}

.caution svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--honey-deep);
}

.caution p {
  font-size: 11.8px;
  line-height: 1.7;
}

/* 使用仪式 */
.ritual {
  margin: 0;
  padding: 4px 16px 6px;
  list-style: none;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
}

.ritual li {
  position: relative;
  display: flex;
  gap: 12px;
  padding: 14px 0;
}

.ritual li + li {
  border-top: 1px solid var(--line);
}

.ritual__num {
  flex-shrink: 0;
  padding-top: 1px;
  font-size: 13px;
  font-style: italic;
  font-weight: 700;
  color: var(--rose);
  letter-spacing: 0.02em;
}

.ritual p {
  flex: 1;
  min-width: 0;
  font-size: 12.8px;
  line-height: 1.7;
  color: var(--ink-2);
}

/* 评价 */
.reviews {
  padding: 2px 18px 8px;
}

.review {
  flex-shrink: 0;
  width: 252px;
  padding: 15px 15px 13px;
  border-radius: 22px;
  background: var(--surface);
  border: 1px solid var(--line);
  box-shadow: var(--shadow-1);
  scroll-snap-align: start;
  display: flex;
  flex-direction: column;
}

.review__stars {
  display: flex;
  gap: 2px;
  color: var(--honey);
}

.review__text {
  flex: 1;
  margin-top: 9px;
  font-size: 12.5px;
  line-height: 1.72;
  color: var(--ink-2);
  text-wrap: pretty;
}

.review__foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid var(--line);
}

.review__avatar {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--rose-soft);
  color: var(--rose-deep);
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
}

.review__foot b {
  display: block;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.3;
}

.review__foot em {
  display: block;
  font-style: normal;
  font-size: 9.5px;
  color: var(--muted);
  line-height: 1.4;
  margin-top: 1px;
}

/* 相关 */
.related {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.related__item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px;
  text-align: left;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 20px;
  box-shadow: var(--shadow-1);
  transition: transform 0.18s var(--ease);
}

.related__item:active {
  transform: scale(0.985);
}

.related__visual {
  width: 58px;
  height: 66px;
  border-radius: 13px;
  overflow: hidden;
  flex-shrink: 0;
}

.related__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.related__main span {
  font-size: 8.5px;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: var(--honey-deep);
}

.related__main b {
  font-family: var(--font-serif);
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.related__main em {
  font-style: normal;
  font-size: 11px;
  color: var(--muted);
}

.related__chev {
  color: var(--faint);
  flex-shrink: 0;
}

.disclosure {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 12px 13px;
  border-radius: 16px;
  background: rgba(247, 238, 227, 0.66);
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
}

.buybar__fav.is-on {
  color: var(--rose);
  background: var(--rose-soft);
  border-color: rgba(223, 91, 108, 0.3);
}

.buybar__cta {
  flex: 1;
  min-width: 0;
  min-height: 48px;
  padding: 0 16px;
  font-size: 13.5px;
  gap: 6px;
}
</style>
