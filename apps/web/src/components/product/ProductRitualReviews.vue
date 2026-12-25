<script setup lang="ts">
import { ChevronRight, Star } from "lucide-vue-next";
import ProductVisual from "@/components/ProductVisual.vue";
import SectionHead from "@/components/SectionHead.vue";
import type { Product } from "@/types";

withDefaults(
  defineProps<{
    usage: string[];
    reviews: Product["reviews"];
    related: Product[];
  }>(),
  { usage: () => [], reviews: () => [], related: () => [] },
);

const emit = defineEmits<{ (e: "open", id: string): void }>();
</script>

<template>
  <!-- 使用方法 -->
  <section class="page-pad pd-block">
    <SectionHead eyebrow="Ritual" title="这样用，刚刚好" />
    <ol class="ritual">
      <li v-for="(step, index) in usage" :key="step">
        <span class="ritual__num num">{{ String(index + 1).padStart(2, "0") }}</span>
        <p>{{ step }}</p>
      </li>
    </ol>
  </section>

  <!-- 示例评价 -->
  <section v-if="reviews.length" class="pd-block pd-block--flush">
    <div class="page-pad">
      <SectionHead eyebrow="Reviews" title="示例评价" sub="以下内容来自演示数据集，不是真实用户反馈。" />
    </div>
    <div class="reviews scroll-x">
      <article v-for="review in reviews" :key="review.id" class="review">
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

  <!-- 相关 -->
  <section v-if="related.length" class="page-pad pd-block">
    <SectionHead eyebrow="You may also like" title="同货架的其它选择" />
    <div class="related">
      <button
        v-for="item in related"
        :key="item.id"
        type="button"
        class="related__item"
        :data-id="item.id"
        @click="emit('open', item.id)"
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
</template>

<style scoped>
.pd-block {
  margin-top: 26px;
}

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
</style>
