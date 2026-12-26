<script setup lang="ts">
import { ArrowRight } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";

withDefaults(
  defineProps<{
    fitScore: number;
    reasons: string[];
    matchedIngredients: { name: string; benefit: string; inci?: string }[];
  }>(),
  { reasons: () => [], matchedIngredients: () => [] },
);

const emit = defineEmits<{ (e: "ask"): void }>();
</script>

<template>
  <section class="pd-match page-pad">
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
          <span class="num">{{ fitScore }}</span>
          <em>/ 100</em>
        </div>
      </div>

      <div class="matchcard__bar">
        <i :style="{ width: `${fitScore}%` }"></i>
      </div>

      <div v-if="matchedIngredients.length" class="matchcard__hits">
        <span class="matchcard__hits-label">命中成分</span>
        <span v-for="item in matchedIngredients" :key="item.name" class="matchcard__hit">{{ item.name }}</span>
      </div>

      <ul v-if="reasons.length" class="matchcard__reasons">
        <li v-for="(reason, index) in reasons" :key="reason">
          <span class="num">0{{ index + 1 }}</span>
          <p>{{ reason }}</p>
        </li>
      </ul>
      <p v-else class="matchcard__empty">这份推荐暂时没有更多匹配说明，完成一次发质检测后会更具体。</p>

      <div class="matchcard__foot">
        <span>匹配分由规则推导，来自你的最新报告与问卷；本页商品为演示数据，排序不受商业因素影响。</span>
        <button type="button" @click="emit('ask')">
          还有疑问 <ArrowRight :size="13" :stroke-width="2.1" />
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.pd-match {
  margin-top: 26px;
}

.matchcard {
  padding: 17px 17px 14px;
  border-radius: 26px;
  color: var(--hb-accent-soft);
  background:
    radial-gradient(80% 80% at 100% 0%, rgba(224, 146, 68, 0.34) 0%, rgba(224, 146, 68, 0) 62%),
    var(--hb-ink-deep);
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
  color: var(--hb-accent-soft);
  line-height: 1.3;
}

.matchcard__score {
  display: flex;
  align-items: baseline;
  gap: 2px;
  color: var(--hb-accent);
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
  background: rgba(253, 238, 204, 0.16);
  overflow: hidden;
}

.matchcard__bar i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--hb-primary), var(--hb-accent));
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
  color: rgba(253, 238, 204, 0.6);
}

.matchcard__hit {
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(253, 238, 204, 0.1);
  border: 1px solid rgba(243, 184, 75, 0.22);
  color: var(--hb-accent-soft);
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
  color: var(--hb-accent);
  letter-spacing: 0.04em;
}

.matchcard__reasons p {
  font-size: 12.5px;
  line-height: 1.6;
  color: rgba(253, 238, 204, 0.92);
}

.matchcard__empty {
  margin-top: 14px;
  font-size: 12px;
  line-height: 1.6;
  color: rgba(253, 238, 204, 0.75);
}

.matchcard__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid rgba(253, 238, 204, 0.14);
}

.matchcard__foot span {
  font-size: 9.5px;
  color: rgba(253, 238, 204, 0.55);
  line-height: 1.5;
}

.matchcard__foot button {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex-shrink: 0;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--hb-accent);
  white-space: nowrap;
  background: none;
  border: none;
  padding: 0;
}
</style>
