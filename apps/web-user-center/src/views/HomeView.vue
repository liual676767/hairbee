<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../components/AppIcon.vue'
import AppModal from '../components/AppModal.vue'
import ErrorBlock from '../components/ErrorBlock.vue'
import LoadingBlock from '../components/LoadingBlock.vue'
import UnconfiguredModal from '../components/UnconfiguredModal.vue'
import { ucApi } from '../api'
import { errorText } from '../api/http'
import { logout } from '../stores/auth'
import { toast } from '../stores/ui'
import type { IntegrationStatus, Overview } from '../types'
import { avatarStyle, formatDateCN, greeting } from '../utils/format'

const router = useRouter()
const overview = ref<Overview | null>(null)
const loading = ref(true)
const error = ref('')
const logoutOpen = ref(false)
const loggingOut = ref(false)
const unconfiguredOpen = ref(false)
const unconfiguredStatus = ref<IntegrationStatus | null>(null)

const user = computed(() => overview.value?.user)
const stats = computed(() => overview.value?.stats)
const plan = computed(() => overview.value?.plan || null)
const checkin = computed(() => overview.value?.checkin)

const streakHint = computed(() => {
  const data = overview.value
  if (!data) return ''
  const tiers = data.rewards.tiers
  const claimable = tiers.filter((tier) => tier.status === 'claimable')
  if (claimable.length) {
    return `有 ${data.rewards.claimable_points_total} 蜜豆连续打卡奖励待领取`
  }
  const next = tiers.find((tier) => tier.status !== 'claimed')
  if (!next) return '所有连续打卡奖励均已领取'
  return `再连续打卡 ${next.remaining} 天，可领 ${next.points} 蜜豆`
})

const integrationRows = computed(() => {
  const data = overview.value
  if (!data) return []
  return [data.integrations.wechat, data.integrations.payment, data.integrations.invite_reward]
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    overview.value = await ucApi.overview()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    loading.value = false
  }
}

function go(path: string) {
  router.push(path)
}

function showStatus(status: IntegrationStatus) {
  unconfiguredStatus.value = status
  unconfiguredOpen.value = true
}

async function handleWechat() {
  try {
    await ucApi.bindWechat()
  } catch (e) {
    // 微信服务尚未接入：展示服务端返回的未配置状态说明
    const status = overview.value?.integrations.wechat
    if (status) showStatus(status)
    else toast(errorText(e), 'info')
  }
}

