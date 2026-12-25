<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowRight,
  CalendarDays,
  ChevronRight,
  RefreshCw,
  Sparkles,
  TrendingUp,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import { api } from "@/services";
import { setActiveReport } from "@/store";
import { toast } from "@/composables/useToast";
import type { HairProfileId, ReportListItem } from "@/types";

const router = useRouter();
const items = ref<ReportListItem[]>([]);
const stats = ref({ count: 0, average: 0, latestConfidence: 0, delta: 0 });
const loading = ref(true);
const filter = ref<"all" | HairProfileId>("all");
/** 时间筛选：全部 / 最近 30 天 / 更早 */
const range = ref<"all" | "recent" | "earlier">("all");

const filters: Array<{ id: "all" | HairProfileId; label: string }> = [
  { id: "all", label: "全部" },
  { id: "oil_control", label: "控油" },
  { id: "anti_dandruff", label: "净屑" },
  { id: "sensitive_care", label: "舒缓" },
  { id: "repair_damaged", label: "修护" },
  { id: "volume_balance", label: "蓬松" },
];

onMounted(async () => {
  const result = await api.listReports();
  items.value = result.items;
  stats.value = result.stats;
  loading.value = false;
});

const DAY_MS = 86400000;
const daysAgo = (iso: string) => {
  const date = new Date(iso);
  const now = new Date();
  return Math.floor(
    (new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() -
      new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()) /
      DAY_MS,
  );
};

const inRange = (iso: string) => {
  if (range.value === "all") return true;
  const diff = daysAgo(iso);
  return range.value === "recent" ? diff <= 30 : diff > 30;
};

const filtered = computed(() =>
  items.value.filter((item) => (filter.value === "all" || item.profileId === filter.value) && inRange(item.createdAt)),
);

const rangeCounts = computed(() => ({
  all: items.value.length,
  recent: items.value.filter((i) => daysAgo(i.createdAt) <= 30).length,
  earlier: items.value.filter((i) => daysAgo(i.createdAt) > 30).length,
}));

/** 时间分组：本月 / 更早（与发质方向筛选正交） */
const grouped = computed(() => {
  const buckets: Array<{ key: "month" | "earlier"; title: string; desc: string; items: ReportListItem[] }> = [
    { key: "month", title: "本月", desc: "最近 30 天内", items: [] },
    { key: "earlier", title: "更早", desc: "30 天以前", items: [] },
  ];
  filtered.value.forEach((item) => {
    const bucket = daysAgo(item.createdAt) <= 30 ? buckets[0] : buckets[1];
    bucket.items.push(item);
  });
  return buckets.filter((b) => b.items.length > 0);
});

/** 图表使用完整历史（时间正序） */
const chart = computed(() => {
  const ordered = [...items.value].sort((a, b) => a.createdAt.localeCompare(b.createdAt));
  if (ordered.length === 0) return null;
  const left = 26;
  const right = 294;
  const top = 26;
  const bottom = 118;
  const scores = ordered.map((item) => item.score);
  const minScore = Math.max(40, Math.min(...scores) - 8);
  const maxScore = Math.min(100, Math.max(...scores) + 8);
  const span = Math.max(10, maxScore - minScore);
  const step = ordered.length > 1 ? (right - left) / (ordered.length - 1) : 0;
  const points = ordered.map((item, index) => {
    const x = ordered.length > 1 ? left + step * index : (left + right) / 2;
    const y = bottom - ((item.score - minScore) / span) * (bottom - top);
    const date = new Date(item.createdAt);
    return {
      x: Number(x.toFixed(1)),
      y: Number(y.toFixed(1)),
      score: item.score,
      label: `${date.getMonth() + 1}.${date.getDate()}`,
      id: item.id,
    };
  });
  let line = `M ${points[0].x} ${points[0].y}`;
  for (let i = 1; i < points.length; i += 1) {
    const prev = points[i - 1];
    const curr = points[i];
    const midX = Number(((prev.x + curr.x) / 2).toFixed(1));
    line += ` C ${midX} ${prev.y}, ${midX} ${curr.y}, ${curr.x} ${curr.y}`;
  }
  const area = `${line} L ${points[points.length - 1].x} ${bottom + 8} L ${points[0].x} ${bottom + 8} Z`;
  const grid = [0.18, 0.5, 0.82].map((ratio) => Number((top + (bottom - top) * ratio).toFixed(1)));
  return { points, line, area, grid, last: points[points.length - 1], ordered };
});

