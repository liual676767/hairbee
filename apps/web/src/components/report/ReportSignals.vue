<script setup lang="ts">
/**
 * 五项信号
 *
 * 从 ReportView.vue 抽出。信号分值为规则推导的相对值，
 * 因此区块标题下方与数值旁都要能看出「不是医学指标」。
 */
import { computed } from "vue";
import SectionHead from "@/components/SectionHead.vue";
import type { IssueScore } from "@/types";

const props = defineProps<{ issues: IssueScore[] }>();

const topIssue = computed(() => [...props.issues].sort((a, b) => b.score - a.score)[0] ?? null);

const issueTone = (score: number) => (score >= 58 ? "high" : score >= 35 ? "mid" : "low");
</script>

<template>
  <section class="page-pad report-block">
    <SectionHead
      eyebrow="Five Signals"
      title="头皮的五个信号"
      :sub="topIssue ? `当前最值得留意的是「${topIssue.label} · ${topIssue.level}」（规则推导的相对值）` : ''"
    />

    <div class="signals">
      <div v-for="issue in issues" :key="issue.key" class="signal" :class="{ 'is-top': issue.key === topIssue?.key }">
        <div class="signal__row">
          <div class="signal__name">
            <b>{{ issue.label }}</b>
            <span class="signal__level" :class="`signal__level--${issueTone(issue.score)}`">{{ issue.level }}</span>
            <em v-if="issue.key === topIssue?.key">重点留意</em>
          </div>
          <span class="signal__score num">{{ issue.score }}</span>
        </div>
        <div class="signal__bar">
          <i :style="{ width: `${Math.max(8, issue.score)}%` }"></i>
        </div>
        <p v-if="issue.key === topIssue?.key" class="signal__summary">{{ issue.summary }}</p>
      </div>
    </div>

    <p class="signals__note">
      五项信号来自问卷选项与照片可观察特征的规则映射，是相对强弱而非医学指标；同一份数据在不同问卷版本下不可直接对比。
    </p>
  </section>
</template>

<style scoped>
.report-block {
  margin-top: 22px;
}

.signals {
  padding: 5px 15px 4px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--hb-radius-lg);
  box-shadow: var(--shadow-1);
}

.signal {
  padding: 11px 0 12px;
}

.signal + .signal {
  border-top: 1px solid var(--line);
}

.signal__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.signal__name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px 6px;
  min-width: 0;
}

.signal__name b {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
}

.signal__level {
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 9.5px;
  font-weight: 600;
  line-height: 1.5;
  white-space: nowrap;
  background: var(--hb-neutral-soft);
  color: var(--ink-3);
}

.signal__level--high {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.signal__level--mid {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.signal__level--low {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.signal__name em {
  font-style: normal;
  padding: 2px 6px;
  border-radius: 6px;
  background: var(--rose);
  color: var(--hb-bg);
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.signal__score {
  font-size: 17px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1;
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
}

.signal__bar {
  height: 4px;
  margin-top: 8px;
  border-radius: 999px;
  background: var(--line-strong);
  overflow: hidden;
}

.signal__bar i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--hb-primary), var(--hb-secondary), var(--hb-accent));
}

.signal.is-top .signal__bar i {
  background: linear-gradient(90deg, var(--hb-primary-dark), var(--hb-secondary));
}

.signal__summary {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 11px;
  background: var(--rose-tint);
  font-size: 11px;
  line-height: 1.6;
  color: var(--ink-3);
  text-wrap: pretty;
}

.signals__note {
  margin-top: 9px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--faint);
}
</style>
