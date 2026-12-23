<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { toast } from '../stores/ui'
import type { RewardsPayload } from '../types'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref<RewardsPayload | null>(null)
const claiming = ref<number | null>(null)

const claimable = computed(() => data.value?.tiers.filter((t) => t.status === 'claimable') || [])

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.rewards()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

async function claim(milestone: number) {
  if (claiming.value !== null) return
  claiming.value = milestone
  try {
    const res = await ucApi.claimReward(milestone)
    data.value = res.rewards
    toast(res.message)
  } catch (e) {
    toast(errorText(e), 'error')
    await load()
  } finally {
    claiming.value = null
  }
}

function buttonLabel(milestone: number, status: string, remaining: number): string {
  if (claiming.value === milestone) return '领取中…'
  if (status === 'claimed') return '已领取'
  if (status === 'claimable') return '立即领取'
  return `还差 ${remaining} 天`
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="连续打卡奖励" subtitle="坚持得越久，奖励越丰厚；每个档位仅可领取一次" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error || !data" :message="error || '加载失败'" @retry="load" />
      <template v-else>
        <section class="reward-hero">
          <div class="between" style="align-items: flex-start">
            <div>
              <div class="tiny" style="color: rgba(255, 236, 208, 0.68)">当前连续打卡</div>
              <div class="streak-line">
                <span class="streak-num num" data-testid="rewards-streak">{{ data.current_streak }}</span>
                <span class="streak-unit">天</span>
              </div>
              <div class="tiny" style="color: rgba(255, 236, 208, 0.68); margin-top: 5px">
                已领取 <strong class="num" data-testid="rewards-claimed-total" style="color: #ffe1a6">{{ data.claimed_points_total }}</strong> 蜜豆
                <template v-if="data.claimable_points_total > 0"> · 待领取 <strong class="num" style="color: #ffd28c">{{ data.claimable_points_total }}</strong> 蜜豆</template>
              </div>
            </div>
            <span class="trophy"><AppIcon name="medal" :size="28" /></span>
          </div>
          <button v-if="claimable.length" type="button" class="hero-cta" data-testid="rewards-claim-top" @click="claim(claimable[0].milestone)">
            <AppIcon name="gift" :size="16" />领取 {{ claimable[0].milestone }} 天档 +{{ claimable[0].points }} 蜜豆
          </button>
          <div v-else class="hero-note">
            <AppIcon name="honey" :size="15" />
            <span>{{ data.current_streak > 0 ? '继续保持每日打卡，下一档奖励正在路上。' : '从今天开始打卡，连续 3 天就能领取第一份奖励。' }}</span>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>奖励档位</h2><span class="tiny muted">每档仅可领取一次</span></div>
          <div class="stack-sm">
            <article
              v-for="tier in data.tiers"
              :key="tier.milestone"
              class="tier-card"
              :class="tier.status"
              :data-testid="`reward-card-${tier.milestone}`"
            >
              <div class="between" style="align-items: flex-start">
                <div class="row" style="gap: 11px">
                  <span class="tier-medal" :class="tier.status">
                    <AppIcon :name="tier.status === 'claimed' ? 'check' : tier.status === 'claimable' ? 'gift' : 'lock'" :size="19" />
                  </span>
                  <div>
                    <div class="row wrap" style="gap: 6px">
                      <h3>连续打卡 {{ tier.milestone }} 天</h3>
                      <span class="tag" :class="tier.status === 'claimable' ? 'tag-danger' : tier.status === 'claimed' ? 'tag-success' : 'tag-muted'" :data-testid="`reward-status-${tier.milestone}`">
                        {{ tier.status_label }}
                      </span>
                    </div>
                    <div class="tier-reward num">+{{ tier.points }} 蜜豆</div>
                  </div>
                </div>
                <button
                  type="button"
                  class="btn btn-sm"
                  :class="tier.status === 'claimable' ? 'btn-primary' : tier.status === 'claimed' ? 'btn-soft' : 'btn-outline'"
                  :disabled="tier.status !== 'claimable' || claiming !== null"
                  :data-testid="`reward-claim-${tier.milestone}`"
                  @click="claim(tier.milestone)"
                >
                  {{ buttonLabel(tier.milestone, tier.status, tier.remaining) }}
                </button>
              </div>
              <div class="tier-progress">
                <div class="progress-track grow">
                  <div v-if="tier.status === 'claimed'" class="progress-bar" style="width: 100%; background: linear-gradient(90deg, #a9c6a0, #6f956b)" />
                  <div v-else class="progress-bar" :style="{ width: `${Math.min(100, (tier.progress / tier.milestone) * 100)}%` }" />
                </div>
                <span class="tiny muted num">{{ tier.progress }}/{{ tier.milestone }} 天</span>
              </div>
              <div v-if="tier.claimed_at" class="tiny muted" style="margin-top: 7px">
                已于 {{ new Date(tier.claimed_at).toLocaleString('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' }) }} 领取
              </div>
            </article>
          </div>
        </section>

        <section class="rule-card">
          <div class="row" style="gap: 9px; align-items: flex-start">
            <span class="icon-tile"><AppIcon name="shield" :size="19" /></span>
            <div>
              <h4 style="font-size: 13.5px; font-weight: 700">奖励规则与防重复领取说明</h4>
              <p style="margin-top: 4px; font-size: 12px; line-height: 1.7; color: var(--ink-2)">{{ data.rule }}</p>
              <p style="margin-top: 4px; font-size: 12px; line-height: 1.7; color: var(--muted)">
                每次领取都会校验当前连续打卡天数，并通过唯一幂等键写入积分流水；重复点击或并发请求都只会成功一次。
              </p>
            </div>
          </div>
        </section>

        <div class="row" style="gap: 8px; margin-top: 14px">
          <button type="button" class="btn btn-primary grow" data-testid="rewards-goto-checkin" @click="router.push('/checkin')">
            <AppIcon name="check-circle" :size="16" />每日打卡
          </button>
          <button type="button" class="btn btn-soft grow" data-testid="rewards-goto-calendar" @click="router.push('/calendar')">
            <AppIcon name="calendar" :size="16" />打卡日历
          </button>
        </div>
      </template>
    </div>
  </main>
