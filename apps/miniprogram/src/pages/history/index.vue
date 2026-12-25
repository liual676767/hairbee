<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import PageGate from "@/components/PageGate.vue";
import PageHeader from "@/components/PageHeader.vue";
import { api, isRemoteMode, remoteAuth } from "@/services";
import { setActiveReport } from "@/store";
import { toast } from "@/composables/useToast";
import { useRemoteAuthWatch } from "@/composables/useRemoteAuthWatch";
import type { HairProfileId, ReportListItem } from "@/types";

const router = useRouter();
const items = ref<ReportListItem[]>([]);
const stats = ref({ count: 0, average: 0, latestConfidence: 0, delta: 0 });
const loading = ref(true);
const filter = ref<"all" | HairProfileId>("all");

const filters: Array<{ id: "all" | HairProfileId; label: string }> = [
  { id: "all", label: "全部" },
  { id: "oil_control", label: "控油" },
  { id: "anti_dandruff", label: "净屑" },
  { id: "sensitive_care", label: "舒缓" },
  { id: "repair_damaged", label: "修护" },
  { id: "volume_balance", label: "蓬松" },
];

const loadError = ref("");
/** 这里用 ref 而不是直接读 remoteAuth：登录后从个人中心切回来需要重新渲染 */
const loggedIn = ref(!isRemoteMode || remoteAuth.isLoggedIn());
const needLogin = computed(() => isRemoteMode && !loggedIn.value);

const load = async () => {
  loading.value = true;
  loadError.value = "";
  loggedIn.value = remoteAuth.isLoggedIn();
  try {
    const result = await api.listReports();
    items.value = result.items;
    stats.value = result.stats;
  } catch (err) {
    items.value = [];
    loadError.value = err instanceof Error ? err.message : "历史报告加载失败";
  } finally {
    loading.value = false;
  }
};

onMounted(load);
useRemoteAuthWatch(load);

const filtered = computed(() =>
  filter.value === "all" ? items.value : items.value.filter((item) => item.profileId === filter.value),
);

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
  // remote 模式下报告来自个人中心，需要带 id 才能取到对应那一份
  if (isRemoteMode) router.push({ path: "/report", query: { id } });
  else router.push("/report");
};

const goDetect = () => router.push("/detect/photo");

const shareTrend = async () => {
  const text = `我的发小蜜头皮趋势：共 ${stats.value.count} 次检测，平均 ${stats.value.average} 分，较首次 ${stats.value.delta >= 0 ? "+" : ""}${stats.value.delta} 分。`;
  try {
    await uni.setClipboardData({ data: text });
    toast("趋势摘要已复制，可以分享给好友", "success");
  } catch {
    toast("长按页面即可截图分享");
  }
};
</script>

