<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import PageGate from "@/components/PageGate.vue";
import PageHeader from "@/components/PageHeader.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api, isRemoteMode, remoteAuth } from "@/services";
import { toast } from "@/composables/useToast";
import { useRemoteAuthWatch } from "@/composables/useRemoteAuthWatch";
import type { CheckinOverview } from "@/services/types";

const router = useRouter();
const overview = ref<CheckinOverview | null>(null);
const loading = ref(true);
const checking = ref(false);
const rulesOpen = ref(false);

const loadError = ref("");
const loggedIn = ref(!isRemoteMode || remoteAuth.isLoggedIn());

const load = async () => {
  loading.value = true;
  loadError.value = "";
  loggedIn.value = !isRemoteMode || remoteAuth.isLoggedIn();
  try {
    overview.value = await api.getCheckinOverview();
  } catch (err) {
    overview.value = null;
    loadError.value = err instanceof Error ? err.message : "打卡数据加载失败";
  } finally {
    loading.value = false;
  }
};
onMounted(load);
useRemoteAuthWatch(load);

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
  if (!overview.value || checking.value || overview.value.status.todayChecked) return;
  checking.value = true;
  try {
    const result = await api.checkIn();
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
  } catch (err) {
    toast(err instanceof Error ? err.message : "打卡失败，请稍后再试", "warn");
  } finally {
    checking.value = false;
  }
};

const toggleTask = async (key: string) => {
  if (!overview.value) return;
  const result = await api.toggleCareTask(key);
  overview.value.tasks = overview.value.tasks.map((task) => ({
    ...task,
    done: result.done.includes(task.key),
  }));
};

const careDone = computed(() => overview.value?.tasks.filter((task) => task.done).length ?? 0);
</script>

