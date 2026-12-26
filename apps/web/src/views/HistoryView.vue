<script setup lang="ts">
import { computed, onMounted, ref, watch, onBeforeUnmount } from "vue";
import { useRouter } from "vue-router";
import { api } from "@/services";
import { setActiveReport } from "@/store";
import {
  getRemoteReportId,
  setRemoteReportId,
  clearRemoteReportId,
  getStoredUser,
} from "@/services/session";
import type { AnalysisReport, ReportListItem } from "@/types";
import {
  signals,
  fixture,
  date,
  local,
  still,
} from "@/components/report/report";
import "@/components/report/journal.css";
import ComparisonEntry from "@/components/report/ComparisonEntry.vue";
import SectionTitle from "@/components/atelier/SectionTitle.vue";
import BeeAction from "@/components/atelier/BeeAction.vue";
import { toast } from "@/composables/useToast";
const router = useRouter();
const items = ref<ReportListItem[]>([]),
  pair = ref<AnalysisReport[]>([]);
const busy = ref(true),
  failed = ref(false),
  reading = ref(false),
  error = ref(false);
const left = ref(""),
  right = ref(""),
  filter = ref(""),
  range = ref(""),
  lines = ref(true);
const account = local ? "local" : getStoredUser()?.id;
const demo = !local && getStoredUser()?.isDemo;
async function load() {
  busy.value = true;
  failed.value = false;
  try {
    const data = await api.listReports();
    items.value = data.items
      .filter((x) => !fixture(x.id))
      .sort((a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt));
    if (items.value.length >= 2) {
      left.value = items.value[1].id;
      right.value = items.value[0].id;
    }
  } catch {
    failed.value = true;
  } finally {
    busy.value = false;
  }
}
onMounted(load);
const visible = computed(() =>
  items.value.filter((x) => {
    const recent = Date.now() - Date.parse(x.createdAt) <= 30 * 86400000;
    return (
      (!filter.value || x.profileId === filter.value) &&
      (!range.value || recent === (range.value === "recent"))
    );
  }),
);
const profiles = computed(
  () => new Map(items.value.map((i) => [i.profileId, i.profileName])),
);
const label = (i: ReportListItem) =>
  date(i.createdAt) + (local ? " · " + i.profileName : "");