<template>
  <view class="page history">
    <PageHeader title="历史报告" eyebrow="Your Scalp Journal" fallback="/profile">
      <template #right>
        <view class="icon-btn" @tap="shareTrend">
          <HbIcon name="calendar-days" :size="17"   />
        </view>
      </template>
    </PageHeader>

    <view class="history-intro page-pad">
      <text class="eyebrow">Every check-in counts</text>
      <view class="display">每一次检测，<br />都算数。</view>
      <view>看趋势，比盯着单次分数更有意义。建议在相似的光线、洗后时长与状态下复测。</view>
    </view>

    <view v-if="loading" class="history-skeleton page-pad">
      <view class="history-skeleton__chart"></view>
      <view class="history-skeleton__row"></view>
    </view>

    <view v-else-if="needLogin" class="gate-slot">
      <PageGate
        title="登录后查看历史报告"
        text="远端模式下，历史报告保存在你的账号里；登录后这里会显示真实的检测趋势。"
        action-text="去个人中心登录"
        @action="router.push('/profile')"
      />
    </view>

    <view v-else-if="loadError" class="gate-slot">
      <PageGate tone="error" title="历史报告加载失败" :text="loadError" action-text="重新加载" @action="load" />
    </view>

    <template v-else>
      <!-- 趋势图 -->
      <view class="page-pad">
        <view class="trend">
          <view class="trend__head">
            <view>
              <text class="eyebrow">Overall Trend</text>
              <view class="trend__title display">综合状态趋势</view>
            </view>
            <view v-if="stats.delta !== 0" class="trend__delta" :class="{ 'is-down': stats.delta < 0 }">
              <HbIcon name="trending-up" :size="13"   />
              <text class="num">{{ stats.delta > 0 ? "+" : "" }}{{ stats.delta }}</text>
              <text>较首次</text>
            </view>
          </view>

          <view v-if="chart" class="trend__chart">
            <view class="trend__bars">
              <view v-for="(point, index) in chart.points" :key="point.id" class="trend__bar-col">
                <text v-if="index === chart.points.length - 1" class="trend__score">{{ point.score }}</text>
                <view class="trend__bar-track">
                  <view
                    class="trend__bar"
                    :class="{ 'is-last': index === chart.points.length - 1 }"
                    :style="{ height: Math.max(8, Math.min(100, (point.score - 40) * 1.5 + 12)) + '%' }"
                  ></view>
                </view>
                <text class="trend__x">{{ point.label }}</text>
              </view>
            </view>
            <view class="trend__legend">
              <text><text></text>综合状态（0–100）</text>
              <text>共 {{ stats.count }} 次记录</text>
            </view>
          </view>
          <view v-else class="trend__empty">还没有趋势数据，完成第一次检测后就会出现在这里。</view>
        </view>
      </view>

      <!-- 统计 -->
      <view class="page-pad history-sec">
        <view class="stats">
          <view class="stat">
            <text>检测次数</text>
            <text class="num">{{ stats.count }}</text>
            <text>次</text>
          </view>
          <view class="stat">
            <text>平均综合分</text>
            <text class="num">{{ stats.average }}</text>
            <text>分</text>
          </view>
          <view class="stat">
            <text>最近置信度</text>
            <text class="num">{{ stats.latestConfidence }}</text>
            <text>%</text>
          </view>
        </view>
      </view>

      <!-- 报告列表 -->
      <view class="history-sec">
        <view class="page-pad">
          <view class="sechead">
            <view>
              <text class="eyebrow">All Reports</text>
              <view class="display">历次报告</view>
            </view>
            <text class="sechead__count num">{{ filtered.length }} 份</text>
          </view>
        </view>

        <view class="history-filters scroll-x">
          <view
            v-for="item in filters"
            :key="item.id"
            class="chip"
            :class="{ 'is-active': filter === item.id }"
            @tap="filter = item.id"
          >
            {{ item.label }}
          </view>
        </view>

        <view class="page-pad history-list">
          
            <view
              v-for="(item, index) in filtered"
              :key="item.id"
              class="hcard"
              @tap="openReport(item.id)"
            >
              <view class="hcard__date">
                <text class="num">{{ dateParts(item.createdAt).day }}</text>
                <text>{{ dateParts(item.createdAt).month }}</text>
                <text v-if="dateParts(item.createdAt).isToday">今天</text>
                <text v-else>{{ dateParts(item.createdAt).full.slice(0, 4) }}</text>
              </view>
              <view class="hcard__main">
                <view class="hcard__top">
                  <view class="hcard__title">{{ item.profileName }} <text>兼顾{{ item.secondaryName }}</text></view>
                  <text v-if="index === 0 && filter === 'all'" class="hcard__latest">最新</text>
                </view>
                <view class="hcard__chips">
                  <text class="tag tag--rose">{{ item.primaryIssue }} {{ item.primaryIssueLevel }}</text>
                  <text class="tag">置信度 {{ item.confidence }}%</text>
                </view>
                <view class="hcard__foot">
                  <text class="hcard__bar"><text :style="{ width: `${item.score}%` }"></text></text>
                  <text class="hcard__view">查看报告 <HbIcon name="chevron-right" :size="13"   /></text>
                </view>
              </view>
              <view class="hcard__score">
                <text class="num">{{ item.score }}</text>
                <text>综合分</text>
              </view>
            </view>
          

          <view v-if="filtered.length === 0" class="h-empty">
            <BeeAvatar :size="64" ring />
            <view class="display">这个方向还没有记录</view>
            <view>换一个筛选看看，或者完成一次新的检测。</view>
            <view class="btn btn--primary btn--sm" @tap="filter = 'all'">查看全部报告</view>
          </view>
        </view>
      </view>

      <!-- 复测 CTA -->
      <view class="page-pad history-sec">
        <view class="retest-cta">
          <view class="retest-cta__text">
            <text class="eyebrow eyebrow--light">Next Check</text>
            <view class="display">{{ daysSinceLatest > 0 ? `距离上次检测已经 ${daysSinceLatest} 天` : "今天刚刚检测过" }}</view>
            <view>{{ daysSinceLatest > 0 ? "头皮状态会随季节、作息和产品变化，再测一次看看趋势吧。" : "建议 3–4 周后在相似状态下复测；想对比变化，也可以现在再测一次。" }}</view>
          </view>
          <view class="btn btn--honey btn--block" @tap="goDetect">
            <HbIcon name="refresh-cw" :size="16"   />
            {{ daysSinceLatest > 0 ? "再测一次" : "现在再测一次" }}
            <HbIcon name="arrow-right" :size="15"   />
          </view>
          <view class="retest-cta__tip"><HbIcon name="sparkles" :size="12"   /> 复测前先同步当前在用的洗发水，小蜜会结合变化给出调整建议。</view>
        </view>
      </view>

      <view class="history-note page-pad">趋势与综合分仅作日常护理参考，不构成医疗诊断。若头皮出现明显不适，请及时就医。</view>
    </template>
  </view>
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
  font-size: 30px;
  line-height: 1.28;
}

