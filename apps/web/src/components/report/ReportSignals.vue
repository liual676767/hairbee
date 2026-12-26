<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from "vue";
import type { AnalysisReport } from "@/types";
import { signals, local, still } from "./report";
import SectionTitle from "../atelier/SectionTitle.vue";
const props = defineProps<{ report: AnalysisReport }>();
const chart = ref<HTMLElement>();
let observer: IntersectionObserver | undefined;
onMounted(() => {
  if (!chart.value || still || !("IntersectionObserver" in window)) return;
  observer = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) {
      chart.value?.classList.add("visible");
      observer?.disconnect();
    }
  });
  observer.observe(chart.value.querySelector(".signal")!);
});
onBeforeUnmount(() => observer?.disconnect());
const open = ref(""),
  filter = ref("");
const rows = computed(() => signals(props.report));
const matches = computed(() =>
  props.report.recommendations.filter((x) =>
    x.product.tags.includes(
      rows.value.find((row) => row.key === filter.value)!.tag,
    ),
  ),
);
</script>
<template>
  <section ref="chart">
    <SectionTitle label="01　/　OBSERVATIONS">读懂五项洗护需求</SectionTitle>
    <p class="hint">
      从左至右，关注程度由低到高。点开每一行查看依据与护理方法。
    </p>
    <small
      >{{
        local
          ? "问卷回答经规则分为四档"
          : "云端报告由适配层换算为四档，缺项可能使用默认值，仅供参考"
      }}。照片可见特征未单独提供，干燥感与柔顺度暂无法判断。</small
    >
    <div
      v-for="(item, i) in rows"
      :key="item.key"
      class="line rise"
      :style="{ '--delay': i * 55 + 'ms' }"
    >
      <button
        class="signal"
        :aria-expanded="open === item.key"
        @click="
          open = open === item.key ? '' : item.key;
          filter = '';
        "
      >
        <span>{{ item.name }}</span>
        <svg viewBox="0 0 204 14" aria-hidden="true">
          <path
            v-for="n in 4"
            :key="n"
            :d="'M' + (3 + (n - 1) * 52) + ' 7h42'"
            stroke-linecap="round"
            stroke-width="5"
            :stroke="n <= item.rank + 1 ? 'var(--bee-gold)' : '#e6ded2'"
            pathLength="1"
            :style="{ animationDelay: (n + i) * 55 + 'ms' }"
          />
        </svg>
        <span>{{ item.level }}</span
        ><span>{{ open === item.key ? "−" : "＋" }}</span>
      </button>
      <div
        class="reveal"
        :class="{ unfold: open === item.key }"
        :inert="open !== item.key"
      >
        <div>
          <div class="note">
            <b>{{ item.name }} · {{ item.level }}</b>
            <p>
              {{
                item.raw
                  ? "问卷自述 · " + item.question + "：" + item.raw
                  : "未提供该项问卷原答"
              }}。{{
                local
                  ? "结合问卷多项回答按规则推导。"
                  : "依据云端报告的规则换算，无法核验原始测量。"
              }}
            </p>
            <p>可能相关的因素有{{ item.factors }}。{{ item.focus }}。</p>
            <p>洗护方向　{{ item.care }}。</p>
            <button class="link" @click="filter = filter ? '' : item.key">
              {{ filter ? "收起筛选" : "筛选相应产品" }}
              {{ filter ? "−" : "↓" }}
            </button>
            <div v-if="filter === item.key" aria-live="polite">
              <small
                >在本报告推荐中按方向筛选 · {{ matches.length }} 款{{
                  local ? "演示商品" : ""
                }}</small
              >
              <div v-for="{ product } in matches" :key="product.id">
                <RouterLink
                  class="link"
                  :to="'/product/' + encodeURIComponent(product.id)"
                  >{{ product.name }} ↗</RouterLink
                >
              </div>
              <RouterLink v-if="!matches.length" class="link" to="/products"
                >暂无匹配，浏览商品库 ↗</RouterLink
              >
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
<style scoped>
.hint {
  margin: 18px 0 4px;
}
.signal {
  display: grid;
  width: 100%;
  align-items: center;
  grid-template-columns: 1fr 2fr 1fr auto;
  gap: 16px;
  text-align: left;
  min-height: 44px;
}
.signal span:first-child {
  font: 20px var(--bee-display);
}
.signal span:nth-child(3) {
  text-align: right;
  color: var(--bee-bronze);
}
svg {
  width: 100%;
  max-height: 26px;
}
.reveal {
  display: grid;
  grid-template-rows: 0fr;
}
.reveal > div {
  overflow: hidden;
}
.unfold {
  grid-template-rows: 1fr;
}
.note {
  margin-top: 14px;
}
@media (prefers-reduced-motion: no-preference) and (update: fast) {
  .visible path {
    stroke-dasharray: 1;
    animation: draw 0.45s both;
  }
  .visible .reveal {
    transition: grid-template-rows 0.32s var(--bee-ease);
  }
  @keyframes draw {
    from {
      stroke-dashoffset: 1;
    }
    to {
      stroke-dashoffset: 0;
    }
  }
}
@media (max-width: 600px) {
  .signal {
    gap: 9px;
    grid-template-columns: 5em 1fr 4em auto;
    font-size: 14px;
  }
  .signal span:first-child {
    font-size: 17px;
  }
}
</style>
