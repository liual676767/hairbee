<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { PlanDay, PlanDetail, PlansPayload } from '../types'
import { formatDateCN } from '../utils/format'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref<PlansPayload | null>(null)
const creating = ref(false)
const formError = ref('')
const selectedDay = ref<PlanDay | null>(null)
const dayModalOpen = ref(false)
const titleTouched = ref(false)

const GOALS = [
  { value: 'oil_control', label: '控油清爽', icon: 'wave' },
  { value: 'anti_dandruff', label: '去屑舒缓', icon: 'sparkle' },
  { value: 'hair_loss_care', label: '减少掉发', icon: 'sprout' },
  { value: 'repair_damage', label: '修护受损', icon: 'honey' },
  { value: 'scalp_soothing', label: '敏感头皮维稳', icon: 'leaf' },
  { value: 'hairline', label: '发际线养护', icon: 'target' },
]

const form = reactive({ title: '21 天控油清爽计划', goal: 'oil_control' })
const plan = computed<PlanDetail | null>(() => data.value?.active_plan || null)
const history = computed(() => data.value?.history || [])

const stateLabels: Record<string, string> = {
  done: '已完成',
  today: '今天',
  missed: '未打卡',
  upcoming: '待开始',
}

function selectGoal(value: string) {
  form.goal = value
  if (!titleTouched.value) {
    const found = GOALS.find((g) => g.value === value)
    form.title = `21 天${found?.label || ''}计划`
  }
}

