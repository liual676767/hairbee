<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import type { CalendarDay, CalendarPayload } from '../types'
import { formatDateCN, monthLabel, shiftMonth } from '../utils/format'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref<CalendarPayload | null>(null)
const selectedDay = ref<CalendarDay | null>(null)
const dayOpen = ref(false)

const WEEK_HEAD = ['一', '二', '三', '四', '五', '六', '日']

const blanks = computed(() => (data.value ? Array.from({ length: data.value.first_weekday }, (_, i) => i) : []))
const isCurrentMonth = computed(() => {
  if (!data.value) return true
  const today = new Date(`${data.value.today}T00:00:00`)
  return today.getFullYear() === data.value.year && today.getMonth() + 1 === data.value.month
})

async function loadMonth(year: number, month: number) {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.calendar(year, month)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function move(delta: number) {
  if (!data.value) return
  const next = shiftMonth(data.value.year, data.value.month, delta)
  if (next.year < 2000 || next.year > 2100) return
  loadMonth(next.year, next.month)
}

function backToCurrent() {
  if (!data.value) return
  const today = new Date(`${data.value.today}T00:00:00`)
  loadMonth(today.getFullYear(), today.getMonth() + 1)
}

function openDay(day: CalendarDay) {
  selectedDay.value = day
  dayOpen.value = true
}

function dayState(day: CalendarDay): string {
  if (day.checked) return 'checked'
  if (day.is_today) return 'today'
  if (day.is_future) return 'future'
  return 'missed'
}

function dayStateLabel(day: CalendarDay): string {
  if (day.checked) return '已打卡'
  if (day.is_today) return '今天 · 待打卡'
  if (day.is_future) return '尚未到来'
  return '未打卡'
}

onMounted(() => {
  const now = new Date()
  loadMonth(now.getFullYear(), now.getMonth() + 1)
})
</script>

<template>
  <main class="page">
    <PageHeader title="打卡日历" :subtitle="data ? `${monthLabel(data.year, data.month)} · 已打卡 ${data.checked_days} 天` : '每一天的坚持都算数'" />

    <div class="body-pad">
      <div v-if="loading && !data"><LoadingBlock :rows="2" /></div>
      <ErrorBlock v-else-if="error && !data" :message="error" @retry="backToCurrent" />
      <template v-else-if="data">
        <section class="cal-summary">
          <div class="summary-main">
            <div class="tiny" style="color: rgba(255, 238, 212, 0.7)">本月打卡</div>
            <div class="summary-count"><span class="num" data-testid="calendar-checked-count">{{ data.checked_days }}</span> 天</div>
            <div class="tiny" style="color: rgba(255, 238, 212, 0.68)">当月累计获得 <strong class="num" data-testid="calendar-points" style="color: #ffe1a6">{{ data.total_points }}</strong> 蜜豆</div>
          </div>
          <div class="cal-badge">
            <AppIcon name="calendar" :size="24" />
            <span>{{ data.year }}</span>
          </div>
        </section>

        <section class="card calendar-card">
          <div class="cal-nav">
            <button type="button" class="cal-arrow" aria-label="上个月" data-testid="calendar-prev" @click="move(-1)">
              <AppIcon name="chevron-left" :size="18" />
            </button>
            <div class="cal-title" data-testid="calendar-month-label">{{ monthLabel(data.year, data.month) }}</div>
            <button type="button" class="cal-arrow" aria-label="下个月" data-testid="calendar-next" @click="move(1)">
              <AppIcon name="chevron-right" :size="18" />
            </button>
          </div>

          <div class="week-head">
            <span v-for="w in WEEK_HEAD" :key="w">{{ w }}</span>
          </div>
          <div class="cal-grid">
            <span v-for="b in blanks" :key="`blank-${b}`" class="cal-blank" />
            <button
              v-for="day in data.days"
              :key="day.date"
              type="button"
              class="cal-day"
              :class="dayState(day)"
              :aria-label="`${day.date} ${dayStateLabel(day)}`"
              :data-testid="`calendar-day-${day.date}`"
              @click="openDay(day)"
            >
              <span class="cal-num num">{{ day.day }}</span>
              <span v-if="day.checked" class="cal-mark"><AppIcon name="check" :size="10" :stroke="2.6" /></span>
              <span v-else-if="day.is_today" class="cal-today-dot" />
              <span v-if="day.checked && day.plan_day" class="cal-plan-day">D{{ day.plan_day }}</span>
            </button>
          </div>

          <div class="cal-legend">
            <span><i class="lg checked" />已打卡</span>
            <span><i class="lg today" />今天</span>
            <span><i class="lg missed" />未打卡</span>
            <span><i class="lg future" />未来</span>
          </div>

          <p v-if="error" class="form-error" style="margin-top: 10px">{{ error }}</p>
          <button v-if="!isCurrentMonth" type="button" class="btn btn-soft btn-sm btn-block" style="margin-top: 12px" data-testid="calendar-today" @click="backToCurrent">
            回到本月
          </button>
        </section>

        <div class="row" style="gap: 8px; margin-top: 14px">
          <button type="button" class="btn btn-primary grow" data-testid="calendar-goto-checkin" @click="router.push('/checkin')">
            <AppIcon name="check-circle" :size="16" />去打卡
          </button>
          <button type="button" class="btn btn-soft grow" data-testid="calendar-goto-rewards" @click="router.push('/rewards')">
            <AppIcon name="medal" :size="16" />连续奖励
          </button>
        </div>
        <p class="form-hint center" style="margin-top: 14px">日历数据实时读取自你的每日打卡记录；点击任意日期可查看当天详情。</p>
      </template>
    </div>

    <AppModal v-model="dayOpen" :title="selectedDay ? formatDateCN(selectedDay.date) : '打卡详情'" :subtitle="selectedDay ? dayStateLabel(selectedDay) : ''">
      <template v-if="selectedDay">
        <div v-if="selectedDay.checked" class="stack-sm">
          <div class="unconfigured-box">
            <span class="icon-tile" style="background: #edf5e9; color: #51795a"><AppIcon name="check-circle" :size="20" /></span>
            <div>
              <h4>已打卡 · 蜜豆 +{{ selectedDay.points }}</h4>
              <p v-if="selectedDay.plan_day">这是 21 天养护计划的第 {{ selectedDay.plan_day }} 天。</p>
              <p v-else>当天完成了每日打卡，未关联养护计划。</p>
            </div>
          </div>
          <div v-if="selectedDay.note" class="card card-soft card-tight">
            <div class="tiny muted">当天备注</div>
            <p style="margin-top: 3px; font-size: 13px; line-height: 1.65">{{ selectedDay.note }}</p>
          </div>
        </div>
        <div v-else class="empty" style="padding: 18px 8px">
          <span class="empty-icon"><AppIcon :name="selectedDay.is_future ? 'clock' : 'calendar'" :size="24" /></span>
          <h3>{{ selectedDay.is_today ? '今天还没有打卡' : selectedDay.is_future ? '这一天还没到来' : '这一天没有打卡记录' }}</h3>
          <p v-if="selectedDay.is_today">完成今天的打卡即可点亮这个日期。</p>
          <p v-else-if="selectedDay.is_future">先保持节奏，到当天再来完成打卡。</p>
          <p v-else>漏打卡无法补记，继续完成今天的任务，连续打卡天数会重新累计。</p>
        </div>
      </template>
      <template #footer>
        <button v-if="selectedDay?.is_today && !selectedDay.checked" type="button" class="btn btn-primary btn-block" @click="dayOpen = false; router.push('/checkin')">去打卡</button>
        <button v-else type="button" class="btn btn-dark btn-block" @click="dayOpen = false">知道了</button>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.cal-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px;
  border-radius: 24px;
  background:
    radial-gradient(circle at 92% 8%, rgba(245, 190, 100, 0.44), transparent 42%),
    linear-gradient(148deg, #3b2920, #593a28);
  color: #fff4e3;
  box-shadow: var(--shadow-md);
}

.summary-count {
  font-size: 14px;
  color: rgba(255, 236, 210, 0.8);
  margin: 2px 0 4px;
}

.summary-count span {
  font-size: 36px;
  font-weight: 700;
  line-height: 1.1;
  color: #ffe1a6;
}

.cal-badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 10px 12px;
  border-radius: 18px;
  background: rgba(255, 241, 218, 0.12);
  border: 1px solid rgba(255, 229, 188, 0.2);
  color: #ffe2ae;
  font-size: 12px;
  font-weight: 700;
}