const lastPoint = computed(() => chart.value?.last ?? null);

const daysSinceLatest = computed(() => {
  if (!items.value.length) return 0;
  const latest = new Date(items.value[0].createdAt);
  const now = new Date();
  const diff = Math.floor((new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() - new Date(latest.getFullYear(), latest.getMonth(), latest.getDate()).getTime()) / 86400000);
  return Math.max(diff, 0);
});

const dateParts = (iso: string) => {
  const d = new Date(iso);
  return {
    day: String(d.getDate()).padStart(2, "0"),
    month: `${d.getMonth() + 1} 月`,
    full: `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, "0")}.${String(d.getDate()).padStart(2, "0")}`,
    isToday: d.toDateString() === new Date().toDateString(),
  };
};

const openReport = (id: string) => {
  setActiveReport(id);
  router.push("/report");
};

const goDetect = () => router.push("/detect/photo");

const shareTrend = async () => {
  const text = `我的发小蜜头皮趋势：共 ${stats.value.count} 次检测，平均 ${stats.value.average} 分，较首次 ${stats.value.delta >= 0 ? "+" : ""}${stats.value.delta} 分。`;
  try {
    await navigator.clipboard.writeText(text);
    toast("趋势摘要已复制，可以分享给好友", "success");
  } catch {
    toast("长按页面即可截图分享");
  }
};
</script>

