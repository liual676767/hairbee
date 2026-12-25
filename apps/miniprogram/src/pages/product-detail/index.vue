<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SectionHead from "@/components/SectionHead.vue";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import type { ProductDetailResult } from "@/services/types";

const route = useRoute();
const router = useRouter();
const detail = ref<ProductDetailResult | null>(null);
const loading = ref(true);
const error = ref("");

const product = computed(() => detail.value?.product ?? null);
const favorite = computed(() => (product.value ? store.favorites.includes(product.value.id) : false));

const load = async () => {
  loading.value = true;
  error.value = "";
  try {
    detail.value = await api.getProduct(String(route.params.id));
  } catch (err) {
    error.value = err instanceof Error ? err.message : "商品加载失败";
  } finally {
    loading.value = false;
  }
};

onMounted(load);

const toggleFavorite = async () => {
  if (!product.value) return;
  try {
    const result = await api.toggleFavorite(product.value.id);
    store.favorites = result.favorites;
    toast(result.favorite ? "已收藏，可在个人中心查看" : "已取消收藏", "success");
  } catch (err) {
    toast(err instanceof Error ? err.message : "收藏失败，请稍后再试", "warn");
  }
};

const share = async () => {
  try {
    await uni.setClipboardData({ data: "发小蜜 HairBee 演示版" });
    toast("商品链接已复制", "success");
  } catch {
    toast("长按地址栏可复制当前链接");
  }
};

const buy = () => {
  if (!product.value) return;
  toast(`已复制「${product.value.shortName}」购买口令，前往官方旗舰店`, "success", 2600);
};

const goAdvisor = () => router.push("/advisor");
const openRelated = (id: string) => router.push(`/product/${id}`);
</script>

