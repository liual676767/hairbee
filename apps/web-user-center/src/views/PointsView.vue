<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import PageHeader from '../components/PageHeader.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import type { PointsPayload } from '../types'
import { formatDateTime } from '../utils/format'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref<PointsPayload | null>(null)

const entryIcons: Record<string, string> = {
  welcome: 'gift',
  checkin: 'check-circle',
  streak_reward: 'medal',
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await ucApi.points()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader title="蜜豆积分" subtitle="每一次打卡与坚持，都有回响" />

    <div class="body-pad">
      <LoadingBlock v-if="loading" :rows="3" />
      <ErrorBlock v-else-if="error || !data" :message="error || '加载失败'" @retry="load" />
      <template v-else>
        <section class="points-hero">
          <div class="between" style="align-items: flex-start">
            <div>
              <div class="tiny" style="color: rgba(255, 236, 207, 0.68)">当前蜜豆余额</div>
              <div class="balance-line">
                <span class="balance-num num" data-testid="points-balance">{{ data.balance }}</span>
                <span class="balance-unit">蜜豆</span>
              </div>
            </div>
            <span class="hero-icon"><AppIcon name="coin" :size="26" /></span>
          </div>
          <div class="hero-stats">
            <div>
              <span class="tiny">累计获得</span>
              <strong class="num">{{ data.total_earned }}</strong>
            </div>
            <span class="v-line" />
            <div>
              <span class="tiny">累计使用</span>
              <strong class="num">{{ data.total_spent }}</strong>
            </div>
            <span class="v-line" />
            <div>
              <span class="tiny">流水笔数</span>
              <strong class="num">{{ data.entries.length }}</strong>
            </div>
          </div>
          <div class="row" style="gap: 8px; margin-top: 14px">
            <button type="button" class="btn btn-white btn-sm grow" data-testid="points-go-checkin" @click="router.push('/checkin')">
              <AppIcon name="check-circle" :size="15" />去打卡 +5 蜜豆
            </button>
            <button type="button" class="btn btn-sm grow ghost-hero-btn" data-testid="points-go-rewards" @click="router.push('/rewards')">
              <AppIcon name="medal" :size="15" />连续打卡奖励
            </button>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>蜜豆获取规则</h2><span class="tiny muted">每个档位仅可领取一次</span></div>
          <div class="rule-grid">
            <div v-for="(rule, index) in data.rules" :key="rule.title" class="rule-card" :data-testid="`points-rule-${index}`">
              <span class="tag tag-primary num">{{ rule.points }}</span>
              <strong>{{ rule.title }}</strong>
              <span class="tiny muted">{{ rule.description }}</span>
            </div>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>蜜豆流水</h2><span class="tiny muted">更新于 {{ formatDateTime(data.updated_at) }}</span></div>
          <div v-if="data.entries.length === 0" class="card empty">
            <span class="empty-icon"><AppIcon name="coin" :size="26" /></span>
            <h3>暂无蜜豆流水</h3>
            <p>完成每日打卡或领取连续打卡奖励后，记录会实时出现在这里。</p>
          </div>
          <div v-else class="list-card">
            <div v-for="entry in data.entries" :key="entry.id" class="list-row" :data-testid="`points-entry-${entry.id}`">
              <span class="icon-tile" :class="entry.entry_type === 'streak_reward' ? 'coral' : entry.entry_type === 'welcome' ? 'plum' : 'sage'">
                <AppIcon :name="entryIcons[entry.entry_type] || 'coin'" :size="18" />
              </span>
              <span class="grow">
                <span class="row-title">{{ entry.title }}</span>
                <span class="row-sub" style="display: block">{{ formatDateTime(entry.created_at) }} · 余额 {{ entry.balance_after }}</span>
              </span>
              <span class="amount num" :class="{ minus: entry.amount < 0 }">{{ entry.amount > 0 ? '+' : '' }}{{ entry.amount }}</span>
            </div>
          </div>
        </section>
        <p class="form-hint center" style="margin-top: 14px">
          蜜豆为站内激励积分，不可提现或兑换现金；所有余额与流水均由数据库实时计算，同一奖励重复请求不会重复入账。
        </p>
      </template>
    </div>
  </main>
</template>

<style scoped>
.points-hero {
  padding: 18px 17px 16px;
  border-radius: 26px;
  background:
    radial-gradient(circle at 92% 10%, rgba(247, 192, 99, 0.45), transparent 42%),
    linear-gradient(150deg, #3b2a21, #5a3b28);
  color: #fff4e3;
  box-shadow: var(--shadow-md);
}

.balance-line {
  display: flex;
  align-items: baseline;
  gap: 6px;
  margin-top: 2px;
}

.balance-num {
  font-size: 44px;
  font-weight: 700;
  line-height: 1.1;
  color: #ffe1a6;
}

.balance-unit {
  font-size: 13px;
  color: rgba(255, 236, 209, 0.7);
}

.hero-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: 16px;
  color: #ffe1a6;
  background: rgba(255, 240, 215, 0.13);
  border: 1px solid rgba(255, 228, 184, 0.22);
}

.hero-stats {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  padding: 10px 12px;
  border-radius: 15px;
  background: rgba(255, 243, 225, 0.08);
}

.hero-stats > div {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
}

.hero-stats .tiny {
  color: rgba(255, 236, 209, 0.62);
}

.hero-stats strong {
  font-size: 17px;
  color: #fff2df;
}

.v-line {
  width: 1px;
  height: 24px;
  background: rgba(255, 233, 201, 0.18);
}

.ghost-hero-btn {
  background: rgba(255, 244, 228, 0.12);
  color: #fff0d9;
  border: 1px solid rgba(255, 229, 188, 0.25);
}

.rule-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
}

.rule-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  padding: 12px;
  border-radius: 17px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-sm);
}

.rule-card strong {
  font-size: 13.5px;
}

.amount {
  font-size: 17px;
  font-weight: 700;
  color: #a56c1f;
}

.amount.minus {
  color: var(--danger);
}
</style>