<template>
  <div class="page history">
    <PageHeader title="历史报告" eyebrow="Your Scalp Journal" fallback="/profile">
      <template #right>
        <button type="button" class="icon-btn" aria-label="分享趋势" @click="shareTrend">
          <CalendarDays :size="17" :stroke-width="1.9" />
        </button>
      </template>
    </PageHeader>

    <header class="history-intro page-pad">
      <span class="eyebrow">Every check-in counts</span>
      <h1 class="display">每一次检测，<br />都算数。</h1>
      <p>看趋势，比盯着单次分数更有意义。建议在相似的光线、洗后时长与状态下复测。</p>
    </header>

    <div v-if="loading" class="history-skeleton page-pad">
      <div class="history-skeleton__chart"></div>
      <div class="history-skeleton__row"></div>
    </div>

    <template v-else>
      <!-- 趋势图 -->
      <section class="page-pad">
        <div class="trend">
          <div class="trend__head">
            <div>
              <span class="eyebrow">Overall Trend</span>
              <h2 class="trend__title display">综合状态趋势</h2>
            </div>
            <div v-if="stats.delta !== 0" class="trend__delta" :class="{ 'is-down': stats.delta < 0 }">
              <TrendingUp :size="13" :stroke-width="2.2" />
              <span class="num">{{ stats.delta > 0 ? "+" : "" }}{{ stats.delta }}</span>
              <em>较首次</em>
            </div>
          </div>

          <div v-if="chart" class="trend__chart">
            <svg viewBox="0 0 320 150" role="img" aria-label="历次综合状态趋势图">
              <defs>
                <linearGradient id="trend-line" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stop-color="#e8b05c" />
                  <stop offset="55%" stop-color="#e26f68" />
                  <stop offset="100%" stop-color="#d9556a" />
                </linearGradient>
                <linearGradient id="trend-area" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#e96c6c" stop-opacity="0.24" />
                  <stop offset="70%" stop-color="#f0a56a" stop-opacity="0.06" />
                  <stop offset="100%" stop-color="#f0a56a" stop-opacity="0" />
                </linearGradient>
              </defs>

              <line v-for="y in chart.grid" :key="y" x1="18" :y1="y" x2="302" :y2="y" stroke="rgba(70,42,24,0.09)" stroke-width="1" stroke-dasharray="2 5" />
              <line x1="18" y1="126" x2="302" y2="126" stroke="rgba(70,42,24,0.12)" stroke-width="1" />

              <path :d="chart.area" fill="url(#trend-area)" />
              <path :d="chart.line" fill="none" stroke="url(#trend-line)" stroke-width="2.6" stroke-linecap="round" />

              <g v-for="(point, index) in chart.points" :key="point.id">
                <circle v-if="index === chart.points.length - 1" :cx="point.x" :cy="point.y" r="9" fill="#df5b6c" opacity="0.16" />
                <circle :cx="point.x" :cy="point.y" :r="index === chart.points.length - 1 ? 4.6 : 3.6" fill="#fffaf2" stroke="#d9556a" stroke-width="2.2" />
                <text
                  v-if="index === chart.points.length - 1"
                  :x="Math.min(point.x, 286)"
                  :y="Math.max(point.y - 26, 14)"
                  class="trend__score"
                  text-anchor="middle"
                >{{ point.score }}</text>
                <text :x="point.x" y="142" class="trend__x" text-anchor="middle">{{ point.label }}</text>
              </g>
            </svg>
            <div class="trend__legend">
              <span><i></i>综合状态（0–100）</span>
              <span>共 {{ stats.count }} 次记录</span>
            </div>
          </div>
          <div v-else class="trend__empty">还没有趋势数据，完成第一次检测后就会出现在这里。</div>
        </div>
      </section>

      <!-- 统计 -->
      <section class="page-pad history-sec">
        <div class="stats">
          <div class="stat">
            <span>检测次数</span>
            <b class="num">{{ stats.count }}</b>
            <em>次</em>
          </div>
          <div class="stat">
            <span>平均综合分</span>
            <b class="num">{{ stats.average }}</b>
            <em>分</em>
          </div>
          <div class="stat">
            <span>最近置信度</span>
            <b class="num">{{ stats.latestConfidence }}</b>
            <em>%</em>
          </div>
        </div>
      </section>

      <!-- 报告列表 -->
      <section class="history-sec">
        <div class="page-pad">
          <div class="sechead">
            <div>
              <span class="eyebrow">All Reports</span>
              <h2 class="display">历次报告</h2>
            </div>
            <span class="sechead__count num">{{ filtered.length }} 份</span>
          </div>
        </div>

        <!-- 发质方向筛选 -->
        <div class="history-filters scroll-x">
          <button
            v-for="item in filters"
            :key="item.id"
            type="button"
            class="chip"
            :class="{ 'is-active': filter === item.id }"
            @click="filter = item.id"
          >
            {{ item.label }}
          </button>
        </div>

        <!-- 时间筛选 -->
        <div class="range-filters page-pad">
          <button type="button" class="range-chip" :class="{ 'is-active': range === 'all' }" @click="range = 'all'">
            全部时间 <i class="num">{{ rangeCounts.all }}</i>
          </button>
          <button type="button" class="range-chip" :class="{ 'is-active': range === 'recent' }" @click="range = 'recent'">
            近 30 天 <i class="num">{{ rangeCounts.recent }}</i>
          </button>
          <button type="button" class="range-chip" :class="{ 'is-active': range === 'earlier' }" @click="range = 'earlier'">
            更早 <i class="num">{{ rangeCounts.earlier }}</i>
          </button>
        </div>

        <div class="page-pad history-list" aria-live="polite">
          <template v-if="grouped.length">
            <section v-for="group in grouped" :key="group.key" class="hgroup">
              <header class="hgroup__head">
                <h3 class="hgroup__title">{{ group.title }}</h3>
                <span class="hgroup__meta">{{ group.items.length }} 份 · {{ group.desc }}</span>
              </header>

              <TransitionGroup name="hlist">
                <button
                  v-for="item in group.items"
                  :key="item.id"
                  type="button"
                  class="hcard"
                  @click="openReport(item.id)"
                >
                  <div class="hcard__date">
                    <b class="num">{{ dateParts(item.createdAt).day }}</b>
                    <span>{{ dateParts(item.createdAt).month }}</span>
                    <em v-if="dateParts(item.createdAt).isToday">今天</em>
                    <em v-else>{{ dateParts(item.createdAt).full.slice(0, 4) }}</em>
                  </div>
                  <div class="hcard__main">
                    <div class="hcard__top">
                      <h3 class="hcard__title">{{ item.profileName }} <span>兼顾{{ item.secondaryName }}</span></h3>
                      <span v-if="item.id === items[0]?.id && filter === 'all' && range === 'all'" class="hcard__latest">最新</span>
                    </div>
                    <div class="hcard__chips">
                      <span class="tag tag--rose">{{ item.primaryIssue }} {{ item.primaryIssueLevel }}</span>
                      <span class="tag">置信度 {{ item.confidence }}% · 规则推导</span>
                    </div>
                    <div class="hcard__foot">
                      <span class="hcard__bar"><i :style="{ width: `${item.score}%` }"></i></span>
                      <span class="hcard__view">查看报告 <ChevronRight :size="13" :stroke-width="2.2" /></span>
                    </div>
                  </div>
                  <div class="hcard__score">
                    <b class="num">{{ item.score }}</b>
                    <span>综合分</span>
                  </div>
                </button>
              </TransitionGroup>
            </section>
          </template>

          <div v-else class="h-empty">
            <BeeAvatar :size="64" ring />
            <h3 class="display">这个条件下还没有记录</h3>
            <p>换一个发质方向或时间范围看看，或者完成一次新的检测。</p>
            <button
              type="button"
              class="btn btn--primary btn--sm"
              @click="filter = 'all'; range = 'all'"
            >查看全部报告</button>
          </div>
        </div>
      </section>

      <!-- 复测 CTA -->
      <section class="page-pad history-sec">
        <div class="retest-cta">
          <div class="retest-cta__text">
            <span class="eyebrow eyebrow--light">Next Check</span>
            <h3 class="display">{{ daysSinceLatest > 0 ? `距离上次检测已经 ${daysSinceLatest} 天` : "今天刚刚检测过" }}</h3>
            <p>{{ daysSinceLatest > 0 ? "头皮状态会随季节、作息和产品变化，再测一次看看趋势吧。" : "建议 3–4 周后在相似状态下复测；想对比变化，也可以现在再测一次。" }}</p>
          </div>
          <button type="button" class="btn btn--honey btn--block" @click="goDetect">
            <RefreshCw :size="16" :stroke-width="2.1" />
            {{ daysSinceLatest > 0 ? "再测一次" : "现在再测一次" }}
            <ArrowRight :size="15" :stroke-width="2.2" />
          </button>
          <p class="retest-cta__tip"><Sparkles :size="12" :stroke-width="2" /> 复测前先同步当前在用的洗发水，小蜜会结合变化给出调整建议。</p>
        </div>
      </section>

      <p class="history-note page-pad">趋势与综合分仅作日常护理参考，不构成医疗诊断。若头皮出现明显不适，请及时就医。</p>
    </template>
  </div>