<template>
  <view class="page checkin">
    <PageHeader title="养护打卡" eyebrow="21-Day Scalp Ritual" fallback="/profile">
      <template #right>
        <view class="checkin-rules" @tap="rulesOpen = true">规则</view>
      </template>
    </PageHeader>

    <view v-if="loading" class="checkin-skeleton page-pad">
      <view class="checkin-skeleton__hero"></view>
      <view class="checkin-skeleton__row"></view>
    </view>

    <view v-else-if="loadError" class="gate-slot">
      <PageGate
        :tone="loggedIn ? 'error' : 'auth'"
        :title="loggedIn ? '打卡数据暂时取不到' : '登录后开始 21 天养护'"
        :text="loadError"
        :action-text="loggedIn ? '重新加载' : '去个人中心登录'"
        @action="loggedIn ? load() : router.push('/profile')"
      />
    </view>

    <template v-else-if="overview && status">
      <!-- 主卡 -->
      <view class="page-pad">
        <view class="hero">
          <image class="hero__comb" src="/static/icons/decor-comb-white.png" mode="aspectFit" />

          <view class="hero__top">
            <view>
              <text class="eyebrow">Day by day, scalp in balance</text>
              <view class="hero__title display">21 天，把头皮<br />养回平衡。</view>
            </view>
            <BeeAvatar :size="52" ring float />
          </view>

          <view class="hero__day">
            <view class="hero__day-main">
              <text class="hero__day-label num">DAY</text>
              <text class="num">{{ String(status.displayDay).padStart(2, "0") }}</text>
              <text class="num">/ 21</text>
            </view>
            <view class="hero__streak">
              <HbIcon name="flame" :size="14"   />
              已连续 <text class="num">{{ status.streak }}</text> 天
              <text>·</text>
              累计打卡 <text class="num">{{ status.totalCheckins }}</text> 次
            </view>
          </view>

          <view class="hero__track">
            <text
              v-for="day in 21"
              :key="day"
              class="hero__cell"
              :class="{
                'is-done': day <= status.streak,
                'is-today': day === status.displayDay && !status.todayChecked,
                'is-flag': [7, 14, 21].includes(day),
              }"
            ></text>
          </view>
          <view class="hero__flags">
            <text :style="{ left: `${(7 / 21) * 100}%` }">7 天</text>
            <text :style="{ left: `${(14 / 21) * 100}%` }">14 天</text>
            <text :style="{ left: `${(21 / 21) * 100}%` }">21 天</text>
          </view>

          <view
            class="btn btn--primary btn--block hero__btn"
            :class="{ 'is-done': status.todayChecked }"
            :disabled="status.todayChecked || checking"
            @tap="handleCheckin"
          >
            <template v-if="status.todayChecked">
              <HbIcon name="check-circle2" :size="18"   />
              今日已打卡 · +{{ status.cycleDay === 7 ? 20 : status.cycleDay === 14 ? 30 : status.cycleDay === 21 ? 100 : 5 }} 蜜豆已入账
            </template>
            <template v-else>
              <HbIcon name="check" :size="17"   />
              {{ checking ? "打卡中…" : `完成今日打卡 · +${status.nextReward} 蜜豆` }}
            </template>
          </view>
          <view class="hero__hint">{{ checkinHint }}</view>
        </view>
      </view>

      <!-- 本周节奏 -->
      <view class="page-pad checkin-sec">
        <view class="week">
          <view class="week__head">
            <view class="display">最近 7 天</view>
            <text><text class="week__dot week__dot--done"></text>已打卡<text class="week__dot week__dot--today"></text>今天</text>
          </view>
          <view class="week__grid">
            <view
              v-for="day in status.week"
              :key="day.date"
              class="week__day"
              :class="{ 'is-done': day.checked, 'is-today': day.isToday }"
            >
              <text>{{ day.weekday }}</text>
              <text class="num">{{ Number(day.date.slice(-2)) }}</text>
              <text>
                <HbIcon name="check" v-if="day.checked" :size="11"   />
              </text>
            </view>
          </view>
        </view>
      </view>

      <!-- 今日洗护清单 -->
      <view class="page-pad checkin-sec">
        <view class="sechead">
          <view>
            <text class="eyebrow">Today's care</text>
            <view class="display">今日洗护清单</view>
          </view>
          <text class="sechead__count num">{{ careDone }} / {{ overview.tasks.length }}</text>
        </view>
        <view class="tasks">
          <view
            v-for="task in overview.tasks"
            :key="task.key"
            class="task"
            :class="{ 'is-done': task.done }"
            @tap="toggleTask(task.key)"
          >
            <text class="task__box"><HbIcon name="check" v-if="task.done" :size="13"   /></text>
            <text class="task__text">
              <text>{{ task.label }}</text>
              <text>{{ task.hint }}</text>
            </text>
            <text class="task__state">{{ task.done ? "已完成" : "待完成" }}</text>
          </view>
        </view>
        <view class="tasks__note">
          <HbIcon name="sparkles" :size="12"   />
          清单是给自己的温柔提醒，不影响打卡与蜜豆发放。
          <text v-if="isRemoteMode">远端模式下勾选只保存在本机，服务端暂未提供洗护清单接口。</text>
        </view>
      </view>

      <!-- 阶段权益 -->
      <view class="page-pad checkin-sec">
        <view class="sechead">
          <view>
            <text class="eyebrow">Milestones</text>
            <view class="display">三枚阶段小勋章</view>
          </view>
        </view>
        <view class="miles">
          <view
            v-for="item in status.milestones"
            :key="item.day"
            class="mile"
            :class="`mile--${milestoneState(item.day)}`"
          >
            <view class="mile__badge">
              <HbIcon name="award" v-if="milestoneState(item.day) === 'unlocked'" :size="20"   />
              <HbIcon name="sparkles" v-else-if="milestoneState(item.day) === 'next'" :size="20"   />
              <HbIcon name="lock" v-else :size="18"   />
            </view>
            <view class="mile__main">
              <view class="mile__title">
                <text>第 {{ item.day }} 天 · {{ item.title }}</text>
                <text class="num">+{{ item.reward }} 蜜豆</text>
              </view>
              <view>{{ item.desc }}</view>
              <text v-if="milestoneState(item.day) === 'unlocked'">已解锁 · 可在下方叮嘱与历史报告中查看</text>
              <text v-else-if="milestoneState(item.day) === 'next'">今天打卡即可解锁</text>
              <text v-else>还差 {{ Math.max(item.day - status.streak, 0) }} 天</text>
            </view>
          </view>
        </view>
      </view>

      <!-- 今日叮嘱 -->
      <view class="page-pad checkin-sec">
        <view class="tips">
          <BeeAvatar :size="42" ring />
          <view class="tips__text">
            <text>小蜜的今日叮嘱</text>
            <view>{{ overview.todayTip }}</view>
          </view>
        </view>
      </view>

      <!-- 底部链接 -->
      <view class="checkin-links page-pad">
        <view @tap="router.push('/history')">
          <text><HbIcon name="refresh-cw" :size="15"   /> 去历史报告看趋势变化</text>
          <HbIcon name="chevron-right" :size="16"   />
        </view>
        <view @tap="router.push('/advisor')">
          <text><HbIcon name="sparkles" :size="15"   /> 问问小蜜，这周怎么安排</text>
          <HbIcon name="arrow-right" :size="15"   />
        </view>
      </view>
    </template>

    <!-- 规则 -->
    <SheetModal v-model="rulesOpen" title="打卡规则" sub="简单、透明，不制造焦虑">
      <view class="rules">
        <view><text>01 · 每日一次</text><view>每个自然日可打卡 1 次，按北京时间 00:00 更新日期。</view></view>
        <view><text>02 · 连续与周期</text><view>连续打卡 21 天为一个周期；中断后连续天数重新计算，已解锁的阶段权益仍会保留。</view></view>
        <view><text>03 · 蜜豆奖励</text><view>每日基础 +5 蜜豆，第 7 天 +20、第 14 天 +30、第 21 天 +100；每个周期的阶段奖励只发放一次。</view></view>
        <view><text>04 · 权益说明</text><view>阶段建议与复盘模板用于日常护理参考，不构成医疗诊断；蜜豆抵扣规则以官方活动页为准。</view></view>
      </view>
    </SheetModal>
  </view>
</template>

<style scoped>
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
  font-size: 30px;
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

.hero__btn {
  position: relative;
  margin-top: 8px;
  min-height: 50px;
  font-size: 14px;
  gap: 6px;
}

.hero__btn.is-done {
  background: rgba(255, 253, 248, 0.86);
  color: var(--sage-deep);
  box-shadow: inset 0 0 0 1px rgba(94, 138, 106, 0.22);
  opacity: 1;
}

.hero__hint {
  position: relative;
  margin-top: 9px;
  text-align: center;
  font-size: 10.5px;
  line-height: 1.5;
  color: rgba(92, 66, 38, 0.72);

}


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

}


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

