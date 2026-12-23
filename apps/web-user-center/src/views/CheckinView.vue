<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { CheckinTodayPayload } from '../types'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref<CheckinTodayPayload | null>(null)
const note = ref('')
const submitting = ref(false)
const submitError = ref('')

const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

const dateDisplay = computed(() => {
  if (!data.value) return ''
  const d = new Date(`${data.value.today}T00:00:00`)
  return `${d.getMonth() + 1} 月 ${d.getDate()} 日 · ${WEEKDAYS[d.getDay()]}`
})

const claimable = computed(() => data.value?.rewards.tiers.filter((t) => t.status === 'claimable') || [])
const nextTier = computed(() => data.value?.rewards.tiers.find((t) => t.status !== 'claimed') || null)

const rewardHint = computed(() => {
  const d = data.value
  if (!d) return ''
  if (claimable.value.length) {
    return `连续打卡 ${d.current_streak} 天，有 ${d.rewards.claimable_points_total} 蜜豆奖励待领取`
  }
  if (!nextTier.value) return '全部连续打卡奖励均已领取，继续保持好习惯'
  return `距离连续 ${nextTier.value.milestone} 天档还差 ${nextTier.value.remaining} 天，可领 ${nextTier.value.points} 蜜豆`
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.checkinToday()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function submitCheckin() {
  if (submitting.value || !data.value || data.value.checked_in) return
  submitError.value = ''
  if (note.value.length > 200) {
    submitError.value = '打卡备注最多 200 个字'
    return
  }
  submitting.value = true
  try {
    const result = await ucApi.createCheckin(note.value.trim())
    toast(result.message)
    if (result.newly_claimable_milestones.length) {
      window.setTimeout(() => toast('连续打卡奖励已解锁，可在奖励中心领取', 'info'), 500)
    }
    note.value = ''
    await load()
  } catch (e) {
    submitError.value = errorText(e)
    if ((e as { code?: string }).code === 'ALREADY_CHECKED_IN') await load()
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page with-nav">
    <PageHeader title="每日打卡" :subtitle="dateDisplay || '每天打卡 +5 蜜豆'" :back="false">
      <template #right>
        <button type="button" class="btn btn-soft btn-sm" data-testid="checkin-calendar-btn" @click="router.push('/calendar')">
          <AppIcon name="calendar" :size="15" />日历
        </button>
      </template>
    </PageHeader>

    <div class="body-pad">
      <div v-if="loading && !data" class="stack">
        <div class="skeleton" style="height: 220px; border-radius: 26px" />
        <div class="skeleton" style="height: 118px; border-radius: 22px" />
        <div class="skeleton" style="height: 200px; border-radius: 22px" />
      </div>
      <ErrorBlock v-else-if="error && !data" :message="error" @retry="load" />
      <template v-else-if="data">
        <section class="checkin-hero" :class="{ done: data.checked_in }" data-testid="checkin-hero">
          <div class="hero-deco deco-one" />
          <div class="hero-deco deco-two" />
          <div class="between" style="align-items: flex-start; position: relative">
            <div>
              <div class="tiny" style="color: rgba(255, 236, 209, 0.68)">今天也要好好照顾头皮</div>
              <div class="hero-date display-title">{{ dateDisplay }}</div>
            </div>
            <span class="status-pill" :class="{ done: data.checked_in }" data-testid="checkin-status">
              <AppIcon :name="data.checked_in ? 'check-circle' : 'clock'" :size="14" />
              {{ data.checked_in ? '今日已打卡' : '今日待打卡' }}
            </span>
          </div>

          <div class="streak-block">
            <div class="tiny" style="color: rgba(255, 236, 209, 0.68)">当前连续打卡</div>
            <div class="streak-line">
              <span class="streak-big num" data-testid="checkin-streak">{{ data.current_streak }}</span>
              <span class="streak-unit">天</span>
              <span class="streak-honey"><AppIcon name="honey" :size="20" /></span>
            </div>
          </div>

          <div class="hero-message">
            <template v-if="data.checked_in">
              <AppIcon name="check-circle" :size="17" />
              <span>打卡完成，蜜豆 +{{ data.checkin?.points_awarded }} 已到账。{{ data.checkin?.note ? `备注：${data.checkin.note}` : '明天继续保持。' }}</span>
            </template>
            <template v-else>
              <AppIcon name="sparkle" :size="17" />
              <span>完成今日打卡即可获得 {{ data.base_points }} 蜜豆，并延续你的连续打卡记录。</span>
            </template>
          </div>
        </section>

        <section class="card checkin-action-card" v-if="!data.checked_in">
          <div class="field">
            <label for="checkin-note">今日打卡备注（选填）</label>
            <textarea
              id="checkin-note"
              v-model="note"
              class="textarea"
              maxlength="200"
              placeholder="例如：今天用指腹按摩头皮 1 分钟，水温控制在 38℃…"
              data-testid="checkin-note"
              style="min-height: 84px"
            />
            <span class="form-hint" style="text-align: right">{{ note.length }}/200</span>
          </div>
          <p v-if="submitError || error" class="form-error" role="alert" style="margin-top: 8px" data-testid="checkin-error">{{ submitError || error }}</p>
          <button
            type="button"
            class="btn btn-primary btn-lg btn-block"
            style="margin-top: 12px"
            :disabled="submitting"
            data-testid="checkin-submit"
            @click="submitCheckin"
          >
            <AppIcon name="check-circle" :size="18" />{{ submitting ? '正在打卡…' : `完成今日打卡  +${data.base_points} 蜜豆` }}
          </button>
        </section>

        <section v-else class="done-card" data-testid="checkin-done-card">
          <div class="row">
            <span class="done-icon"><AppIcon name="check" :size="19" :stroke="2.4" /></span>
            <div class="grow">
              <div class="strong">今日打卡已完成</div>
              <div class="tiny muted">打卡时间 {{ data.checkin?.created_at ? new Date(data.checkin.created_at).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) : '' }} · 蜜豆 +{{ data.checkin?.points_awarded }}</div>
            </div>
            <button type="button" class="btn btn-soft btn-sm" data-testid="checkin-rewards-btn" @click="router.push('/rewards')">看奖励</button>
          </div>
        </section>

        <section class="reward-preview" data-testid="checkin-reward-preview">
          <div class="row" style="align-items: flex-start; gap: 10px">
            <span class="icon-tile coral"><AppIcon name="medal" :size="20" /></span>
            <div class="grow">
              <div class="strong" style="font-size: 13.5px">连续打卡奖励</div>
              <p class="small muted" style="margin-top: 2px; line-height: 1.55" data-testid="checkin-reward-hint">{{ rewardHint }}</p>
            </div>
          </div>
          <div class="tier-strip">
            <div v-for="tier in data.rewards.tiers" :key="tier.milestone" class="tier-item" :class="tier.status">
              <span class="tier-days num">{{ tier.milestone }}天</span>
              <span class="tier-points num">+{{ tier.points }}</span>
              <span class="tier-state">{{ tier.status_label }}</span>
            </div>
          </div>
          <button
            type="button"
            class="btn btn-sm btn-block"
            :class="claimable.length ? 'btn-primary' : 'btn-soft'"
            style="margin-top: 11px"
            data-testid="checkin-claimable-btn"
            @click="router.push('/rewards')"
          >
            <AppIcon name="gift" :size="15" />{{ claimable.length ? `去领取 ${data.rewards.claimable_points_total} 蜜豆奖励` : '查看连续打卡奖励' }}
          </button>
        </section>

        <section v-if="data.plan" class="today-plan-card" data-testid="checkin-plan-card">
          <div class="between">
            <div class="row" style="gap: 9px">
              <span class="icon-tile"><AppIcon name="target" :size="19" /></span>
              <div>
                <div class="tiny muted">21 天养护计划 · 第 {{ data.plan.current_day }} 天</div>
                <h2 class="strong" style="font-size: 14.5px; margin-top: 1px">{{ data.plan.title }}</h2>
              </div>
            </div>
            <span class="tag tag-primary">{{ data.plan.completed_days }}/21 天</span>
          </div>
          <div v-if="data.plan.today_task" class="task-box">
            <div class="tiny muted">今日任务</div>
            <div class="strong" style="font-size: 13.5px; margin-top: 1px">{{ data.plan.today_task.title }}</div>
            <p class="tiny muted" style="margin-top: 2px; line-height: 1.6">{{ data.plan.today_task.description }}</p>
          </div>
          <button type="button" class="btn btn-outline btn-sm btn-block" style="margin-top: 11px" data-testid="checkin-plan-btn" @click="router.push('/plan')">
            查看 21 天计划全览 <AppIcon name="chevron-right" :size="14" />
          </button>
        </section>

        <div v-else class="no-plan-card">
          <span class="icon-tile sage"><AppIcon name="target" :size="19" /></span>
          <div class="grow">
            <div class="strong" style="font-size: 13.5px">搭配 21 天养护计划效果更好</div>
            <p class="tiny muted" style="margin-top: 2px">每天一个明确的小任务，让打卡更有方向。</p>
          </div>
          <button type="button" class="btn btn-soft btn-sm" data-testid="checkin-goto-plan" @click="router.push('/plan')">去制定</button>
        </div>

        <p class="form-hint center" style="margin-top: 14px">
          每个自然日仅可打卡一次，打卡积分通过幂等键入账；重复提交不会重复发放蜜豆。
        </p>
      </template>
    </div>
  </main>
</template>

<style scoped>
.checkin-hero {
  position: relative;
  overflow: hidden;
  padding: 17px 16px 16px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 90% 6%, rgba(245, 190, 100, 0.46), transparent 40%),
    linear-gradient(148deg, #3b2920, #5b3a27);
  color: #fff4e3;
  box-shadow: var(--shadow-md);
}

.checkin-hero.done {
  background:
    radial-gradient(circle at 90% 6%, rgba(190, 224, 171, 0.34), transparent 40%),
    linear-gradient(148deg, #2f3528, #4c5a3e);
}

.hero-deco {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}

.deco-one {
  width: 130px;
  height: 130px;
  right: -40px;
  bottom: -56px;
  border: 1px solid rgba(255, 230, 190, 0.2);
  background: rgba(255, 230, 190, 0.05);
}

.deco-two {
  width: 60px;
  height: 60px;
  right: 58px;
  bottom: -22px;
  border: 1px solid rgba(255, 230, 190, 0.15);
}

.hero-date {
  margin-top: 3px;
  font-size: 22px;
  font-weight: 700;
  line-height: 1.35;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  border-radius: 999px;
  background: rgba(255, 238, 214, 0.14);
  border: 1px solid rgba(255, 228, 188, 0.22);
  font-size: 11px;
  font-weight: 600;
  color: #ffe8c9;
}

.status-pill.done {
  background: rgba(210, 238, 196, 0.18);
  border-color: rgba(217, 240, 204, 0.26);
  color: #e2f4d4;
}

.streak-block {
  position: relative;
  margin-top: 22px;
}

.streak-line {
  display: flex;
  align-items: baseline;
  gap: 5px;
  margin-top: 1px;
}

.streak-big {
  font-size: 58px;
  font-weight: 700;
  line-height: 1;
  color: #ffe1a6;
}

.checkin-hero.done .streak-big {
  color: #e6f5d5;
}

.streak-unit {
  font-size: 14px;
  color: rgba(255, 234, 205, 0.72);
}

.streak-honey {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  margin-left: 5px;
  border-radius: 50%;
  background: rgba(255, 240, 213, 0.14);
  color: #ffe1a6;
}

.hero-message {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin-top: 14px;
  padding: 9px 11px;
  border-radius: 13px;
  background: rgba(255, 242, 222, 0.1);
  font-size: 12px;
  line-height: 1.6;
  color: rgba(255, 240, 220, 0.88);
}

.checkin-action-card {
  margin-top: 14px;
  padding: 15px;
}

.done-card {
  margin-top: 14px;
  padding: 13px 14px;
  border-radius: 20px;
  background: #edf5e9;
  border: 1px solid rgba(128, 167, 120, 0.25);
}

.done-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 50%;
  background: #6d9565;
  color: #fff;
}

.reward-preview {
  margin-top: 14px;
  padding: 14px;
  border-radius: 22px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.tier-strip {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
  margin-top: 12px;
}

.tier-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  padding: 8px 3px;
  border-radius: 13px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  color: var(--muted);
}

.tier-days {
  font-size: 13px;
  font-weight: 700;
}

.tier-points {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--primary-deep);
}

.tier-state {
  font-size: 9.5px;
}

.tier-item.claimable {
  background: #fff4e1;
  border-color: rgba(212, 147, 47, 0.42);
  color: #8a581a;
}

.tier-item.claimed {
  background: #edf5e9;
  border-color: rgba(128, 167, 120, 0.3);
  color: #51795a;
}

.tier-item.claimed .tier-points {
  color: #51795a;
}

.today-plan-card {
  margin-top: 14px;
  padding: 15px;
  border-radius: 22px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.task-box {
  margin-top: 12px;
  padding: 10px 11px;
  border-radius: 14px;
  background: var(--surface-2);
  border: 1px solid rgba(104, 73, 48, 0.07);
}

.no-plan-card {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  padding: 13px;
  border-radius: 20px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}
</style>
