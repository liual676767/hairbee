<script setup lang="ts">
import RemotePlan from "@/components/profile/RemotePlan.vue";
import PersonalPanel from "@/components/personal/PersonalPanel.vue";
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowRight,
  Award,
  Check,
  ChevronRight,
  Flame,
  Lock,
  RefreshCw,
  Sparkles,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import PageHeader from "@/components/PageHeader.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api } from "@/services";
import { toast } from "@/composables/useToast";
import type { CheckinOverview } from "@/services/types";

const router = useRouter();
const overview = ref<CheckinOverview | null>(null);
const loading = ref(true);
const checking = ref(false);
const rulesOpen = ref(false);

const load = async () => {
  loading.value = true;
  try { overview.value = await api.getCheckinOverview(); }
  catch { overview.value=null; toast("读取失败，请重试","warn"); }
  finally { loading.value=false; }
};
onMounted(load);

const status = computed(() => overview.value?.status ?? null);

const checkinHint = computed(() => {
  if (!status.value) return "";
  if (status.value.todayChecked) {
    const next = status.value.milestones.find((item) => !item.unlocked);
    return next ? `明天继续，第 ${next.day} 天解锁「${next.title}」` : "本轮 21 天已完成，可以开始新的周期";
  }
  const today = status.value.milestones.find((item) => item.day === status.value?.displayDay);
  return today
    ? `今天打卡即连续第 ${status.value.streak + 1} 天，解锁「${today.title}」`
    : "每天 1 分钟，记录头皮的变化";
});

const milestoneState = (day: number) => {
  if (!status.value) return "locked";
  const item = status.value.milestones.find((m) => m.day === day);
  if (item?.unlocked) return "unlocked";
  if (item?.isNext) return "next";
  return "locked";
};

const handleCheckin = async () => {
  if (!overview.value || checking.value) return false;
  if (overview.value.status.todayChecked) return true;
  checking.value = true;
  try {
    const result = await api.checkIn();
    if (api.mode === "remote") {
      const previous = new Set(overview.value.status.week.filter(day=>day.checked).map(day=>day.date));
      for(const day of result.status.week) day.checked ||= previous.has(day.date);
    }
    overview.value.status = result.status;
    overview.value.beans = result.beans;
    if (result.awarded) {
      const unlocked = result.status.milestones.find((item) => item.day === result.day && item.unlocked);
      toast(
        unlocked ? `打卡成功 +${result.rewardPoints} 蜜豆，解锁「${unlocked.title}」` : `打卡成功，+${result.rewardPoints} 蜜豆`,
        "success",
        2600,
      );
    }
    return result.status.todayChecked;
  } catch (err) {

    toast(err instanceof Error ? err.message : "打卡失败，请稍后再试", "warn");
    return false;
  } finally {
    checking.value = false;
  }
};

const toggleTask = async (key: string) => {
  if (!overview.value) return;
  const result = await api.toggleCareTask(key).catch(() => null);
  if (!result) { toast("任务更新失败，请重试","warn"); return; }
  overview.value.tasks = overview.value.tasks.map((task) => ({
    ...task,
    done: result.done.includes(task.key),
  }));
};

const careDone = computed(() => overview.value?.tasks.filter((task) => task.done).length ?? 0);
</script>