async function confirmLogout() {
  if (loggingOut.value) return
  loggingOut.value = true
  try {
    await logout()
    logoutOpen.value = false
    toast('已退出登录')
    router.replace('/login')
  } finally {
    loggingOut.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page with-nav home-page">
    <section class="home-hero">
      <div class="hero-top">
        <div class="brand-line">
          <span class="brand-dot"><AppIcon name="honey" :size="17" /></span>
          <span class="display-title">发小蜜</span>
          <span class="brand-sep">·</span>
          <span class="brand-sub">个人中心</span>
        </div>
        <button type="button" class="bell-btn" aria-label="通知提醒" data-testid="home-bell" @click="go('/notifications')">
          <AppIcon name="bell" :size="20" />
          <span v-if="stats && stats.unread_notifications > 0" class="bell-badge num" data-testid="bell-badge">
            {{ stats.unread_notifications > 99 ? '99+' : stats.unread_notifications }}
          </span>
        </button>
      </div>

      <div v-if="user" class="profile-row">
        <button type="button" class="avatar-btn" aria-label="编辑个人资料" data-testid="home-avatar" @click="go('/profile')">
          <span class="avatar-lg" :style="{ background: avatarStyle(user.avatar) }">
            <AppIcon :name="user.avatar === 'sprout' ? 'sprout' : user.avatar" :size="30" :stroke="1.7" />
          </span>
        </button>
        <div class="grow profile-text">
          <div class="hello">{{ greeting() }}，</div>
          <button type="button" class="profile-name display-title" data-testid="home-nickname" @click="go('/profile')">
            {{ user.nickname }}
            <AppIcon name="edit" :size="14" />
          </button>
          <div class="profile-tags">
            <span class="glass-tag">{{ user.hair_type_label }}发质</span>
            <span class="glass-tag">{{ user.scalp_type_label }}头皮</span>
            <span v-if="!user.phone_bound" class="glass-tag warn">未绑定手机</span>
          </div>
        </div>
      </div>
      <div v-else-if="loading" class="profile-row">
        <div class="skeleton" style="width: 60px; height: 60px; border-radius: 50%; background: rgba(255, 255, 255, 0.16)" />
        <div class="grow stack-sm">
          <div class="skeleton" style="width: 44%; height: 14px; background: rgba(255, 255, 255, 0.16)" />
          <div class="skeleton" style="width: 62%; height: 22px; background: rgba(255, 255, 255, 0.16)" />
        </div>
      </div>

      <button
        v-if="overview"
        type="button"
        class="member-strip"
        data-testid="home-membership"
        @click="go('/membership')"
      >
        <span class="member-left">
          <AppIcon name="crown" :size="16" />
          <span class="strong">{{ overview.membership.plan_name }}</span>
          <span v-if="overview.membership.active" class="member-days">
            剩余 {{ overview.membership.days_remaining }} 天 · {{ formatDateCN(overview.membership.expires_at, false) }} 到期
          </span>
          <span v-else class="member-days">查看会员权益</span>
        </span>
        <AppIcon name="chevron-right" :size="15" />
      </button>
    </section>

    <div class="page-pad home-body">
      <LoadingBlock v-if="loading" variant="hero" />

      <ErrorBlock v-else-if="error" :message="error" @retry="load" />

      <template v-else-if="overview && stats && checkin">
        <section class="stats-grid" aria-label="我的数据">
          <button type="button" class="stat-card" data-testid="stat-favorites" @click="go('/favorites')">
            <span class="stat-icon"><AppIcon name="heart" :size="18" /></span>
            <span class="stat-num num" data-testid="stat-favorites-num">{{ stats.favorites }}</span>
            <span class="stat-label">我的收藏</span>
          </button>
          <button type="button" class="stat-card" data-testid="stat-reports" @click="go('/reports')">
            <span class="stat-icon sage"><AppIcon name="report" :size="18" /></span>
            <span class="stat-num num" data-testid="stat-reports-num">{{ stats.reports }}</span>
            <span class="stat-label">我的报告</span>
          </button>
          <button type="button" class="stat-card" data-testid="stat-points" @click="go('/points')">
            <span class="stat-icon coral"><AppIcon name="coin" :size="18" /></span>
            <span class="stat-num num" data-testid="stat-points-num">{{ stats.points_balance }}</span>
            <span class="stat-label">蜜豆积分</span>
          </button>
          <button type="button" class="stat-card" data-testid="stat-coupons" @click="go('/coupons')">
            <span class="stat-icon plum"><AppIcon name="ticket" :size="18" /></span>
            <span class="stat-num num" data-testid="stat-coupons-num">{{ stats.coupons_usable }}</span>
            <span class="stat-label">可用优惠券</span>
          </button>
        </section>

        <section class="plan-card" data-testid="home-plan-card">
          <template v-if="plan">
            <div class="between">
              <div class="row" style="gap: 9px">
                <span class="icon-tile"><AppIcon name="target" :size="20" /></span>
                <div>
                  <div class="plan-kicker">21 天养护计划 · {{ plan.goal_label }}</div>
                  <h2 class="plan-title">{{ plan.title }}</h2>
                </div>
              </div>
              <span class="tag tag-primary">第 {{ plan.current_day }} 天</span>
            </div>
            <div class="plan-progress-row">
              <div class="progress-track grow"><div class="progress-bar" :style="{ width: `${plan.progress_percent}%` }" /></div>
              <span class="num small strong">{{ plan.completed_days }}/{{ plan.duration_days }} 天</span>
            </div>
            <div v-if="plan.today_task" class="today-task">
              <div class="row" style="gap: 8px; align-items: flex-start">
                <span class="task-dot" :class="{ done: plan.today_checked }">
                  <AppIcon :name="plan.today_checked ? 'check' : 'sparkle'" :size="13" />
                </span>
                <div class="grow">
                  <div class="tiny muted">今日任务</div>
                  <div class="strong" style="font-size: 13.5px">{{ plan.today_task.title }}</div>
                  <div class="tiny muted" style="margin-top: 2px; line-height: 1.55">{{ plan.today_task.description }}</div>
                </div>
              </div>
              <button
                type="button"
                class="btn btn-sm"
                :class="plan.today_checked ? 'btn-soft' : 'btn-primary'"
                data-testid="plan-today-btn"
                @click="go(plan.today_checked ? '/plan' : '/checkin')"
              >
                {{ plan.today_checked ? '今日已打卡' : '去打卡 +5' }}
              </button>
            </div>
            <div class="between plan-foot">
              <span class="tiny muted">{{ plan.start_date }} 至 {{ plan.end_date }}</span>
              <button type="button" class="text-link" data-testid="plan-all-link" @click="go('/plan')">
                查看 21 天全览 <AppIcon name="chevron-right" :size="13" style="display: inline-block" />
              </button>
            </div>
          </template>
          <template v-else>
            <div class="row-top">
              <span class="icon-tile sage"><AppIcon name="target" :size="21" /></span>
              <div class="grow">
                <h2 class="plan-title">开启 21 天养护计划</h2>
                <p class="small muted" style="margin-top: 4px; line-height: 1.65">
                  每天一个 5 分钟小任务，从清洁、舒缓到强韧，逐步养成适合自己的养护节奏。
                </p>
              </div>
            </div>
            <button type="button" class="btn btn-primary btn-block" style="margin-top: 12px" data-testid="create-plan-btn" @click="go('/plan')">
              <AppIcon name="plus" :size="16" />去制定计划
            </button>
          </template>
        </section>

        <section class="streak-card" data-testid="home-streak-card">
          <div class="between" style="align-items: flex-start">
            <div class="row" style="gap: 10px">
              <span class="streak-flame"><AppIcon name="honey" :size="22" /></span>
              <div>
                <div class="tiny muted">当前连续打卡</div>
                <div class="streak-number"><span class="num" data-testid="home-streak-num">{{ checkin.current_streak }}</span> 天</div>
              </div>
            </div>
            <span v-if="checkin.checked_in_today" class="tag tag-success"><AppIcon name="check" :size="12" />今日已打卡</span>
            <span v-else class="tag tag-warn">今日待打卡</span>
          </div>
          <p class="small ink-2" style="margin: 10px 0 12px" data-testid="home-streak-hint">{{ streakHint }}</p>
          <div class="row" style="gap: 8px">
            <button type="button" class="btn btn-soft btn-sm grow" data-testid="home-calendar-btn" @click="go('/calendar')">
              <AppIcon name="calendar" :size="15" />打卡日历
            </button>
            <button type="button" class="btn btn-dark btn-sm grow" data-testid="home-rewards-btn" @click="go('/rewards')">
              <AppIcon name="medal" :size="15" />连续奖励
              <span v-if="overview.rewards.claimable_milestones.length" class="mini-badge">{{ overview.rewards.claimable_milestones.length }}</span>
            </button>
          </div>
        </section>

        <section class="section">
          <div class="section-head">
            <h2>养护成长</h2>
            <button type="button" class="link" data-testid="home-trends-link" @click="go('/trends')">发质趋势<AppIcon name="chevron-right" :size="13" /></button>
          </div>
          <div class="list-card">
            <button type="button" class="list-row" data-testid="menu-plan" @click="go('/plan')">
              <span class="icon-tile"><AppIcon name="target" :size="19" /></span>
              <span class="grow"><span class="row-title">21 天养护计划</span><span class="row-sub" style="display: block">{{ plan ? `进行中 · 第 ${plan.current_day} 天` : '制定专属养护节奏' }}</span></span>
              <span v-if="plan" class="tag tag-primary">第 {{ plan.current_day }} 天</span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-checkin" @click="go('/checkin')">
              <span class="icon-tile sage"><AppIcon name="check-circle" :size="19" /></span>
              <span class="grow"><span class="row-title">每日打卡</span><span class="row-sub" style="display: block">每天打卡 +{{ checkin.base_points }} 蜜豆</span></span>
              <span class="tag" :class="checkin.checked_in_today ? 'tag-success' : 'tag-warn'">{{ checkin.checked_in_today ? '今日已打' : '待打卡' }}</span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-calendar" @click="go('/calendar')">
              <span class="icon-tile blue"><AppIcon name="calendar" :size="19" /></span>
              <span class="grow"><span class="row-title">打卡日历</span><span class="row-sub" style="display: block">累计打卡 {{ stats.checkin_days }} 天</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-rewards" @click="go('/rewards')">
              <span class="icon-tile coral"><AppIcon name="medal" :size="19" /></span>
              <span class="grow"><span class="row-title">连续打卡奖励</span><span class="row-sub" style="display: block">3 / 7 / 14 / 21 天档位，每档仅领一次</span></span>
              <span v-if="overview.rewards.claimable_milestones.length" class="tag tag-danger">可领 {{ overview.rewards.claimable_points_total }} 蜜豆</span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-compare" @click="go('/compare')">
              <span class="icon-tile plum"><AppIcon name="compare" :size="19" /></span>
              <span class="grow"><span class="row-title">历史报告对比</span><span class="row-sub" style="display: block">{{ stats.reports >= 2 ? '选择两份报告，看见变化' : '至少需要两份报告' }}</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-trends" @click="go('/trends')">
              <span class="icon-tile"><AppIcon name="trend" :size="19" /></span>
              <span class="grow"><span class="row-title">发质趋势分析</span><span class="row-sub" style="display: block">6 项发质指标 + 综合评分走势</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>我的资产</h2></div>
          <div class="asset-grid">
            <button type="button" class="asset-card" data-testid="menu-favorites" @click="go('/favorites')">
              <span class="icon-tile coral"><AppIcon name="heart" :size="19" /></span>
              <span class="asset-num num">{{ stats.favorites }}</span>
              <span class="asset-label">我的收藏</span>
            </button>
            <button type="button" class="asset-card" data-testid="menu-reports" @click="go('/reports')">
              <span class="icon-tile sage"><AppIcon name="report" :size="19" /></span>
              <span class="asset-num num">{{ stats.reports }}</span>
              <span class="asset-label">我的报告</span>
            </button>
            <button type="button" class="asset-card" data-testid="menu-points" @click="go('/points')">
              <span class="icon-tile"><AppIcon name="coin" :size="19" /></span>
              <span class="asset-num num">{{ stats.points_balance }}</span>
              <span class="asset-label">蜜豆积分</span>
            </button>
            <button type="button" class="asset-card" data-testid="menu-coupons" @click="go('/coupons')">
              <span class="icon-tile plum"><AppIcon name="ticket" :size="19" /></span>
              <span class="asset-num num">{{ stats.coupons_usable }}</span>
              <span class="asset-label">优惠券</span>
            </button>
            <button type="button" class="asset-card wide" data-testid="menu-membership" @click="go('/membership')">
              <span class="icon-tile"><AppIcon name="crown" :size="19" /></span>
              <span class="grow" style="text-align: left">
                <span class="asset-label" style="display: block">会员权益</span>
                <span class="small strong">{{ overview.membership.plan_name }}<template v-if="overview.membership.active"> · 剩余 {{ overview.membership.days_remaining }} 天</template></span>
              </span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>账户与支持</h2></div>
          <div class="list-card">
            <button type="button" class="list-row" data-testid="menu-profile" @click="go('/profile')">
              <span class="icon-tile"><AppIcon name="user" :size="19" /></span>
              <span class="grow"><span class="row-title">个人资料</span><span class="row-sub" style="display: block">昵称、头像、发质与头皮类型</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-phone" @click="go('/phone')">
              <span class="icon-tile sage"><AppIcon name="phone" :size="19" /></span>
              <span class="grow"><span class="row-title">手机号绑定</span><span class="row-sub" style="display: block">{{ user?.phone_bound ? user.phone_masked : '绑定后可用于登录与安全验证' }}</span></span>
              <span class="tag" :class="user?.phone_bound ? 'tag-success' : 'tag-warn'">{{ user?.phone_bound ? '已绑定' : '未绑定' }}</span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-invites" @click="go('/invites')">
              <span class="icon-tile coral"><AppIcon name="gift" :size="19" /></span>
              <span class="grow"><span class="row-title">邀请记录</span><span class="row-sub" style="display: block">已邀请 {{ stats.invited_count }} 位好友</span></span>
              <span class="tag tag-unconfigured">奖励未配置</span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-notifications" @click="go('/notifications')">
              <span class="icon-tile blue"><AppIcon name="bell" :size="19" /></span>
              <span class="grow"><span class="row-title">通知提醒</span><span class="row-sub" style="display: block">{{ stats.unread_notifications ? `${stats.unread_notifications} 条未读通知` : '暂无未读通知' }}</span></span>
              <span v-if="stats.unread_notifications" class="tag tag-danger num">{{ stats.unread_notifications }}</span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-feedback" @click="go('/feedback')">
              <span class="icon-tile"><AppIcon name="message" :size="19" /></span>
              <span class="grow"><span class="row-title">意见反馈</span><span class="row-sub" style="display: block">告诉我们你的建议或遇到的问题</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-privacy" @click="go('/privacy')">
              <span class="icon-tile sage"><AppIcon name="shield" :size="19" /></span>
              <span class="grow"><span class="row-title">隐私授权管理</span><span class="row-sub" style="display: block">查看并管理你的授权项</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-data-deletion" @click="go('/data-deletion')">
              <span class="icon-tile grey"><AppIcon name="trash" :size="19" /></span>
              <span class="grow"><span class="row-title">数据删除</span><span class="row-sub" style="display: block">按类别删除报告、收藏、打卡等数据</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-account-delete" @click="go('/account-delete')">
              <span class="icon-tile coral"><AppIcon name="alert" :size="19" /></span>
              <span class="grow"><span class="row-title" style="color: var(--danger)">账号注销</span><span class="row-sub" style="display: block">永久删除账号及全部个人数据</span></span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
            <button type="button" class="list-row" data-testid="menu-wechat" @click="handleWechat">
              <span class="icon-tile grey"><AppIcon name="wifi" :size="19" /></span>
              <span class="grow"><span class="row-title">微信绑定</span><span class="row-sub" style="display: block">微信服务尚未接入</span></span>
              <span class="tag tag-unconfigured">未配置</span>
              <AppIcon name="chevron-right" :size="16" class="muted" />
            </button>
          </div>
        </section>

        <section class="section">
          <div class="section-head"><h2>外部服务状态</h2><span class="tiny muted">实时读取</span></div>
          <div class="integration-card">
            <button
              v-for="item in integrationRows"
              :key="item.key"
              type="button"
              class="integration-row"
              :data-testid="`integration-${item.key}`"
              @click="showStatus(item)"
            >
              <span class="status-dot" />
              <span class="grow" style="text-align: left">
                <span class="strong" style="font-size: 13px">{{ item.name }}</span>
                <span class="tiny muted" style="display: block">{{ item.message }}</span>
              </span>
              <span class="tag tag-unconfigured">未配置</span>
            </button>
          </div>
        </section>

        <button type="button" class="btn btn-outline btn-block logout-btn" data-testid="logout-btn" @click="logoutOpen = true">
          <AppIcon name="logout" :size="16" />退出登录
        </button>
        <p class="center tiny muted" style="margin-top: 14px">发小蜜 HairBee · 个人中心 v5.0.0</p>
      </template>
    </div>

    <AppModal v-model="logoutOpen" title="退出当前账号？" subtitle="退出后需要重新输入用户名和密码登录">
      <div class="unconfigured-box">
        <span class="icon-tile grey"><AppIcon name="logout" :size="20" /></span>
        <div>
          <h4>仅退出本机登录态</h4>
          <p>你的打卡记录、蜜豆积分、收藏与报告都会保留，下次登录后仍可继续查看。</p>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn btn-outline" @click="logoutOpen = false">再想想</button>
        <button type="button" class="btn btn-dark" :disabled="loggingOut" data-testid="logout-confirm" @click="confirmLogout">
          {{ loggingOut ? '正在退出…' : '确认退出' }}
        </button>
      </template>
    </AppModal>

    <UnconfiguredModal v-model="unconfiguredOpen" :status="unconfiguredStatus" />
  </main>
</template>

<style scoped>
.home-page {
  background: var(--bg);
}

.home-hero {
  position: relative;
  overflow: hidden;
  padding: 16px 18px 52px;
  color: #fff3e1;
  background:
    radial-gradient(circle at 88% 10%, rgba(243, 187, 84, 0.42), transparent 38%),
    radial-gradient(circle at 6% 94%, rgba(216, 117, 100, 0.24), transparent 40%),
    linear-gradient(155deg, #3a2920 0%, #493023 52%, #68422a 100%);
  border-radius: 0 0 34px 34px;
}

.hero-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.brand-line {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.brand-dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 29px;
  height: 29px;
  border-radius: 10px;
  color: #4a2f16;
  background: linear-gradient(140deg, #ffe0a3, #efb34e);
}

.brand-sep {
  opacity: 0.4;
}

.brand-sub {
  font-size: 11.5px;
  font-weight: 500;
  letter-spacing: 0.06em;
  color: rgba(255, 236, 210, 0.68);
}

.bell-btn {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  border: 1px solid rgba(255, 233, 203, 0.2);
  background: rgba(255, 244, 228, 0.1);
  color: #ffeed8;
  backdrop-filter: blur(8px);
}

.bell-badge {
  position: absolute;
  top: -3px;
  right: -4px;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  border: 2px solid #4a3023;
  background: #e2604e;
  color: #fff;
  font-size: 10px;
  font-weight: 700;
  line-height: 14px;
  text-align: center;
}

.profile-row {
  display: flex;
  align-items: center;
  gap: 13px;
  margin-top: 22px;
}

.avatar-btn {
  padding: 0;
  border: none;
  background: none;
  border-radius: 50%;
}

.avatar-lg {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 62px;
  height: 62px;
  border-radius: 50%;
  color: #fff9ee;
  border: 2px solid rgba(255, 244, 227, 0.45);
  box-shadow: 0 10px 22px rgba(0, 0, 0, 0.22);
}

.hello {
  font-size: 12px;
  color: rgba(255, 236, 211, 0.66);
}

.profile-name {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 1px;
  padding: 0;
  border: none;
  background: none;
  color: #fff6e8;
  font-size: 22px;
  font-weight: 700;
  line-height: 1.3;
}

.profile-name .app-icon {
  opacity: 0.6;
}

.profile-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 7px;
}

.glass-tag {
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 10.5px;
  color: #ffebd0;
  background: rgba(255, 243, 225, 0.12);
  border: 1px solid rgba(255, 234, 205, 0.14);
}

.glass-tag.warn {
  color: #ffd9c9;
  border-color: rgba(255, 180, 154, 0.35);
}

.member-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  margin-top: 18px;
  padding: 10px 12px;
  border-radius: 15px;
  border: 1px solid rgba(255, 223, 176, 0.24);
  background: linear-gradient(100deg, rgba(240, 183, 84, 0.22), rgba(255, 239, 211, 0.08));
  color: #ffebc7;
  backdrop-filter: blur(10px);
  text-align: left;
}

.member-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12.5px;
}

.member-days {
  font-size: 11px;
  color: rgba(255, 235, 205, 0.68);
}

.home-body {
  position: relative;
  z-index: 2;
  margin-top: -32px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}

.stat-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 12px 4px 10px;
  border-radius: 19px;
  border: 1px solid rgba(255, 255, 255, 0.85);
  background: var(--surface);
  box-shadow: 0 8px 22px rgba(70, 42, 20, 0.1);
  transition: transform 0.14s ease;
}