function onTitleInput() {
  titleTouched.value = true
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.plans()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function createPlan() {
  if (creating.value) return
  formError.value = ''
  const title = form.title.trim()
  if (!title) {
    formError.value = '请填写计划名称'
    return
  }
  if (title.length > 30) {
    formError.value = '计划名称最多 30 个字'
    return
  }
  creating.value = true
  try {
    const res = await ucApi.createPlan({ title, goal: form.goal })
    toast(res.message)
    titleTouched.value = false
    form.title = '21 天控油清爽计划'
    form.goal = 'oil_control'
    await load()
  } catch (e) {
    formError.value = errorText(e)
  } finally {
    creating.value = false
  }
}

function openDay(day: PlanDay) {
  selectedDay.value = day
  dayModalOpen.value = true
}

function dayIcon(state: string): string {
  if (state === 'done') return 'check'
  if (state === 'today') return 'sparkle'
  if (state === 'missed') return 'minus'
  return ''
}

onMounted(load)
</script>

<template>
  <main class="page with-nav">
    <PageHeader title="21 天养护计划" subtitle="每天一个小任务，把养护变成习惯" :back="false">
      <template #right>
        <button type="button" class="btn btn-soft btn-sm" data-testid="plan-refresh-btn" @click="load">
          <AppIcon name="refresh" :size="15" />刷新
        </button>
      </template>
    </PageHeader>

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error || !data" :message="error || '加载失败'" @retry="load" />
      <template v-else>
        <!-- 进行中的计划 -->
        <template v-if="plan">
          <section class="plan-hero" data-testid="plan-hero">
            <div class="between" style="align-items: flex-start">
              <div class="grow">
                <div class="row wrap" style="gap: 6px">
                  <span class="hero-chip">{{ plan.goal_label }}</span>
                  <span class="hero-chip">{{ plan.status_label }}</span>
                </div>
                <h1 class="plan-name display-title">{{ plan.title }}</h1>
                <p class="plan-dates">{{ formatDateCN(plan.start_date) }} — {{ formatDateCN(plan.end_date) }}</p>
              </div>
              <div class="day-badge">
                <span class="tiny">第</span>
                <span class="day-big num" data-testid="plan-current-day">{{ plan.current_day }}</span>
                <span class="tiny">/ 21 天</span>
              </div>
            </div>
            <div class="plan-progress">
              <div class="between tiny" style="margin-bottom: 6px; color: rgba(255, 238, 212, 0.78)">
                <span>已完成 {{ plan.completed_days }} 天</span>
                <span class="num">{{ plan.progress_percent }}%</span>
              </div>
              <div class="progress-track" style="background: rgba(255, 244, 228, 0.16)">
                <div class="progress-bar" :style="{ width: `${plan.progress_percent}%`, background: 'linear-gradient(90deg,#ffe0a3,#f0b44e)' }" />
              </div>
            </div>
          </section>

          <section class="today-card" v-if="plan.today_task" data-testid="plan-today-card">
            <div class="between" style="align-items: flex-start">
              <div class="row-top grow">
                <span class="today-no num">{{ plan.today_task.day_number }}</span>
                <div class="grow">
                  <div class="tiny muted">今日任务 · {{ plan.today_task.points }} 蜜豆</div>
                  <h2 class="today-title">{{ plan.today_task.title }}</h2>
                  <p class="today-desc">{{ plan.today_task.description }}</p>
                </div>
              </div>
            </div>
            <div class="row" style="margin-top: 13px; gap: 8px">
              <button
                type="button"
                class="btn grow"
                :class="plan.today_checked ? 'btn-soft' : 'btn-primary'"
                data-testid="plan-today-btn"
                @click="router.push('/checkin')"
              >
                <AppIcon :name="plan.today_checked ? 'check-circle' : 'check'" :size="16" />
                {{ plan.today_checked ? '今日已打卡 · 查看打卡页' : '去完成今日打卡' }}
              </button>
              <button type="button" class="btn btn-outline" data-testid="plan-calendar-btn" @click="router.push('/calendar')">
                <AppIcon name="calendar" :size="16" />日历
              </button>
            </div>
          </section>

          <section class="section">
            <div class="section-head">
              <h2>21 天全览</h2>
              <span class="tiny muted">点击任意一天查看任务详情</span>
            </div>
            <div class="card day-grid-card">
              <div class="day-grid">
                <button
                  v-for="day in plan.days"
                  :key="day.day_number"
                  type="button"
                  class="day-cell"
                  :class="day.state"
                  :aria-label="`第 ${day.day_number} 天 ${day.title}，${stateLabels[day.state]}`"
                  :data-testid="`plan-day-${day.day_number}`"
                  @click="openDay(day)"
                >
                  <span class="cell-top">
                    <span class="cell-num num">{{ day.day_number }}</span>
                    <AppIcon v-if="day.state === 'done'" name="check" :size="11" :stroke="2.4" />
                    <AppIcon v-else-if="day.state === 'today'" name="sparkle" :size="11" />
                  </span>
                  <span class="cell-date">{{ day.date.slice(5).replace('-', '/') }}</span>
                </button>
              </div>
              <div class="legend">
                <span><i class="lg done" />已完成</span>
                <span><i class="lg today" />今天</span>
                <span><i class="lg missed" />未打卡</span>
                <span><i class="lg upcoming" />待开始</span>
              </div>
            </div>
          </section>

          <section class="unconfigured-box" style="margin-top: 14px">
            <span class="icon-tile"><AppIcon name="info" :size="19" /></span>
            <div>
              <h4>计划说明</h4>
              <p>每个自然日仅可打卡一次，打卡 +5 蜜豆并点亮当天任务；漏打卡不会补扣积分，但连续打卡天数会从下一次重新计算。连续 3 / 7 / 14 / 21 天奖励每档仅可领取一次。</p>
            </div>
          </section>
        </template>

        <!-- 创建新计划 -->
        <template v-else>
          <section class="new-hero">
            <span class="new-icon"><AppIcon name="target" :size="26" /></span>
            <h1 class="display-title">开启你的 21 天养护计划</h1>
            <p>选一个最想改善的目标，每天完成一个 5 分钟小任务。从温和清洁、头皮舒缓到强韧巩固，三周养成看得见的养护习惯。</p>
            <div class="new-steps">
              <span><b>01</b>制定目标</span>
              <span><b>02</b>每日打卡</span>
              <span><b>03</b>对比趋势</span>
            </div>
          </section>

          <section class="card" style="margin-top: 14px">
            <div class="field">
              <label for="plan-title">计划名称</label>
              <input
                id="plan-title"
                v-model="form.title"
                class="input"
                maxlength="30"
                placeholder="给这段养护旅程起个名字"
                data-testid="plan-title-input"
                @input="onTitleInput"
              />
              <span class="form-hint">{{ form.title.length }}/30</span>
            </div>
            <div class="field" style="margin-top: 12px">
              <label>养护目标</label>
              <div class="goal-grid">
                <button
                  v-for="g in GOALS"
                  :key="g.value"
                  type="button"
                  class="goal-card"
                  :class="{ active: form.goal === g.value }"
                  :data-testid="`plan-goal-${g.value}`"
                  @click="selectGoal(g.value)"
                >
                  <AppIcon :name="g.icon" :size="19" />
                  <span>{{ g.label }}</span>
                </button>
              </div>
            </div>
            <div class="plan-start-note">
              <AppIcon name="calendar" :size="16" />
              <span>{{ data.today }} 开始，共 21 天；今天打卡即点亮第 1 天。</span>
            </div>
            <p v-if="formError" class="form-error" role="alert" style="margin-top: 10px" data-testid="plan-error">{{ formError }}</p>
            <button
              type="button"
              class="btn btn-primary btn-lg btn-block"
              style="margin-top: 14px"
              :disabled="creating"
              data-testid="plan-create-submit"
              @click="createPlan"
            >
              <AppIcon name="sparkle" :size="17" />{{ creating ? '正在开启…' : '开启 21 天养护计划' }}
            </button>
          </section>
        </template>

        <!-- 历史计划 -->
        <section v-if="history.length" class="section">
          <div class="section-head"><h2>历史计划</h2><span class="tiny muted">共 {{ history.length }} 期</span></div>
          <div class="stack-sm">
            <article v-for="item in history" :key="item.id" class="history-card" :data-testid="`history-plan-${item.id}`">
              <div class="between">
                <div class="grow">
                  <div class="row wrap" style="gap: 6px">
                    <span class="tag" :class="item.status === 'completed' ? 'tag-success' : 'tag-muted'">{{ item.status_label }}</span>
                    <span class="tiny muted">{{ item.goal_label }} · {{ formatDateCN(item.start_date, false) }} 起</span>
                  </div>
                  <h3 style="margin-top: 5px; font-size: 14.5px; font-weight: 700">{{ item.title }}</h3>
                </div>
                <div style="text-align: right">
                  <div class="num" style="font-size: 21px; font-weight: 700">{{ item.completed_days }}<span class="tiny muted">/21 天</span></div>
                  <div class="tiny muted">完成打卡</div>
                </div>
              </div>
              <div class="progress-track" style="margin-top: 10px"><div class="progress-bar" :style="{ width: `${item.progress_percent}%` }" /></div>
            </article>
          </div>
        </section>

        <!-- 新用户也给出连续奖励与日历入口 -->
        <div v-if="!plan" class="row" style="gap: 8px; margin-top: 16px">
          <button type="button" class="btn btn-soft btn-sm grow" @click="router.push('/calendar')"><AppIcon name="calendar" :size="15" />打卡日历</button>
          <button type="button" class="btn btn-soft btn-sm grow" @click="router.push('/rewards')"><AppIcon name="medal" :size="15" />连续打卡奖励</button>
        </div>
      </template>
    </div>

    <AppModal v-model="dayModalOpen" :title="selectedDay ? `第 ${selectedDay.day_number} 天 · ${selectedDay.title}` : '任务详情'" :subtitle="selectedDay ? `${selectedDay.date} · ${selectedDay.points} 蜜豆` : ''">
      <template v-if="selectedDay">
        <div class="row" style="gap: 6px; margin-bottom: 10px">
          <span class="tag" :class="selectedDay.state === 'done' ? 'tag-success' : selectedDay.state === 'today' ? 'tag-primary' : selectedDay.state === 'missed' ? 'tag-muted' : 'tag-warn'">
            {{ stateLabels[selectedDay.state] }}
          </span>
          <span class="tag tag-muted">{{ selectedDay.category === 'cleanse' ? '清洁习惯' : selectedDay.category === 'soothe' ? '头皮舒缓' : '强韧巩固' }}</span>
        </div>
        <p class="ink-2" style="font-size: 13.5px; line-height: 1.75">{{ selectedDay.description }}</p>
        <div v-if="selectedDay.state === 'done' && selectedDay.note" class="unconfigured-box" style="margin-top: 12px">
          <span class="icon-tile sage"><AppIcon name="edit" :size="18" /></span>
          <div>
            <h4>我的打卡备注</h4>
            <p>{{ selectedDay.note }}</p>
          </div>
        </div>
        <p v-if="selectedDay.state === 'today'" class="form-hint" style="margin-top: 10px">这一天就是今天，完成打卡后会自动点亮。</p>
        <p v-else-if="selectedDay.state === 'upcoming'" class="form-hint" style="margin-top: 10px">还没到这一天，先保持节奏，当天再来完成。</p>
        <p v-else-if="selectedDay.state === 'missed'" class="form-hint" style="margin-top: 10px">这一天未打卡。漏打卡无法补记，继续完成今天的任务即可。</p>
      </template>
      <template #footer>
        <button type="button" class="btn btn-dark btn-block" @click="dayModalOpen = false">知道了</button>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.plan-hero {
  padding: 18px 16px 17px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 94% 4%, rgba(244, 188, 99, 0.44), transparent 42%),
    linear-gradient(148deg, #3c2a21, #5b3b28);
  color: #fff4e4;
  box-shadow: var(--shadow-md);
}

.hero-chip {
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  background: rgba(255, 243, 225, 0.14);
  border: 1px solid rgba(255, 231, 195, 0.18);
  color: #ffe8c5;
}

.plan-name {
  margin-top: 9px;
  font-size: 22px;
  font-weight: 700;
  line-height: 1.35;
}

.plan-dates {
  margin-top: 6px;
  font-size: 11.5px;
  color: rgba(255, 235, 208, 0.64);
}

.day-badge {
  display: flex;
  align-items: baseline;
  gap: 2px;
  flex-shrink: 0;
  padding: 8px 11px;
  border-radius: 16px;
  background: rgba(255, 243, 224, 0.12);
  border: 1px solid rgba(255, 228, 186, 0.2);
  color: rgba(255, 235, 208, 0.76);
}

.day-big {
  font-size: 25px;
  font-weight: 700;
  color: #ffe1a6;
  line-height: 1;
}

.plan-progress {
  margin-top: 16px;
}

.today-card {
  margin-top: 14px;
  padding: 15px;
  border-radius: 23px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.today-no {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  flex-shrink: 0;
  border-radius: 13px;
  background: var(--primary-soft);
  color: var(--primary-deep);
  font-size: 16px;
  font-weight: 700;
}

.today-title {
  margin-top: 2px;
  font-size: 16px;
  font-weight: 700;
  line-height: 1.4;
}

.today-desc {
  margin-top: 4px;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--ink-2);
}

.day-grid-card {
  padding: 13px 12px 11px;
}

.day-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 6px;
}

