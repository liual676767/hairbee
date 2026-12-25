<script setup lang="ts">
/**
 * 报告封面主卡
 *
 * 从 ReportView.vue 抽出。承载「视觉重心」：日期 + 画像标题 + 环形评分。
 * 契约 §5：评分为规则推导 → 环下必须有「规则推导」caption，避免被误读为模型置信度。
 */
import { computed } from "vue";
import { BadgeCheck, Camera } from "lucide-vue-next";
import ScoreRing from "@/components/ScoreRing.vue";
import type { AnalysisReport } from "@/types";

const props = defineProps<{
  report: AnalysisReport;
  /** 照片 + 问卷 / 问卷为主 */
  qualityLabel: string;
  /** 是否是刚生成的报告 */
  fresh?: boolean;
}>();

const shortDate = computed(() => {
  const d = new Date(props.report.createdAt);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}`;
});
</script>

<template>
  <section class="page-pad report-hero">
    <div class="hero-card">
      <svg class="hero-card__comb" viewBox="0 0 220 220" fill="none" aria-hidden="true">
        <path d="M110 10 L154 35 V85 L110 110 L66 85 V35 Z" stroke="currentColor" stroke-width="1" />
        <path d="M172 48 L216 73 V123 L172 148 L128 123 V73 Z" transform="translate(-10 24)" stroke="currentColor" stroke-width="1" />
        <path d="M48 120 L92 145 V195 L48 220 L4 195 V145 Z" transform="translate(8 18)" stroke="currentColor" stroke-width="1" />
      </svg>

      <div class="hero-card__top">
        <div class="hero-card__headline">
          <span class="eyebrow eyebrow--light">{{ shortDate }} · 发质诊断</span>
          <h1 class="hero-card__title display">
            {{ report.profile.shortName }}<br />
            <em>兼顾{{ report.secondaryProfile.shortName }}</em>
          </h1>
        </div>
        <ScoreRing
          :score="report.score"
          :size="110"
          :stroke="8"
          tone="cream"
          track="rgba(255,255,255,0.2)"
          :duration="1100"
          caption="规则推导"
        >
          <template #default="{ display }">
            <span class="hero-card__score num">{{ display }}</span>
            <em class="hero-card__score-label">综合状态</em>
          </template>
        </ScoreRing>
      </div>

      <p class="hero-card__desc">{{ report.profile.description }}</p>

      <div class="hero-card__meta">
        <span :title="'置信度反映信息完整度，由规则推导，不是模型置信度'">
          <BadgeCheck :size="13" :stroke-width="2" /> 置信度 {{ report.confidence }}% · 规则推导
        </span>
        <span><Camera :size="13" :stroke-width="2" /> {{ qualityLabel }}</span>
      </div>

      <div v-if="fresh" class="hero-card__fresh"><i></i> 刚刚生成 · 已存入历史报告（演示数据）</div>
    </div>
  </section>
</template>

<style scoped>
.report-hero {
  padding-top: 4px;
}

.hero-card {
  position: relative;
  padding: 19px 18px 15px;
  border-radius: 30px;
  overflow: hidden;
  color: var(--hb-bg);
  background:
    radial-gradient(85% 70% at 100% 0%, rgba(243, 184, 75, 0.5) 0%, rgba(243, 184, 75, 0) 60%),
    linear-gradient(148deg, var(--hb-primary-dark) 0%, var(--hb-primary) 42%, var(--hb-secondary) 100%);
  box-shadow: 0 28px 52px -28px rgba(200, 66, 98, 0.5);
}

.hero-card__comb {
  position: absolute;
  top: -34px;
  right: -40px;
  width: 220px;
  height: 220px;
  color: rgba(255, 255, 255, 0.18);
  pointer-events: none;
}

.hero-card__top {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.hero-card__headline {
  min-width: 0;
}

.hero-card__title {
  margin-top: 9px;
  color: var(--hb-bg);
  font-size: clamp(23px, 6.6vw, 28px);
  line-height: 1.32;
}

.hero-card__title em {
  font-style: normal;
  font-weight: 500;
  font-size: 0.82em;
  color: rgba(255, 247, 236, 0.88);
}

.hero-card__score {
  display: block;
  font-size: 34px;
  font-weight: 700;
  line-height: 1;
  color: var(--hb-bg);
}

.hero-card__score-label {
  display: block;
  margin-top: 4px;
  font-style: normal;
  font-family: var(--font-sans);
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.14em;
  color: rgba(255, 247, 236, 0.78);
}

.hero-card__desc {
  position: relative;
  margin-top: 11px;
  font-size: 11.8px;
  line-height: 1.68;
  color: rgba(255, 247, 236, 0.84);
  text-wrap: pretty;
}

.hero-card__meta {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.hero-card__meta span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 9px;
  border-radius: 999px;
  background: rgba(255, 250, 242, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.16);
  font-size: 9.8px;
  font-weight: 500;
  color: rgba(255, 248, 238, 0.94);
  white-space: nowrap;
}

.hero-card__fresh {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 10px;
  font-size: 10px;
  color: var(--hb-accent-soft);
}

.hero-card__fresh i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--hb-accent-soft);
}

@media (max-width: 360px) {
  .hero-card {
    padding: 17px 15px 13px;
  }

  .hero-card__title {
    font-size: 22px;
  }
}
</style>