<template>
  <div class="page checkin">
    <PageHeader title="养护打卡" eyebrow="21-Day Scalp Ritual" fallback="/profile">
      <template #right>
        <button type="button" class="checkin-rules" @click="rulesOpen = true">规则</button>
      </template>
    </PageHeader>

    <div v-if="loading" class="checkin-skeleton page-pad">
      <div class="checkin-skeleton__hero"></div>
      <div class="checkin-skeleton__row"></div>
    </div>

    <button v-else-if="!overview" class="btn" @click="load">读取失败，点击重试</button>
    <template v-else-if="overview && status">
      <!-- 主卡 -->
      <section class="page-pad">
        <div class="hero">
          <svg class="hero__comb" viewBox="0 0 220 220" fill="none" aria-hidden="true">
            <path d="M110 10 L154 35 V85 L110 110 L66 85 V35 Z" stroke="currentColor" stroke-width="1" />
            <path d="M172 48 L216 73 V123 L172 148 L128 123 V73 Z" stroke="currentColor" stroke-width="1" />
            <path d="M48 120 L92 145 V195 L48 220 L4 195 V145 Z" stroke="currentColor" stroke-width="1" />
          </svg>

          <div class="hero__top">
            <div>
              <span class="eyebrow">Day by day, scalp in balance</span>
              <h1 class="hero__title display">用 21 天<br />记录洗护变化。</h1>
            </div>
            <BeeAvatar :size="52" ring float />
          </div>

          <div class="hero__day">
            <div class="hero__day-main">
              <span class="hero__day-label num">DAY</span>
              <b class="num">{{ String(status.displayDay).padStart(2, "0") }}</b>
              <em class="num">/ 21</em>
            </div>
            <div class="hero__streak">
              <Flame :size="14" :stroke-width="2" />
              已连续 <b class="num">{{ status.streak }}</b> 天
              <span>·</span>
              累计打卡 <b class="num">{{ status.totalCheckins }}</b> 次
            </div>
          </div>

          <div class="hero__track" aria-hidden="true">
            <span
              v-for="day in 21"
              :key="day"
              class="hero__cell"
              :class="{
                'is-done': day <= status.displayDay - Number(!status.todayChecked),
                'is-today': day === status.displayDay && !status.todayChecked,
                'is-flag': [7, 14, 21].includes(day),
              }"
            ></span>
          </div>
          <div class="hero__flags" aria-hidden="true">
            <span :style="{ left: `${(7 / 21) * 100}%` }">7 天</span>
            <span :style="{ left: `${(14 / 21) * 100}%` }">14 天</span>
            <span :style="{ left: `${(21 / 21) * 100}%` }">21 天</span>
          </div>
          <div class="legend" aria-hidden="true">
            <span><i class="legend__dot legend__dot--done"></i>已打卡</span>
            <span><i class="legend__dot legend__dot--today"></i>今天</span>
            <span><i class="legend__dot legend__dot--flag"></i>阶段节点</span>
            <span><i class="legend__dot legend__dot--todo"></i>待打卡</span>
          </div>

          <p v-if="status.todayChecked" role="status">今日已打卡</p>
          <p v-if="api.mode === 'mock'">本机演示 · 打卡日期与任务保存在此浏览器，蜜豆无现金价值</p>
          <p class="hero__hint">{{ checkinHint }}</p>
        </div>
      </section>

      <!-- 本周节奏 -->
      <RemotePlan v-if="api.mode==='remote'" :checked="status.todayChecked" />
      <section class="page-pad checkin-sec">
        <div class="week">
          <div class="week__head">
            <h2 class="display">最近 7 天</h2>
            <span class="week__count num">近 7 天 {{ status.week.filter((day) => day.checked).length }} / 7 天</span>
          </div>
          <div class="week__grid">
            <div
              v-for="day in status.week"
              :key="day.date"
              class="week__day"
              :class="{ 'is-done': day.checked, 'is-today': day.isToday }"
            >
              <span>{{ day.weekday }}</span>
              <b class="num">{{ Number(day.date.slice(-2)) }}</b>
              <i>
                <Check v-if="day.checked" :size="11" :stroke-width="3" />
              </i>
            </div>
          </div>
        </div>
      </section>

      <!-- 今日洗护清单 -->
      <section class="page-pad checkin-sec">
        <div class="sechead">
          <div>
            <span class="eyebrow">Today's care</span>
            <h2 class="display">今日洗护清单</h2>
          </div>
          <span class="sechead__count num">{{ careDone }} / {{ overview.tasks.length }}</span>
        </div>
        <div class="tasks">
          <button
            v-for="task in overview.tasks"
            :key="task.key"
            type="button"
            class="task"
            :class="{ 'is-done': task.done }"
            :aria-pressed="task.done"
            @click="toggleTask(task.key)"
          >
            <span class="task__box"><Check v-if="task.done" :size="13" :stroke-width="3" /></span>
            <span class="task__text">
              <b>{{ task.label }}</b>
              <em>{{ task.hint }}</em>
            </span>
            <span class="task__state">{{ task.done ? "已完成" : "待完成" }}</span>
          </button>
        </div>
        <p class="tasks__note">
          <Sparkles :size="12" :stroke-width="2" /> 清单是给自己的温柔提醒，不影响打卡与蜜豆发放。
        </p>
      </section>

      <PersonalPanel mode="care" :save-checkin="handleCheckin" :checked="status.todayChecked"
        :tasks="overview.tasks.filter(t=>t.done).map(t=>t.label)" />
      <!-- 阶段权益 -->
      <section class="page-pad checkin-sec">
        <div class="sechead">
          <div>
            <span class="eyebrow">Milestones</span>
            <h2 class="display">三枚阶段小勋章</h2>
          </div>
        </div>
        <div class="miles">
          <div
            v-for="item in status.milestones"
            :key="item.day"
            class="mile"
            :class="`mile--${milestoneState(item.day)}`"
          >
            <div class="mile__badge">
              <Award v-if="milestoneState(item.day) === 'unlocked'" :size="20" :stroke-width="1.9" />
              <Sparkles v-else-if="milestoneState(item.day) === 'next'" :size="20" :stroke-width="1.9" />
              <Lock v-else :size="18" :stroke-width="1.8" />
            </div>
            <div class="mile__main">
              <div class="mile__title">
                <b>第 {{ item.day }} 天 · {{ item.title }}</b>
                <span class="num">+{{ item.reward }} 蜜豆</span>
              </div>
              <p>{{ item.desc }}</p>
              <em v-if="milestoneState(item.day) === 'unlocked'">本周期已达成</em>
              <em v-else-if="milestoneState(item.day) === 'next'">今天打卡即可解锁</em>
              <em v-else>还差 {{ Math.max(item.day - status.displayDay + Number(!status.todayChecked), 0) }} 天</em>
            </div>
          </div>
        </div>
      </section>

      <!-- 今日叮嘱 -->
      <section class="page-pad checkin-sec">
        <div class="tips">
          <BeeAvatar :size="42" ring />
          <div class="tips__text">
            <span>小蜜的今日叮嘱</span>
            <p>{{ overview.todayTip }}</p>
          </div>
        </div>
      </section>

      <!-- 底部链接 -->
      <div class="checkin-links page-pad">
        <button type="button" @click="router.push('/history')">
          <span><RefreshCw :size="15" :stroke-width="1.9" /> 去历史报告看趋势变化</span>
          <ChevronRight :size="16" :stroke-width="2" />
        </button>
        <button type="button" @click="router.push('/advisor')">
          <span><Sparkles :size="15" :stroke-width="1.9" /> 问问小蜜，这周怎么安排</span>
          <ArrowRight :size="15" :stroke-width="2" />
        </button>
      </div>
    </template>

    <!-- 规则 -->
    <SheetModal v-model="rulesOpen" title="打卡规则" sub="简单、透明，不制造焦虑">
      <ul class="rules">
        <li><b>01 · 每日一次</b><p>每个自然日可打卡 1 次，按{{ api.mode === "mock" ? "设备本地时间" : "服务端时间" }} 00:00 更新日期。</p></li>
        <li><b>02 · 连续与周期</b><p>连续打卡 21 天为一个周期；中断后连续天数重新计算，阶段进度随新周期重新开始。</p></li>
        <li><b>03 · 蜜豆奖励</b><p>{{ api.mode === "mock" ? "每日基础 +5 蜜豆，第 7 天 +20、第 14 天 +30、第 21 天 +100。更新笔记不重复发放。" : "以服务端实际返回的奖励为准。清单按账户同步，笔记仅保存在本机。" }}</p></li>
        <li><b>04 · 权益说明</b><p>阶段建议与复盘模板用于日常护理参考，不构成医疗诊断；蜜豆抵扣规则以官方活动页为准。</p></li>
      </ul>
    </SheetModal>
  </div>