.day-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  aspect-ratio: 1 / 1.08;
  padding: 3px 0;
  border-radius: 13px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  color: var(--muted);
  transition: transform 0.12s ease;
}

.day-cell:active {
  transform: scale(0.94);
}

.cell-top {
  display: flex;
  align-items: center;
  gap: 1px;
  line-height: 1;
}

.cell-num {
  font-size: 14px;
  font-weight: 700;
}

.cell-date {
  font-size: 8.5px;
  opacity: 0.75;
}

.day-cell.done {
  border-color: transparent;
  background: linear-gradient(150deg, #e8b35a, #d18b34);
  color: #fffaf0;
  box-shadow: 0 4px 10px rgba(196, 127, 42, 0.24);
}

.day-cell.today {
  border: 1.5px dashed var(--primary);
  background: #fff5e3;
  color: #9d641c;
}

.day-cell.missed {
  background: #f1ebe3;
  color: #a9998c;
}

.day-cell.upcoming {
  background: #fbf7f1;
  color: #a79688;
}

.legend {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 11px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
  font-size: 10.5px;
  color: var(--muted);
}

.legend span {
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

.lg.done { background: #dfa044; }
.lg.today { background: #fff0d4; border: 1px dashed var(--primary); }
.lg.missed { background: #e6ddd2; }
.lg.upcoming { background: #fbf7f1; border: 1px solid var(--line-strong); }

.new-hero {
  padding: 20px 18px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 4%, rgba(244, 189, 102, 0.34), transparent 42%),
    linear-gradient(150deg, #fffaf3, #fdf3e3);
  border: 1px solid rgba(224, 181, 113, 0.28);
  box-shadow: var(--shadow-sm);
}

.new-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 50px;
  height: 50px;
  border-radius: 17px;
  background: linear-gradient(140deg, #ffe3ae, #f2bd61);
  color: #855419;
  margin-bottom: 12px;
}

.new-hero h1 {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.35;
}

.new-hero p {
  margin-top: 8px;
  font-size: 12.5px;
  line-height: 1.75;
  color: var(--ink-2);
}

.new-steps {
  display: flex;
  gap: 8px;
  margin-top: 14px;
}

.new-steps span {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 7px 8px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid rgba(190, 144, 78, 0.16);
  font-size: 11px;
  color: var(--ink-2);
  font-weight: 600;
}

.new-steps b {
  color: var(--primary-deep);
  font-size: 10px;
}

.goal-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
}

.goal-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px 12px;
  border-radius: 15px;
  border: 1px solid var(--line-strong);
  background: var(--surface);
  color: var(--ink-2);
  font-size: 13px;
  font-weight: 600;
  text-align: left;
  transition: all 0.15s ease;
}

.goal-card.active {
  border-color: transparent;
  background: #3b2a21;
  color: #fff6e8;
  box-shadow: 0 6px 14px rgba(59, 42, 33, 0.2);
}

.plan-start-note {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 13px;
  padding: 9px 11px;
  border-radius: 13px;
  background: var(--surface-2);
  font-size: 11.5px;
  color: var(--ink-2);
}

.history-card {
  padding: 14px;
  border-radius: 20px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
}
</style>