function open(id: string) {
  if (reading.value && !local) {
    toast("正在读取对比报告，请稍候");
    return;
  }
  if (local) setActiveReport(id);
  router.push({ path: "/report", query: { id } });
}
let alive = true;
onBeforeUnmount(() => {
  alive = false;
});
async function compare() {
  error.value = false;
  reading.value = true;
  const original = local ? null : getRemoteReportId();
  try {
    const results: AnalysisReport[] = [];
    for (const id of [left.value, right.value]) {
      if (!alive) return;
      const result = await api.getReport(id);
      if (result.isDemo || result.report.id !== id) throw Error();
      results.push(result.report);
    }
    pair.value = results;
  } catch {
    error.value = true;
  } finally {
    reading.value = false;
    if (!local && account === getStoredUser()?.id) {
      if (original) setRemoteReportId(original);
      else clearRemoteReportId();
    }
  }
}
watch([left, right], compare);
const rows = computed(() => {
  if (pair.value.length !== 2) return [];
  const [a, b] = pair.value.map(signals);
  return a.map((item, i) => {
    const next = b[i],
      diff = next.rank - item.rank;
    return {
      item,
      next,
      change:
        Math.min(next.rank, item.rank) < 0
          ? "不可比"
          : diff === 0
            ? "持平"
            : diff > 0
              ? "升高"
              : "降低",
    };
  });
});
async function copy() {
  try {
    await navigator.clipboard.writeText(
      "HairBee · " +
        (local || demo ? "演示模式" : "云端") +
        " · 从 A 到 B 的规则分级变化：" +
        rows.value.map((x) => x.item.name + x.change).join("，"),
    );
    toast("已复制不含日期和照片的趋势摘要", "success");
  } catch {
    toast("浏览器未允许复制", "warn");
  }
}
</script>
<template>
  <main class="journal archive" :class="{ still }">
    <header>
      <RouterLink class="link" to="/report">← 发质报告</RouterLink
      ><RouterLink class="link" to="/detect/photo">重新检测 ↗</RouterLink>
    </header>
    <div class="cap">HAIRBEE　/　PERSONAL ARCHIVE</div>
    <h1>洗护手记</h1>
    <small
      >{{
        local
          ? "演示模式 · 只显示本机完成的报告，已排除示例"
          : demo
            ? "云端演示账户"
            : "云端报告"
      }}　/　{{ items.length }} 份</small
    >
    <p v-if="busy" role="status">正在读取历史…</p>
    <div v-else-if="failed" role="alert">
      历史读取失败。<button class="link" @click="load">重试</button>
    </div>
    <template v-else>
      <div v-if="items.length < 2" class="note empty">
        <h3>{{ items.length ? "再完成一次，即可对比" : "还没有历史报告" }}</h3>
        <p>完成两次检测后，可以对照洗护需求、照片和个人体验。</p>
        <BeeAction to="/detect/photo">{{
          items.length ? "重新检测" : "开始检测"
        }}</BeeAction>
      </div>
      <section v-else>
        <SectionTitle label="01　/　COMPARISON">两次报告的变化</SectionTitle>
        <div class="pair selection">
          <label v-for="side in ['A', 'B']" :key="side"
            >{{ side }}　选择报告
            <select
              :value="side === 'A' ? left : right"
              :disabled="reading"
              @change="
                side === 'A'
                  ? (left = ($event.target as HTMLSelectElement).value)
                  : (right = ($event.target as HTMLSelectElement).value)
              "
            >
              <option
                v-for="(item, i) in items"
                :key="item.id"
                :value="item.id"
                :disabled="item.id === (side === 'A' ? right : left)"
              >
                {{ items.length - i }} / {{ label(item) }}
              </option>
            </select></label
          >
        </div>
        <button
          class="link"
          :disabled="reading"
          @click="[left, right] = [right, left]"
        >
          互换 A / B
        </button>
        <p v-if="reading" role="status">正在读取两份报告…</p>
        <p v-else-if="error">
          无法核实这两份报告。<button class="link" @click="compare">
            重新读取
          </button>
        </p>
        <div v-if="pair.length === 2" v-show="!reading && !error">
          <div class="row line">
            <b>A → B　关注程度</b
            ><button class="link" @click="lines = !lines">
              切换为{{ lines ? "条形" : "折线" }}图
            </button>
          </div>
          <small
            >{{ local ? "问卷规则分级" : "云端规则换算，缺项可能采用默认值" }} ·
            变化仅代表两次分级差异。</small
          >
          <div
            v-for="{ item, next, change } in rows"
            :key="item.key + left + right + lines"
            class="chart line"
          >
            <span>{{ item.name }}</span
            ><small>{{ item.level }}</small>
            <svg
              v-if="change !== '不可比'"
              viewBox="0 0 140 50"
              aria-hidden="true"
            >
              <template v-if="lines">
                <path
                  :d="
                    'M8 ' +
                    (43 - 12 * item.rank) +
                    'L132 ' +
                    (43 - 12 * next.rank)
                  "
                  stroke="#ad7730"
                  stroke-width="2"
                  pathLength="1"
                />
                <circle cx="8" :cy="43 - 12 * item.rank" r="5" fill="#627c69" />
                <circle
                  cx="132"
                  :cy="43 - 12 * next.rank"
                  r="5"
                  fill="#ad7730"
                />
              </template>
              <template v-else>
                <rect
                  y="11"
                  :width="34 * (item.rank + 1)"
                  height="8"
                  fill="#627c69"
                />
                <rect
                  y="30"
                  :width="34 * (next.rank + 1)"
                  height="8"
                  fill="#ad7730"
                />
              </template></svg
            ><span v-else>—</span> <small>{{ next.level }}</small
            ><span>{{ change }}</span>
          </div>
          <div class="row">
            <small>绿 · A　金 · B</small
            ><button class="link" @click="copy">复制趋势摘要</button>
          </div>
          <h3>照片与体验</h3>
          <small
            >请手动选择对应照片，仅在当前页面预览。体验文字可保留至本标签页会话结束，不随报告导出。</small
          >
          <div class="entries">
            <ComparisonEntry
              v-for="(r, i) in pair"
              :key="r.id"
              :report="r"
              :account="account"
              :side="i ? 'B' : 'A'"
            />
          </div>
        </div>
      </section>
      <section v-if="items.length">
        <SectionTitle label="ARCHIVE">历次报告</SectionTitle>
        <div class="links selection">
          <select v-if="local" v-model="filter" aria-label="发质方向">
            <option value="">全部方向</option>
            <option v-for="[id, name] in profiles" :key="id" :value="id">
              {{ name }}
            </option>
          </select>
          <select v-model="range" aria-label="时间范围">
            <option value="">全部时间</option>
            <option value="recent">近 30 天</option>
            <option value="earlier">更早</option>
          </select>
        </div>
        <button
          v-for="item in visible"
          :key="item.id"
          class="line row record"
          @click="open(item.id)"
        >
          <time>{{ label(item) }}</time
          ><span>查看报告 ↗</span>
        </button>
        <button
          v-if="!visible.length"
          class="link"
          @click="
            filter = '';
            range = '';
          "
        >
          没有匹配结果，清除筛选
        </button>
      </section>
    </template>
  </main>
</template>
<style scoped>
.archive {
  max-width: 980px;
  margin: auto;
}
.empty,
.selection,
.entries,
h3 {
  margin: 24px 0;
}
.empty p {
  margin: 14px 0;
}
.selection select {
  display: block;
}
label select,
.record {
  width: 100%;
}
.chart {
  display: grid;
  align-items: center;
  text-align: center;
  grid-template-columns: 5em 4em 1fr 4em 3em;
  gap: 6px;
}
.chart svg {
  width: 100%;
  height: 52px;
}
.entries {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}
@media (max-width: 600px) {
  .chart {
    font-size: 13px;
    grid-template-columns: 4em 2.5em 1fr 2.5em 3em;
    gap: 3px;
  }
}
@media (prefers-reduced-motion: no-preference) and (update: fast) {
  .archive:not(.still) path {
    stroke-dasharray: 1;
    animation: plot 0.42s both;
  }
  .archive:not(.still) rect {
    animation: grow 0.42s both;
  }
  @keyframes plot {
    from {
      stroke-dashoffset: 1;
    }
    to {
      stroke-dashoffset: 0;
    }
  }
  @keyframes grow {
    from {
      transform: scaleX(0);
    }
  }
}
</style>