</template>

<style scoped>
.history {
  padding-bottom: 44px;
}

.history-intro {
  padding-top: 6px;
  margin-bottom: 16px;
}

.history-intro h1 {
  margin-top: 8px;
  font-size: clamp(28px, 7.8vw, 33px);
  line-height: 1.28;
}

.history-intro p {
  margin-top: 9px;
  max-width: 318px;
  font-size: 12.3px;
  line-height: 1.72;
  color: var(--ink-3);
  text-wrap: pretty;
}

.history-skeleton__chart {
  height: 230px;
  border-radius: 26px;
  background: linear-gradient(100deg, var(--hb-neutral-soft) 20%, var(--hb-bg) 40%, var(--hb-neutral-soft) 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.history-skeleton__row {
  height: 90px;
  margin-top: 12px;
  border-radius: 22px;
  background: var(--hb-neutral-soft);
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

/* 趋势卡 */
.trend {
  padding: 16px 14px 12px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 26px;
  box-shadow: var(--shadow-1);
}

.trend__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.trend__title {
  margin-top: 5px;
  font-size: 19px;
  line-height: 1.3;
}

.trend__delta {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex-shrink: 0;
  padding: 6px 10px;
  border-radius: 999px;
  background: var(--sage-soft);
  color: var(--sage-deep);
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.trend__delta span {
  font-size: 14px;
  font-weight: 700;
}

.trend__delta em {
  font-style: normal;
  font-size: 9.5px;
  font-weight: 500;
  opacity: 0.8;
}

.trend__delta.is-down {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.trend__chart {
  margin-top: 6px;
}

.trend__chart svg {
  display: block;
  width: 100%;
  height: auto;
  overflow: visible;
}

.trend__score {
  font-family: var(--font-num);
  font-size: 14px;
  font-weight: 700;
  fill: var(--rose-deep);
}

.trend__x {
  font-family: var(--font-num);
  font-size: 8.5px;
  fill: var(--muted);
  letter-spacing: 0.02em;
}

.trend__legend {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 2px;
  padding: 0 4px;
  font-size: 9.5px;
  color: var(--faint);
}

.trend__legend span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
}

.trend__legend i {
  width: 14px;
  height: 3px;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--hb-accent), var(--hb-primary-dark));
}

.trend__empty {
  padding: 30px 0 18px;
  text-align: center;
  font-size: 12px;
  color: var(--muted);
}

/* 统计 */
.history-sec {
  margin-top: 18px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  padding: 13px 4px 12px;
  background: rgba(255, 253, 249, 0.82);
  border: 1px solid var(--line);
  border-radius: 22px;
  box-shadow: var(--shadow-1);
}

.stat {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  min-width: 0;
}

.stat + .stat::before {
  content: "";
  position: absolute;
  left: 0;
  top: 10%;
  bottom: 10%;
  width: 1px;
  background: var(--line);
}

.stat span {
  font-size: 10px;
  color: var(--muted);
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.stat b {
  font-size: 25px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--ink);
}

.stat em {
  font-style: normal;
  font-size: 9px;
  color: var(--faint);
}

/* 列表 */
.sechead {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 11px;
}

.sechead .eyebrow {
  margin-bottom: 5px;
}

.sechead h2 {
  font-size: 20px;
  line-height: 1.3;
}

.sechead__count {
  padding-bottom: 3px;
  font-size: 12px;
  color: var(--muted);
}

.history-filters {
  padding: 2px 18px 10px;
}

/* 时间筛选：与发质方向 chip 分层级的次级样式 */
.range-filters {
  display: flex;
  gap: 7px;
  margin-bottom: 11px;
}

.range-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 30px;
  padding: 0 11px;
  border-radius: var(--hb-radius-sm);
  background: transparent;
  border: 1px dashed var(--line-strong);
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-3);
  white-space: nowrap;
  transition: background 0.2s ease, border-color 0.2s ease, color 0.2s ease;
}