</template>

<style scoped>
.reward-hero {
  padding: 18px 16px 16px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 6%, rgba(245, 190, 100, 0.46), transparent 42%),
    linear-gradient(148deg, #3b2920, #5a3a27);
  color: #fff4e3;
  box-shadow: var(--shadow-md);
}

.streak-line {
  display: flex;
  align-items: baseline;
  gap: 5px;
  margin-top: 2px;
}

.streak-num {
  font-size: 48px;
  font-weight: 700;
  line-height: 1.1;
  color: #ffe1a6;
}

.streak-unit {
  font-size: 13px;
  color: rgba(255, 236, 208, 0.72);
}

.trophy {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  border-radius: 17px;
  background: rgba(255, 241, 219, 0.13);
  border: 1px solid rgba(255, 229, 188, 0.22);
  color: #ffe1a6;
}

.hero-cta {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  margin-top: 14px;
  padding: 11px 14px;
  border: none;
  border-radius: 15px;
  background: linear-gradient(135deg, #ffe1a6, #f1b552);
  color: #5b3a16;
  font-size: 13.5px;
  font-weight: 700;
  box-shadow: 0 8px 16px rgba(30, 18, 8, 0.2);
}

.hero-note {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 14px;
  padding: 9px 11px;
  border-radius: 13px;
  background: rgba(255, 242, 222, 0.1);
  font-size: 12px;
  color: rgba(255, 240, 220, 0.86);
}

.tier-card {
  padding: 14px;
  border-radius: 21px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}

.tier-card.claimable {
  background:
    radial-gradient(circle at 100% 0%, rgba(243, 187, 99, 0.22), transparent 46%),
    var(--surface);
  border-color: rgba(220, 171, 97, 0.42);
}

.tier-card.claimed {
  background: #fbfdf9;
}

.tier-medal {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  border-radius: 14px;
  background: #f1ebe3;
  color: #9a897a;
}

.tier-medal.claimable {
  background: linear-gradient(140deg, #ffe1a6, #f2b957);
  color: #84531a;
}

.tier-medal.claimed {
  background: #e3f0df;
  color: #4f7c59;
}

.tier-card h3 {
  font-size: 14px;
  font-weight: 700;
}

.tier-reward {
  margin-top: 3px;
  font-size: 17px;
  font-weight: 700;
  color: var(--primary-deep);
}

.tier-card.locked .tier-reward {
  color: var(--muted);
}

.tier-card.claimed .tier-reward {
  color: #4f7c59;
}

.tier-progress {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 12px;
}

.rule-card {
  margin-top: 16px;
  padding: 14px;
  border-radius: 20px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-sm);
}
</style>