.stat-card:active {
  transform: scale(0.96);
}

.stat-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 31px;
  height: 31px;
  border-radius: 11px;
  background: var(--primary-soft);
  color: var(--primary-deep);
  margin-bottom: 3px;
}

.stat-icon.sage { background: #eaf2e7; color: #5d7d59; }
.stat-icon.coral { background: #fcece8; color: #c36554; }
.stat-icon.plum { background: #f2e9ee; color: #7c5b6b; }

.stat-num {
  font-size: 21px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--ink);
}

.stat-label {
  font-size: 10.5px;
  color: var(--muted);
}

.plan-card {
  margin-top: 14px;
  padding: 16px;
  border-radius: 24px;
  background:
    radial-gradient(circle at 100% 0%, rgba(238, 187, 102, 0.2), transparent 44%),
    var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: var(--shadow-md);
}

.plan-kicker {
  font-size: 10.5px;
  color: var(--muted);
  letter-spacing: 0.02em;
}

.plan-title {
  margin-top: 1px;
  font-size: 15.5px;
  font-weight: 700;
  line-height: 1.35;
}

.plan-progress-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 13px;
}

.today-task {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 11px;
  padding: 10px 11px;
  border-radius: 15px;
  background: var(--surface-2);
  border: 1px solid rgba(104, 73, 48, 0.07);
}

.task-dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 25px;
  height: 25px;
  flex-shrink: 0;
  border-radius: 50%;
  background: #f6e2be;
  color: #a66c20;
}