.range-chip i {
  font-style: normal;
  font-size: 10.5px;
  font-weight: 700;
  opacity: 0.7;
}

.range-chip.is-active {
  border-style: solid;
  border-color: var(--hb-primary);
  background: var(--hb-primary-soft);
  color: var(--rose-deep);
  font-weight: 600;
}

/* 时间分组 */
.hgroup + .hgroup {
  margin-top: 18px;
}

.hgroup__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 9px;
}

.hgroup__title {
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

.hgroup__meta {
  font-size: 9.5px;
  color: var(--faint);
  text-align: right;
}

/* 分组内卡片间距 */
.hgroup :deep(.hcard + .hcard) {
  margin-top: 9px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.hcard {
  display: flex;
  align-items: stretch;
  gap: 11px;
  width: 100%;
  padding: 11px;
  text-align: left;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 22px;
  box-shadow: var(--shadow-1);
  transition: transform 0.18s var(--ease), border-color 0.2s ease;
}

.hcard:active {
  transform: scale(0.985);
}

.hcard__date {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 52px;
  flex-shrink: 0;
  border-radius: 15px;
  background: var(--hb-gradient-honey);
  border: 1px solid rgba(197, 140, 48, 0.14);
  line-height: 1.1;
}

.hcard__date b {
  font-size: 23px;
  font-weight: 700;
  color: var(--ink);
}

.hcard__date span {
  margin-top: 2px;
  font-size: 9.5px;
  color: var(--ink-3);
}

.hcard__date em {
  margin-top: 5px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(255, 253, 248, 0.8);
  font-style: normal;
  font-family: var(--font-num);
  font-size: 8px;
  color: var(--muted);
  letter-spacing: 0.02em;
}

.hcard__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.hcard__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.hcard__title {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.hcard__title span {
  font-weight: 500;
  font-size: 0.86em;
  color: var(--ink-3);
}

.hcard__latest {
  flex-shrink: 0;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--rose);
  color: var(--hb-bg);
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.hcard__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 6px;
}

.hcard__chips .tag {
  height: 21px;
  padding: 0 7px;
  font-size: 9px;
  border-radius: 6px;
}

.hcard__foot {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: auto;
  padding-top: 8px;
}

.hcard__bar {
  flex: 1;
  height: 3px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.08);
  overflow: hidden;
}

.hcard__bar i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--hb-primary), var(--hb-accent));
}

