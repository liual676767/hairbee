<script setup lang="ts">
import { Check, ChevronRight } from "lucide-vue-next";
import type { CheckinStatus } from "@/types";

withDefaults(
  defineProps<{
    checkin: CheckinStatus;
    stageText: string;
    checking?: boolean;
  }>(),
  { checking: false },
);

const emit = defineEmits<{
  (e: "checkin"): void;
  (e: "open"): void;
}>();
</script>

<template>
  <div class="checkin" :class="{ 'is-done': checkin.todayChecked }">
    <div class="checkin__head">
      <div class="checkin__titles">
        <h3 class="checkin__title">21 天养护打卡</h3>
        <p class="checkin__sub">
          {{ checkin.todayChecked ? "今日已完成" : `已连续 ${checkin.streak} 天` }} · 当前第
          <b class="num">{{ checkin.displayDay }}</b> / 21 天
        </p>
      </div>
      <div class="checkin__reward">
        <b class="num">+{{ checkin.nextReward }}</b>
        <span>{{ checkin.todayChecked ? "明日蜜豆" : "下次蜜豆" }}</span>
      </div>
    </div>

    <div class="checkin__track" aria-hidden="true">
      <span
        v-for="day in 21"
        :key="day"
        class="checkin__cell"
        :class="{
          'is-done': day <= checkin.displayDay - Number(!checkin.todayChecked),
          'is-today': day === checkin.displayDay && !checkin.todayChecked,
          'is-flag': [7, 14, 21].includes(day),
        }"
      ></span>
    </div>

    <div class="checkin__foot">
      <button type="button" class="checkin__stage" @click="emit('open')">
        <span>{{ stageText }}</span>
        <ChevronRight :size="13" :stroke-width="2" />
      </button>
      <button
        type="button"
        class="btn btn--primary btn--sm checkin__btn"
        :class="{ 'is-done': checkin.todayChecked }"
        :disabled="checkin.todayChecked || checking"
        @click="emit('checkin')"
      >
        <Check v-if="checkin.todayChecked" :size="14" :stroke-width="2.8" />
        {{ checkin.todayChecked ? "今日已打卡" : checking ? "打卡中…" : "立即打卡" }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.checkin {
  padding: 15px 15px 14px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 26px;
  box-shadow: var(--shadow-1);
}

.checkin.is-done {
  background: var(--hb-gradient-honey);
  border-color: var(--hb-accent-soft);
}

.checkin__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.checkin__titles {
  min-width: 0;
}

.checkin__title {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--ink);
  letter-spacing: 0.01em;
  white-space: nowrap;
}

.checkin__sub {
  margin-top: 5px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
  white-space: nowrap;
}

.checkin__sub b {
  color: var(--ink);
  font-weight: 700;
  font-size: 12px;
}

.checkin__reward {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-width: 62px;
  padding: 6px 9px 5px;
  border-radius: 14px;
  background: var(--honey-soft);
  line-height: 1.15;
}

.checkin__reward b {
  font-size: 19px;
  font-weight: 700;
  color: var(--honey-deep);
}

.checkin__reward span {
  margin-top: 2px;
  font-size: 9px;
  color: var(--honey-deep);
  white-space: nowrap;
}

.checkin__track {
  display: flex;
  gap: 4px;
  margin-top: 14px;
}

.checkin__cell {
  flex: 1;
  height: 5px;
  border-radius: 999px;
  background: var(--hb-line);
  transition: background 0.3s ease;
}

.checkin__cell.is-flag {
  background: var(--hb-accent-soft);
}

.checkin__cell.is-done {
  background: var(--hb-accent);
}

.checkin__cell.is-today {
  background: var(--rose);
  box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.16);
}

.checkin__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 13px;
}

.checkin__stage {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  min-width: 0;
  font-size: 10.8px;
  color: var(--muted);
  text-align: left;
  background: none;
  border: none;
  padding: 0;
}

.checkin__stage span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.checkin__stage svg {
  flex-shrink: 0;
  color: var(--faint);
}

.checkin__btn {
  flex-shrink: 0;
  min-height: 42px;
  padding: 0 20px;
  font-size: 13px;
  letter-spacing: 0.04em;
}

.checkin__btn.is-done {
  background: var(--surface-3);
  color: var(--ink-3);
  box-shadow: none;
  opacity: 1;
}
</style>