.task-dot.done {
  background: #dcebd9;
  color: #4d7a56;
}

.plan-foot {
  margin-top: 11px;
}

.streak-card {
  margin-top: 12px;
  padding: 15px 16px;
  border-radius: 22px;
  background: linear-gradient(140deg, #fffaf1, #fdf3e2);
  border: 1px solid rgba(220, 174, 102, 0.24);
  box-shadow: var(--shadow-sm);
}

.streak-flame {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 14px;
  color: #a8661d;
  background: linear-gradient(140deg, #ffe3ad, #f3bf63);
}

.streak-number {
  font-size: 13px;
  color: var(--ink-2);
  line-height: 1.2;
}

.streak-number span {
  font-size: 26px;
  font-weight: 700;
  color: var(--ink);
}

.mini-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 999px;
  background: #e2604e;
  color: #fff;
  font-size: 10px;
  font-weight: 700;
}

.asset-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}

.asset-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 12px 4px;
  border-radius: 18px;
  border: 1px solid rgba(255, 255, 255, 0.8);
  background: var(--surface);
  box-shadow: var(--shadow-sm);
}

.asset-card.wide {
  grid-column: span 4;
  flex-direction: row;
  gap: 10px;
  padding: 11px 13px;
}

.asset-num {
  font-size: 19px;
  font-weight: 700;
  line-height: 1.1;
}

.asset-label {
  font-size: 11px;
  color: var(--muted);
}

.integration-card {
  border-radius: 22px;
  padding: 4px 14px;
  background: repeating-linear-gradient(-45deg, #fbf6ee, #fbf6ee 10px, #f8f1e7 10px, #f8f1e7 20px);
  border: 1px dashed rgba(122, 95, 68, 0.3);
}

.integration-row {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 11px 0;
  border: none;
  background: transparent;
}

.integration-row + .integration-row {
  border-top: 1px dashed rgba(122, 95, 68, 0.2);
}

.status-dot {
  width: 8px;
  height: 8px;
  flex-shrink: 0;
  border-radius: 50%;
  background: #b8a696;
  box-shadow: 0 0 0 3px rgba(184, 166, 150, 0.2);
}

.logout-btn {
  margin-top: 22px;
  color: var(--ink-2);
}
</style>