</template>

<style scoped>
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 10px;
  font-size: 10.5px;
  color: var(--muted);
}

.legend span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.legend__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.legend__dot--done {
  background: var(--rose);
}

.legend__dot--today {
  background: var(--honey);
}

.legend__dot--flag {
  background: var(--honey-deep);
}

.legend__dot--todo {
  background: var(--line-strong);
}

.week__count {
  font-size: 11px;
  color: var(--muted);
}

.checkin {
  padding-bottom: 42px;
}

.checkin-rules {
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--surface);
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-3);
  white-space: nowrap;
}

.checkin-skeleton.page-pad {
  padding-top: 6px;
}

.checkin-skeleton__hero {
  height: 330px;
  border-radius: 28px;
  background: linear-gradient(100deg, #f4e4d2 20%, #fdf3e5 40%, #f4e4d2 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.checkin-skeleton__row {
  height: 120px;
  margin-top: 14px;
  border-radius: 24px;
  background: #f6ede3;
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

/* 主卡 */
.hero {
  position: relative;
  padding: 18px 16px 15px;
  border-radius: 30px;
  overflow: hidden;
  background:
    radial-gradient(85% 70% at 100% 0%, #ffe3b6 0%, rgba(255, 227, 182, 0) 62%),
    linear-gradient(158deg, #fffaf1 0%, #fcecd2 50%, #f7d9a8 100%);
  border: 1px solid rgba(255, 255, 255, 0.72);
  box-shadow: 0 28px 50px -32px rgba(150, 100, 36, 0.56);
}

.hero__comb {
  position: absolute;
  top: -36px;
  right: -36px;
  width: 210px;
  height: 210px;
  color: rgba(255, 255, 255, 0.62);
  pointer-events: none;
}

.hero__top {
  position: relative;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.hero__title {
  margin-top: 8px;
  font-size: clamp(23px, 6.6vw, 28px);
  line-height: 1.34;
}

.hero__day {
  position: relative;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
}

.hero__day-main {
  display: flex;
  align-items: baseline;
  gap: 4px;
  color: #8e5a15;
}

.hero__day-label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  margin-right: 3px;
}

.hero__day-main b {
  font-size: 62px;
  font-weight: 700;
  line-height: 0.86;
  letter-spacing: -0.02em;
  color: #7c4e10;
}

.hero__day-main em {
  font-style: normal;
  font-size: 13px;
  color: rgba(124, 78, 16, 0.6);
}

.hero__streak {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 3px;
  padding-bottom: 3px;
  font-size: 10.5px;
  color: rgba(75, 55, 42, 0.82);
  white-space: nowrap;
}

.hero__streak svg {
  color: var(--rose);
}

.hero__streak b {
  font-size: 13px;
  color: var(--ink);
}

.hero__streak span {
  opacity: 0.45;
  margin: 0 1px;
}

.hero__track {
  position: relative;
  display: flex;
  gap: 3px;
  margin-top: 14px;
}

.hero__cell {
  flex: 1;
  height: 6px;
  border-radius: 999px;
  background: rgba(143, 90, 23, 0.16);
}

.hero__cell.is-flag {
  background: rgba(143, 90, 23, 0.32);
}

.hero__cell.is-done {
  background: linear-gradient(90deg, #e7a544, #d48b2a);
}

.hero__cell.is-today {
  background: var(--rose);
  box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.16);
}

.hero__flags {
  position: relative;
  height: 16px;
  margin-top: 5px;
  font-size: 8.5px;
  color: rgba(124, 78, 16, 0.6);
  font-family: var(--font-num);
  letter-spacing: 0.03em;
}

.hero__flags span {
  position: absolute;
  transform: translateX(-100%);
  white-space: nowrap;
}

.hero__flags span:first-child {
  transform: translateX(-50%);
}

.hero__hint {
  position: relative;
  margin-top: 9px;
  text-align: center;
  font-size: 10.5px;
  line-height: 1.5;
  color: rgba(92, 66, 38, 0.72);
  text-wrap: pretty;
}

/* 区块头 */
.checkin-sec {
  margin-top: 20px;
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
  font-size: 13px;
  font-weight: 700;
  color: var(--rose-deep);
  padding-bottom: 2px;
}

/* 本周 */
.week {
  padding: 14px 13px 12px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
}

.week__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 11px;
}

.week__head h2 {
  font-size: 16px;
  font-weight: 700;
  line-height: 1.3;
}

.week__head > span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 9.5px;
  color: var(--muted);
  white-space: nowrap;
}

.week__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  margin-left: 5px;
}

.week__dot--done {
  background: var(--honey);
}

.week__dot--today {
  background: var(--rose);
}

.week__grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 5px;
}