<template>
  <view class="page detail">
    <PageHeader title="商品详情" eyebrow="Product Ritual" fallback="/products">
      <template #right>
        <view class="icon-btn" @tap="share">
          <HbIcon name="share2" :size="17"   />
        </view>
      </template>
    </PageHeader>

    <view v-if="loading" class="detail-state page-pad">
      <view class="detail-skeleton"></view>
      <view>正在翻开这瓶的配方档案…</view>
    </view>

    <view v-else-if="error || !detail || !product" class="detail-state page-pad">
      <BeeAvatar :size="70" ring />
      <view class="display">这瓶暂时找不到</view>
      <view>{{ error || "商品可能已下架，去看看其它匹配款吧。" }}</view>
      <view class="btn btn--primary btn--sm" @tap="router.replace('/products')">回到精选货架</view>
    </view>

    <template v-else>
      <!-- 主视觉 -->
      <view class="detail-hero page-pad">
        <view class="detail-stage">
          <ProductVisual :product="product" variant="hero" />
          <text class="detail-match">
            <HbIcon name="sparkles" :size="12"   />
            匹配度 <text class="num">{{ detail.fitScore }}%</text>
          </text>
          <text v-if="detail.inTopThree" class="detail-top">小蜜推荐</text>
        </view>
      </view>

      <!-- 标题与价格 -->
      <view class="detail-intro page-pad">
        <view class="detail-brandrow">
          <text class="detail-brand">{{ product.brandEn }}</text>
          <text class="detail-series">{{ product.series }}</text>
        </view>
        <view class="detail-name display">{{ product.name }}</view>
        <view class="detail-desc">{{ product.descriptor }}</view>
        <view class="detail-pricerow">
          <view class="detail-price">
            <text class="detail-currency">¥</text>
            <text class="detail-amount num">{{ product.price }}</text>
            <text v-if="product.originalPrice" class="detail-original num">¥{{ product.originalPrice }}</text>
            <text class="detail-cap">{{ product.capacity }}</text>
          </view>
          <view
            class="detail-fav"
            :class="{ 'is-on': favorite }"
            @tap="toggleFavorite"
          >
            <HbIcon name="heart" :size="17" :filled="favorite "  />
            {{ favorite ? "已收藏" : "收藏" }}
          </view>
        </view>
        <view class="detail-tags">
          <text v-for="tag in product.tags" :key="tag" class="tag tag--rose">{{ tag.replace("oil_control", "控油净澈").replace("sensitive_care", "舒缓敏感").replace("anti_dandruff", "净屑调理").replace("repair_damaged", "修护强韧").replace("volume_balance", "蓬松轻盈") }}</text>
          <text v-if="product.commercial" class="tag tag--line">含合作推广</text>
        </view>
      </view>

      <!-- 小蜜匹配解读 -->
      <view class="page-pad detail-block">
        <view class="matchcard">
          <view class="matchcard__head">
            <view class="matchcard__who">
              <BeeAvatar :size="38" ring />
              <view>
                <text class="eyebrow eyebrow--light">Why it fits</text>
                <view class="matchcard__title">为什么它适合你</view>
              </view>
            </view>
            <view class="matchcard__score">
              <text class="num">{{ detail.fitScore }}</text>
              <text>/ 100</text>
            </view>
          </view>
          <view class="matchcard__bar">
            <text :style="{ width: `${detail.fitScore}%` }"></text>
          </view>
          <view class="matchcard__reasons">
            <view v-for="(reason, index) in detail.reasons" :key="reason">
              <text class="num">0{{ index + 1 }}</text>
              <view>{{ reason }}</view>
            </view>
          </view>
          <view class="matchcard__foot">
            <text>匹配分来自你的最新报告与问卷，不含广告加价。</text>
            <view @tap="goAdvisor">还有疑问 <HbIcon name="arrow-right" :size="13"   /></view>
          </view>
        </view>
      </view>

      <!-- 配方表 -->
      <view class="page-pad detail-block">
        <SectionHead eyebrow="Formula" title="这瓶里有什么" sub="只列出与你护理相关的关键成分，完整成分表以包装为准。" />
        <view class="formula">
          <view v-for="(item, index) in product.ingredients" :key="item.name" class="formula__row">
            <text class="formula__idx num">0{{ index + 1 }}</text>
            <view class="formula__main">
              <view class="formula__name">
                <text>{{ item.name }}</text>
                <text v-if="item.inci">{{ item.inci }}</text>
              </view>
              <view>{{ item.benefit }}</view>
            </view>
            <text class="formula__mark"><HbIcon name="check" :size="13"   /></text>
          </view>
        </view>
        <view class="caution">
          <HbIcon name="triangle-alert" :size="16"   />
          <view><text>小蜜提醒：</text>{{ product.caution }}</view>
        </view>
      </view>

      <!-- 使用仪式 -->
      <view class="page-pad detail-block">
        <SectionHead eyebrow="Ritual" title="这样用，刚刚好" />
        <view class="ritual">
          <view v-for="(step, index) in product.usage" :key="step">
            <text class="ritual__num num">{{ String(index + 1).padStart(2, "0") }}</text>
            <view>
              <text>{{ ["预洗与乳化", "头皮清洁", "发尾护理"][index] ?? "日常护理" }}</text>
              <view>{{ step }}</view>
            </view>
          </view>
        </view>
      </view>

      <!-- 真实反馈 -->
      <view class="detail-block detail-block--flush">
        <view class="page-pad">
          <SectionHead eyebrow="Reviews" title="用过的人怎么说" sub="来自已完成发质检测用户的真实使用反馈（节选）" />
        </view>
        <view class="reviews scroll-x">
          <view v-for="review in product.reviews" :key="review.id" class="review">
            <view class="review__stars">
              <HbIcon name="star" v-for="n in review.rating" :key="n" :size="12" :filled="true"  />
            </view>
            <view class="review__text">{{ review.content }}</view>
            <view class="review__foot">
              <text class="review__avatar">{{ review.author.slice(0, 1) }}</text>
              <view>
                <text>{{ review.author }}</text>
                <text>{{ review.persona }} · {{ review.date }}</text>
              </view>
            </view>
          </view>
        </view>
      </view>

      <!-- 相关推荐 -->
      <view v-if="detail.related.length" class="page-pad detail-block">
        <SectionHead eyebrow="You may also like" title="同货架的其它选择" />
        <view class="related">
          <view v-for="item in detail.related" :key="item.id" class="related__item" @tap="openRelated(item.id)">
            <view class="related__visual"><ProductVisual :product="item" variant="mini" /></view>
            <view class="related__main">
              <text>{{ item.brand }}</text>
              <text>{{ item.name }}</text>
              <text class="num">¥{{ item.price }} · {{ item.capacity }}</text>
            </view>
            <HbIcon name="chevron-right" :size="16"  class="related__chev"  />
          </view>
        </view>
      </view>

      <!-- 披露 -->
      <view class="page-pad detail-block">
        <view class="disclosure">
          <HbIcon name="shield-check" :size="15"   />
          <view>
            {{ product.commercial ? "本页含合作推广链接，购买后小蜜可能获得佣金；匹配分与排序仅由你的发质报告决定，不受佣金影响。" : "本页为商品信息展示，未包含合作推广链接；匹配分与排序仅由你的发质报告决定。" }}
            价格与库存请以官方渠道为准。
          </view>
        </view>
      </view>

      <view class="detail-spacer"></view>

      <!-- 底部操作条 -->
      <view class="buybar">
        <view class="buybar__fav icon-btn" :class="{ 'is-on': favorite }" @tap="toggleFavorite">
          <HbIcon name="heart" :size="19" :filled="favorite "  />
        </view>
        <view class="buybar__ask" @tap="goAdvisor">
          <HbIcon name="message-circle" :size="19"   />
        </view>
        <view class="btn btn--primary buybar__cta" @tap="buy">
          <HbIcon name="shopping-bag" :size="16"   />
          去官方旗舰店
          <text class="num">¥{{ product.price }}</text>
        </view>
      </view>
    </template>
  </view>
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

}

.detail-intro {
  padding-top: 18px;
}

.detail-brandrow {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--honey-deep);
  text-transform: uppercase;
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
  font-size: 30px;
  line-height: 1.32;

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

.detail-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.detail-block {
  margin-top: 26px;
}

.detail-block--flush {
  margin-top: 26px;
}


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
  margin-top: 10px;
  padding: 11px 13px;
  border-radius: 16px;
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
  font-size: 11.5px;
  line-height: 1.65;
}

.caution b {
  font-weight: 700;
}


.ritual {
  padding: 4px 16px 6px;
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

.ritual b {
  display: block;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.4;
}

.ritual p {
  margin-top: 3px;
  font-size: 11.8px;
  line-height: 1.65;
  color: var(--muted);
}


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

.detail-spacer {
  height: 12px;
}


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

.buybar__cta span {
  font-size: 15px;
  font-weight: 700;
  margin-left: 2px;
}
</style>