.history-intro p {
  margin-top: 9px;
  max-width: 318px;
  font-size: 12.3px;
  line-height: 1.72;
  color: var(--ink-3);

}

.history-skeleton__chart {
  height: 230px;
  border-radius: 26px;
  background: linear-gradient(100deg, #f2e3d4 20%, #fcf2e6 40%, #f2e3d4 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.history-skeleton__row {
  height: 90px;
  margin-top: 12px;
  border-radius: 22px;
  background: #f6ede3;
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}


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

.trend__bars { display: flex; align-items: flex-end; justify-content: space-around; height: 130px; padding: 12px 4px 0; }
.trend__bar-col { display: flex; flex: 1; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; gap: 4px; }
.trend__bar-track { display: flex; flex: 1; align-items: flex-end; width: 18px; border-radius: 9px; background: rgba(70, 42, 24, 0.06); overflow: hidden; }
.trend__bar { width: 100%; border-radius: 9px; background: linear-gradient(180deg, #e8b05c 0%, #e26f68 60%, #d9556a 100%); }
.trend__bar.is-last { box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.16); }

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
  background: linear-gradient(90deg, #e8b05c, #d9556a);
}

.trend__empty {
  padding: 30px 0 18px;
  text-align: center;
  font-size: 12px;
  color: var(--muted);
}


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
  background: linear-gradient(160deg, #fff5e9 0%, #fbe6d3 100%);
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
  color: #fff8ee;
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
  background: linear-gradient(90deg, #e06a6e, #f1b160);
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


.retest-cta {
  padding: 16px 15px 14px;
  border-radius: 26px;
  color: #fff3e2;
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(224, 146, 68, 0.36) 0%, rgba(224, 146, 68, 0) 60%),
    linear-gradient(155deg, #352016 0%, #2a1810 58%, #22130c 100%);
  box-shadow: 0 24px 44px -26px rgba(44, 26, 17, 0.66);
}

.retest-cta__text .eyebrow {
  margin-bottom: 6px;
}

.retest-cta__text h3 {
  color: #fff5e6;
  font-size: 20px;
  line-height: 1.35;
}

.retest-cta__text p {
  margin-top: 6px;
  margin-bottom: 13px;
  font-size: 11.5px;
  line-height: 1.68;
  color: rgba(255, 241, 225, 0.7);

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
  color: #f6c96d;
}

.history-note {
  margin-top: 18px;
  font-size: 10px;
  line-height: 1.65;
  color: var(--faint);
  text-align: center;
}
</style>