.week__day {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 7px 0 6px;
  border-radius: 14px;
  background: var(--surface-2);
  border: 1px solid transparent;
}

.week__day > span {
  font-size: 9.5px;
  color: var(--muted);
  line-height: 1.2;
}

.week__day > b {
  font-size: 14px;
  font-weight: 700;
  color: var(--ink-2);
  line-height: 1.2;
}

.week__day > i {
  display: grid;
  place-items: center;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: rgba(70, 42, 24, 0.08);
  color: transparent;
}

.week__day.is-done > i {
  background: var(--honey);
  color: #fffaf1;
}

.week__day.is-today {
  background: var(--rose-tint);
  border-color: rgba(223, 91, 108, 0.3);
}

.week__day.is-today > span {
  color: var(--rose-deep);
  font-weight: 600;
}

.week__day.is-today > i {
  background: var(--rose-soft);
  box-shadow: 0 0 0 2px rgba(223, 91, 108, 0.12);
}

/* 任务 */
.tasks {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.task {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 11px 12px;
  text-align: left;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 18px;
  box-shadow: 0 10px 20px -20px rgba(96, 58, 34, 0.4);
  transition: border-color 0.2s ease, background 0.2s ease, transform 0.16s var(--ease);
}

.task:active {
  transform: scale(0.985);
}

.task.is-done {
  background: linear-gradient(135deg, #fdfaf3 0%, #f8f3e8 100%);
  border-color: rgba(197, 140, 48, 0.2);
}

.task__box {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 8px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface-2);
  color: #fffaf1;
  flex-shrink: 0;
  transition: all 0.2s ease;
}

.task.is-done .task__box {
  background: var(--grad-brand);
  border-color: transparent;
}

.task__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.task__text b {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.task__text em {
  font-style: normal;
  font-size: 10.5px;
  color: var(--muted);
  line-height: 1.45;
}

.task.is-done .task__text b {
  color: var(--ink-2);
}

.task__state {
  flex-shrink: 0;
  font-size: 9.5px;
  font-weight: 600;
  color: var(--faint);
  white-space: nowrap;
}

.task.is-done .task__state {
  color: var(--honey-deep);
}

.tasks__note {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: 10px;
  padding: 0 2px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--faint);
}

.tasks__note svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--honey);
}