.calendar-card {
  margin-top: 14px;
  padding: 15px 13px 13px;
}

.cal-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.cal-arrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: 1px solid var(--line);
  background: var(--surface-2);
  color: var(--ink-2);
}

.cal-title {
  font-size: 15px;
  font-weight: 700;
}

.week-head {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
  margin-bottom: 6px;
  text-align: center;
  font-size: 11px;
  color: var(--muted);
}

.cal-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 5px;
}

.cal-blank {
  aspect-ratio: 1 / 1.1;
}

.cal-day {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  aspect-ratio: 1 / 1.1;
  padding: 2px;
  border-radius: 13px;
  border: 1px solid transparent;
  background: var(--surface-2);
  color: var(--ink-2);
  transition: transform 0.12s ease;
}

.cal-day:active {
  transform: scale(0.94);
}

.cal-num {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.1;
}

.cal-day.checked {
  background: linear-gradient(150deg, #e8b45b, #d18a33);
  color: #fffaf0;
  box-shadow: 0 4px 10px rgba(194, 125, 41, 0.25);
}

.cal-day.today {
  border: 1.5px dashed var(--primary);
  background: #fff5e3;
  color: #98601a;
}

.cal-day.missed {
  background: #f5f0e9;
  color: #b3a395;
}

.cal-day.future {
  background: #fcf9f5;
  color: #c2b5a9;
}

.cal-mark {
  position: absolute;
  top: 2px;
  right: 2px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: rgba(255, 252, 245, 0.9);
  color: #b97725;
}

.cal-today-dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--primary);
}

.cal-plan-day {
  font-size: 8px;
  line-height: 1;
  opacity: 0.82;
}

.cal-legend {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
  font-size: 10.5px;
  color: var(--muted);
}

.cal-legend span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.lg {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 4px;
}

.lg.checked { background: #dfa044; }
.lg.today { background: #fff0d4; border: 1px dashed var(--primary); }
.lg.missed { background: #ece4da; }
.lg.future { background: #fcf9f5; border: 1px solid var(--line-strong); }
</style>