.hcard__view {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  flex-shrink: 0;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--rose-deep);
  white-space: nowrap;
}

.hcard__score {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 46px;
  flex-shrink: 0;
  border-left: 1px solid var(--line);
}

.hcard__score b {
  font-size: 25px;
  font-weight: 700;
  line-height: 1;
  color: var(--rose-deep);
}

.hcard__score span {
  margin-top: 2px;
  font-size: 8.5px;
  color: var(--muted);
  white-space: nowrap;
}

.hlist-enter-active,
.hlist-leave-active {
  transition: opacity 0.22s ease, transform 0.24s var(--ease);
}

.hlist-enter-from,
.hlist-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

.h-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 32px 20px 28px;
  border-radius: 24px;
  border: 1px dashed var(--line-strong);
  background: var(--surface);
}

.h-empty h3 {
  margin-top: 12px;
  font-size: 18px;
}

.h-empty p {
  margin: 6px 0 13px;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--muted);
}

/* 复测 CTA */
.retest-cta {
  padding: 16px 15px 14px;
  border-radius: 26px;
  color: var(--hb-bg);
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(224, 146, 68, 0.36) 0%, rgba(224, 146, 68, 0) 60%),
    var(--hb-ink-deep);
  box-shadow: 0 24px 44px -26px rgba(44, 26, 17, 0.66);
}

.retest-cta__text .eyebrow {
  margin-bottom: 6px;
}

.retest-cta__text h3 {
  color: var(--hb-bg);
  font-size: 20px;
  line-height: 1.35;
}

.retest-cta__text p {
  margin-top: 6px;
  margin-bottom: 13px;
  font-size: 11.5px;
  line-height: 1.68;
  color: rgba(255, 241, 225, 0.7);
  text-wrap: pretty;
}

.retest-cta__tip {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: 10px;
  font-size: 9.8px;
  line-height: 1.55;
  color: rgba(255, 240, 222, 0.5);
}

.retest-cta__tip svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--hb-accent);
}

.history-note {
  margin-top: 18px;
  font-size: 10px;
  line-height: 1.65;
  color: var(--faint);
  text-align: center;
}
</style>