/* 里程碑 */
.miles {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mile {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 12px 11px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 20px;
  box-shadow: 0 10px 20px -22px rgba(96, 58, 34, 0.4);
}

.mile__badge {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 13px;
  background: var(--surface-3);
  color: var(--faint);
  flex-shrink: 0;
}

.mile--unlocked {
  background: linear-gradient(150deg, #fffaf0 0%, #fdf0d6 100%);
  border-color: rgba(197, 140, 48, 0.22);
}

.mile--unlocked .mile__badge {
  background: var(--grad-honey);
  color: #7a4d10;
  box-shadow: 0 8px 16px -10px rgba(190, 132, 40, 0.6);
}

.mile--next {
  border-color: rgba(223, 91, 108, 0.32);
  background: linear-gradient(150deg, #fffaf8 0%, #fff0eb 100%);
}

.mile--next .mile__badge {
  background: var(--grad-brand);
  color: #fff8ee;
}

.mile__main {
  flex: 1;
  min-width: 0;
}

.mile__title {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.mile__title b {
  font-family: var(--font-serif);
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.4;
}

.mile__title span {
  flex-shrink: 0;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--honey-deep);
  white-space: nowrap;
}

.mile__main p {
  margin-top: 2px;
  font-size: 10.8px;
  line-height: 1.55;
  color: var(--muted);
}

.mile__main em {
  display: inline-flex;
  align-items: center;
  margin-top: 6px;
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.06);
  font-style: normal;
  font-size: 9.5px;
  color: var(--ink-3);
  line-height: 1.4;
}

.mile--unlocked .mile__main em {
  background: rgba(197, 140, 48, 0.14);
  color: var(--honey-deep);
}

.mile--next .mile__main em {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

/* 叮嘱 */
.tips {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 13px 13px 12px;
  border-radius: 22px;
  background: linear-gradient(150deg, #352016 0%, #2a1810 60%, #22130c 100%);
  color: #fff3e2;
  box-shadow: 0 22px 40px -26px rgba(44, 26, 17, 0.6);
}

.tips__text {
  flex: 1;
  min-width: 0;
}

.tips__text span {
  display: block;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: #f6c96d;
  margin-bottom: 4px;
}

.tips__text p {
  font-size: 11.8px;
  line-height: 1.7;
  color: rgba(255, 242, 228, 0.86);
  text-wrap: pretty;
}

/* 底部链接 */
.checkin-links {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 18px;
}

.checkin-links button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 13px;
  border-radius: 16px;
  background: rgba(255, 253, 249, 0.78);
  border: 1px solid var(--line);
  font-size: 11.5px;
  color: var(--ink-2);
}

.checkin-links span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.checkin-links span svg {
  color: var(--honey-deep);
}

.checkin-links button > svg {
  color: var(--faint);
  flex-shrink: 0;
}

.rules {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rules li {
  padding: 12px 13px;
  border-radius: 16px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.rules b {
  display: block;
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  margin-bottom: 3px;
}

.rules p {
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--ink-3);
}
</style>
