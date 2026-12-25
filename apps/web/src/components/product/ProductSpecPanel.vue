<script setup lang="ts">
import { Check, TriangleAlert } from "lucide-vue-next";
import SectionHead from "@/components/SectionHead.vue";
import type { Product } from "@/types";

withDefaults(defineProps<{ product: Product }>(), {});
</script>

<template>
  <div>
    <!-- 规格 -->
    <section class="page-pad pd-block">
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

    <!-- 配方 -->
    <section class="page-pad pd-block">
      <SectionHead
        eyebrow="Formula"
        title="配方里有什么"
        sub="成分与作用均来自演示数据集，仅用于展示推荐逻辑，不代表真实产品标签。"
      />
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
    <section class="page-pad pd-block">
      <SectionHead eyebrow="Caution" title="注意事项" />
      <div class="caution">
        <TriangleAlert :size="16" :stroke-width="2" />
        <p>{{ product.caution }}</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.pd-block {
  margin-top: 26px;
}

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
  color: var(--honey-deep);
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
</style>
