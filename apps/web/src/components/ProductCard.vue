<script setup lang="ts">
import { Heart } from "lucide-vue-next";
import ProductVisual from "@/components/ProductVisual.vue";
import type { ProductWithFit } from "@/types";

const props = withDefaults(
  defineProps<{
    item: ProductWithFit;
    compact?: boolean;
    rank?: number | null;
  }>(),
  { compact: false, rank: null },
);

const emit = defineEmits<{
  (e: "open", id: string): void;
  (e: "toggle-favorite", id: string): void;
}>();

const ingredientTags = () => props.item.product.ingredients.slice(0, 2).map((item) => item.name);
</script>

<template>
  <article
    class="pcard"
    :class="{ 'pcard--compact': compact }"
    role="button"
    tabindex="0"
    :aria-label="`${item.product.brand} ${item.product.name}，匹配度 ${item.fitScore}%`"
    @click="emit('open', item.product.id)"
    @keydown.enter="emit('open', item.product.id)"
  >
    <div class="pcard__visual">
      <ProductVisual :product="item.product" :variant="compact ? 'mini' : 'card'" />
      <span class="pcard__fit"><b class="num">{{ item.fitScore }}</b>% 匹配</span>
      <span v-if="rank" class="pcard__rank num">0{{ rank }}</span>
    </div>

    <div class="pcard__body">
      <div class="pcard__top">
        <span class="pcard__brand">{{ item.product.brand }}</span>
        <button
          type="button"
          class="pcard__fav"
          :class="{ 'is-on': item.favorite }"
          :aria-label="item.favorite ? '取消收藏' : '收藏商品'"
          :aria-pressed="item.favorite"
          @click.stop="emit('toggle-favorite', item.product.id)"
        >
          <Heart :size="17" :stroke-width="2" :fill="item.favorite ? 'currentColor' : 'none'" />
        </button>
      </div>
      <h3 class="pcard__name">{{ item.product.name }}</h3>
      <p class="pcard__desc">{{ item.product.descriptor }}</p>
      <div class="pcard__tags">
        <span v-for="tag in ingredientTags()" :key="tag" class="tag">{{ tag }}</span>
      </div>
      <div class="pcard__foot">
        <div class="pcard__price">
          <span class="pcard__currency">¥</span>
          <span class="pcard__amount num">{{ item.product.price }}</span>
          <span class="pcard__unit">/ {{ item.product.capacity }}</span>
        </div>
        <span class="pcard__go" aria-hidden="true">查看</span>
      </div>
    </div>
  </article>
</template>

<style scoped>
.pcard {
  position: relative;
  display: grid;
  grid-template-columns: 112px minmax(0, 1fr);
  gap: 13px;
  padding: 11px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
  cursor: pointer;
  transition: transform 0.22s var(--ease), box-shadow 0.22s ease;
}

.pcard:active {
  transform: scale(0.985);
}

.pcard__visual {
  position: relative;
  width: 112px;
  height: 142px;
  border-radius: 18px;
  overflow: hidden;
}

.pcard__fit {
  position: absolute;
  left: 8px;
  bottom: 8px;
  z-index: 3;
  display: inline-flex;
  align-items: baseline;
  gap: 1px;
  padding: 4px 8px;
  border-radius: 999px;
  background: rgba(255, 251, 244, 0.92);
  color: var(--rose-deep);
  font-size: 9.5px;
  font-weight: 600;
  line-height: 1.2;
  white-space: nowrap;
  box-shadow: 0 4px 10px -6px rgba(80, 40, 20, 0.35);
  backdrop-filter: blur(6px);
}

.pcard__fit b {
  font-size: 12px;
  font-weight: 700;
}

.pcard__rank {
  position: absolute;
  top: 8px;
  left: 9px;
  z-index: 3;
  font-size: 12px;
  font-style: italic;
  color: rgba(255, 255, 255, 0.92);
  text-shadow: 0 1px 6px rgba(60, 30, 15, 0.4);
  letter-spacing: 0.02em;
}

.pcard__body {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 3px 2px 2px 0;
}

.pcard__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-height: 22px;
}

.pcard__brand {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--honey-deep);
}

.pcard__fav {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  margin: -4px -4px -4px 0;
  border-radius: 50%;
  color: var(--muted);
  flex-shrink: 0;
  transition: color 0.2s ease, background 0.2s ease, transform 0.2s var(--ease);
}

.pcard__fav:active {
  transform: scale(0.88);
}

.pcard__fav.is-on {
  color: var(--rose);
  background: var(--rose-soft);
}

.pcard__name {
  font-family: var(--font-serif);
  font-size: 16.5px;
  font-weight: 700;
  line-height: 1.38;
  color: var(--ink);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-wrap: balance;
}

.pcard__desc {
  margin-top: 3px;
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pcard__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 8px;
}

.pcard__tags .tag {
  height: 21px;
  padding: 0 7px;
  font-size: 9.5px;
  border-radius: 7px;
  background: var(--surface-2);
  color: var(--ink-3);
  border: 1px solid var(--line);
}

.pcard__foot {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-top: auto;
  padding-top: 7px;
}

.pcard__price {
  display: inline-flex;
  align-items: baseline;
  min-width: 0;
  color: var(--ink);
}

.pcard__currency {
  font-family: var(--font-num);
  font-size: 11px;
  font-weight: 700;
  margin-right: 1px;
}

.pcard__amount {
  font-size: 20px;
  font-weight: 700;
  line-height: 1;
}

.pcard__unit {
  margin-left: 4px;
  font-size: 9.5px;
  color: var(--muted);
  white-space: nowrap;
}

.pcard__go {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--rose-deep);
  white-space: nowrap;
  flex-shrink: 0;
}

/* 横向滚动卡片 */
.pcard--compact {
  display: flex;
  flex-direction: column;
  gap: 0;
  width: 196px;
  flex-shrink: 0;
  padding: 9px 9px 12px;
  border-radius: 24px;
  scroll-snap-align: start;
}

.pcard--compact .pcard__visual {
  width: 100%;
  height: 168px;
  border-radius: 18px;
}

.pcard--compact .pcard__body {
  padding: 10px 3px 0;
}

.pcard--compact .pcard__name {
  font-size: 15.5px;
  min-height: 43px;
  margin-top: 1px;
}

.pcard--compact .pcard__desc {
  margin-top: 1px;
}

.pcard--compact .pcard__tags {
  margin-top: 7px;
}

.pcard--compact .pcard__foot {
  padding-top: 9px;
}

.pcard--compact .pcard__amount {
  font-size: 18px;
}

@media (max-width: 359px) {
  .pcard {
    grid-template-columns: 100px minmax(0, 1fr);
  }

  .pcard__visual {
    width: 100px;
    height: 134px;
  }
}
</style>
