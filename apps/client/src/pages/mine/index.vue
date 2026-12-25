<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbTag from '@/components/HbTag.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { maskPhone } from '@/utils/format'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()

const demo = computed(() => appStore.demoOverview)
const user = computed(() => userStore.user)
const isDemoAccount = computed(() => appStore.isDemoMode && userStore.isDemoAccount)
const isLoggedIn = computed(() => userStore.isLoggedIn)
const demoStats = computed(() => (appStore.isDemoMode ? demo.value?.stats : undefined))

const membershipLabel = computed(() => {
  const level = user.value?.membership_level || 'normal'
  if (level === 'annual_member') return '年度会员'
  if (level === 'honey_member') return '小蜜会员'
  return '普通用户'
})

/**
 * 4 项权益数字块。
 * 无数据时不显示「—」破折号：未登录显示「登录后查看」，已登录但能力未接入显示「未接入」。
 */
const benefits = computed(() => {
  const stats = demoStats.value
  const fallback = isLoggedIn.value ? '未接入' : '登录后查看'
  const rows = [
    { label: '优惠券', value: stats ? String(stats.coupons) : fallback, unit: stats ? '张' : '', url: ROUTES.coupons, demo: Boolean(stats) },
    { label: '蜜豆', value: stats ? String(stats.points) : fallback, unit: stats ? '颗' : '', url: ROUTES.points, demo: Boolean(stats) },
    { label: '收藏', value: stats ? String(stats.favorites) : fallback, unit: stats ? '款' : '', url: ROUTES.favorites, demo: Boolean(stats) },
    { label: '报告', value: stats ? String(stats.reports) : fallback, unit: stats ? '份' : '', url: '/pages/report/index', demo: Boolean(stats) }
  ]
  return rows
})

const hasNumeric = computed(() => Boolean(demoStats.value))

/** 统一列表项：所有分区共用同一套样式（图标 + 标题 + 说明 + 右箭头 + 可选标签） */
interface MineRow {
  label: string
  desc: string
  icon: string
  url?: string
  tab?: 'report' | 'detect'
  badge?: string
  danger?: boolean
}

const memberRows = computed<MineRow[]>(() => [
  {
    label: '优惠券',
    desc: appStore.isDemoMode ? '演示券，不可真实核销' : '优惠券能力尚未接入',
    icon: 'wallet',
    url: ROUTES.coupons,
    badge: appStore.isDemoMode ? '演示' : '未接入'
  },
  {
    label: '会员中心',
    desc: '会员价格与支付由后台配置',
    icon: 'vip',
    url: ROUTES.membership,
    badge: appStore.isDemoMode ? '演示' : '未接入'
  },
  {
    label: '蜜豆明细',
    desc: appStore.isDemoMode ? '演示积分流水' : '积分账户尚未接入',
    icon: 'medal',
    url: ROUTES.points,
    badge: appStore.isDemoMode ? '演示' : '未接入'
  },
  {
    label: '邀请好友',
    desc: '奖励与分享机制默认关闭',
    icon: 'gift',
    url: ROUTES.invite,
    badge: '未启用'
  }
])

const toolRows: MineRow[] = [
  { label: '成分百科', desc: '按名称或 INCI 查成分', icon: 'search', url: ROUTES.ingredients },
  { label: '商品对比', desc: '最多同时对比 3 款', icon: 'tune', url: ROUTES.compare },
  { label: '21 天养护计划', desc: '打卡进度与阶段奖励', icon: 'calendar', url: ROUTES.carePlan },
  { label: '趋势记录', desc: '历次报告的变化趋势', icon: 'up', url: ROUTES.trend },
  { label: '订阅提醒', desc: '提醒模板尚未配置', icon: 'notification', url: ROUTES.subscribe, badge: '未启用' },
  { label: '消息通知', desc: appStore.isDemoMode ? '演示消息列表' : '暂无真实消息', icon: 'chatbubble', url: ROUTES.notifications, badge: appStore.isDemoMode ? '演示' : '' },
  { label: '帮助中心', desc: '常见问题与使用说明', icon: 'help', url: ROUTES.help },
  { label: '意见反馈', desc: '报告不准或功能建议', icon: 'chat', url: ROUTES.feedback }
]

const accountRows: MineRow[] = [
  { label: '个人资料', desc: '昵称、城市与洗护偏好', icon: 'person', url: ROUTES.profile },
  { label: '手机号管理', desc: user.value?.phone ? `已绑定 ${maskPhone(user.value.phone)}` : '绑定状态与换绑说明', icon: 'phone', url: ROUTES.bindPhone },
  { label: '隐私与授权', desc: '查看并撤回已授予的授权', icon: 'locked', url: ROUTES.privacyAuth },
  { label: '设置与安全', desc: '运行模式、服务状态与安全说明', icon: 'gear', url: ROUTES.settings },
  { label: '关于发小蜜', desc: '品牌故事、版本与声明', icon: 'info', url: ROUTES.about },
  { label: '账号注销', desc: '注销账号与数据清理说明', icon: 'trash', url: ROUTES.deleteAccount, danger: true }
]

onShow(async () => {
  await ensureSessionForMode()
  if (!appStore.isDemoMode && userStore.isLoggedIn) {
    try {
      await userStore.fetchMe()
    } catch (e) {
      // 凭证失效时请求层会自动清理
    }
  }
})

function openBenefit(url: string) {
  if (url === '/pages/report/index') {
    goTab('report')
    return
  }
  go(url)
}

function openRow(row: MineRow) {
  if (row.tab) {
    goTab(row.tab)
    return
  }
  if (row.url) go(row.url)
}

function handleLogout() {
  uni.showModal({
    title: '退出登录',
    content: appStore.isDemoMode ? '退出后将返回登录页，可随时重新进入演示账号。' : '退出后需要重新登录才能查看报告与养护记录。',
    confirmText: '退出登录',
    cancelText: '取消',
    success: async (res) => {
      if (!res.confirm) return
      await userStore.logout()
      appStore.demoOverview = null
      uni.reLaunch({ url: ROUTES.login })
    }
  })
}
</script>

<template>
  <HbPage title="我的发小蜜" tab="mine" right-text="设置" @nav-right="go(ROUTES.settings)">
    <HbModeBanner text="演示模式 · 本页数字与记录均为演示数据" />

    <!-- 用户卡（三态共用一套骨架，只改文案与徽标） -->
    <view class="mc">
      <view class="mc__top">
        <image class="mc__avatar" :src="user?.avatar_url || '/static/brand/bee-avatar.png'" mode="aspectFill" />
        <view class="mc__info">
          <view class="mc__name-row">
            <text class="mc__name">{{ isLoggedIn && user ? user.nickname : '未登录的小蜜蜂' }}</text>
            <text v-if="isDemoAccount" class="mc__badge">演示账号</text>
            <text v-else-if="isLoggedIn" class="mc__badge mc__badge--vip">{{ membershipLabel }}</text>
            <text v-else class="mc__badge mc__badge--muted">未登录</text>
          </view>
          <text class="mc__meta">小蜜号：{{ isLoggedIn && user ? user.user_no : '登录后自动生成' }}</text>
          <view class="mc__phone-row">
            <text class="mc__meta mc__meta--inline">
              手机号：{{ user?.phone ? maskPhone(user.phone) : isDemoAccount ? '138****8000' : '未绑定' }}
            </text>
            <text v-if="isDemoAccount" class="mc__phone-tag">演示</text>
            <text v-else-if="!user?.phone && isLoggedIn" class="mc__bind" @click="go(ROUTES.bindPhone)">去绑定</text>
          </view>
        </view>
      </view>

      <view class="mc__actions">
        <template v-if="isLoggedIn">
          <HbButton variant="soft" size="md" icon="person" @click="go(ROUTES.profile)">个人资料</HbButton>
          <HbButton variant="soft" size="md" icon="gear" @click="go(ROUTES.settings)">设置</HbButton>
        </template>
        <template v-else>
          <HbButton size="md" @click="go(ROUTES.login)">登录 / 注册</HbButton>
          <HbButton variant="soft" size="md" @click="go(ROUTES.bindPhone)">绑定手机号</HbButton>
        </template>
      </view>

      <text class="mc__hint">
        {{ isDemoAccount ? '演示账号与正式数据完全隔离，仅用于展示产品流程。' : isLoggedIn ? '已登录 · 检测记录、报告与养护计划将同步到账号。' : '登录后同步检测记录、报告与养护计划。' }}
      </text>
    </view>

    <!-- 我的权益（数字块：无数据显示「登录后查看」而不是破折号） -->
    <view class="hb-mt-4">
      <view class="hb-between">
        <text class="mc-title">我的权益</text>
        <HbTag v-if="hasNumeric" variant="gold">演示数据</HbTag>
      </view>
      <view class="benefits">
        <view v-for="item in benefits" :key="item.label" class="benefit" @click="openBenefit(item.url)">
          <view class="benefit__value-row">
            <text v-if="hasNumeric" class="benefit__value">{{ item.value }}</text>
            <text v-else class="benefit__value-text">{{ item.value }}</text>
            <text v-if="hasNumeric && item.unit" class="benefit__unit">{{ item.unit }}</text>
          </view>
          <text class="benefit__label">{{ item.label }}</text>
        </view>
      </view>
      <text class="benefits__note">
        {{ hasNumeric ? '以上数字来自演示快照，非真实账户数据。' : '优惠券、蜜豆与收藏数据需接入后端账户能力后展示。' }}
      </text>
    </view>

    <!-- 21 天养护打卡 -->
    <view class="hb-mt-5">
      <view class="hb-between">
        <text class="mc-title">21 天养护打卡</text>
        <text class="mc-link" @click="go(ROUTES.carePlan)">查看计划 ›</text>
      </view>
      <HbCard v-if="appStore.isDemoMode && demo" class="hb-mt-3">
        <view class="hb-between">
          <text class="care-title">{{ demo.care_plan.title }}</text>
          <text class="care-day">第 {{ demo.care_plan.current_day }} 天</text>
        </view>
        <view class="care-metrics">
          <view class="care-metric">
            <text class="care-metric__num">{{ demo.care_plan.streak_days }}</text>
            <text class="care-metric__label">连续打卡</text>
          </view>
          <view class="care-metric">
            <text class="care-metric__num">{{ demo.care_plan.completed_days }}</text>
            <text class="care-metric__label">累计完成</text>
          </view>
          <view class="care-metric">
            <text class="care-metric__num">+{{ demo.care_plan.today_task.points_reward }}</text>
            <text class="care-metric__label">今日蜜豆</text>
          </view>
        </view>
        <view class="care-bar">
          <view class="care-bar__fill" :style="{ width: demo.care_plan.progress_percent + '%' }" />
          <view v-for="day in [7, 14, 21]" :key="day" class="care-bar__pin" :style="{ left: `${(day / 21) * 100}%` }" />
        </view>
        <view class="care-pins">
          <text class="care-pins__label">阶段奖励：第 7 / 14 / 21 天（演示规则）</text>
        </view>
        <HbButton size="md" class="hb-mt-3" :variant="demo.care_plan.today_checked_in ? 'soft' : 'primary'" :disabled="demo.care_plan.today_checked_in" @click="go(ROUTES.checkin)">
          {{ demo.care_plan.today_checked_in ? '今日已打卡（演示）' : '立即打卡' }}
        </HbButton>
      </HbCard>
      <HbCard v-else class="hb-mt-3">
        <HbEmpty
          compact
          :title="isLoggedIn ? '还没有养护计划' : '登录后开启 21 天养护'"
          desc="完成首次检测后可生成专属养护计划；第 7、14、21 天设有阶段奖励。"
          :action-text="isLoggedIn ? '去检测' : '去登录'"
          @action="isLoggedIn ? goTab('detect') : go(ROUTES.login)"
        />
      </HbCard>
    </view>

    <!-- 列表样式 A：会员与权益 -->
    <view class="hb-mt-5">
      <text class="mc-title">会员与权益</text>
      <view class="rows">
        <view v-for="row in memberRows" :key="row.label" class="row" @click="openRow(row)">
          <view class="row__icon"><uni-icons :type="row.icon" size="17" color="#C84262" /></view>
          <view class="row__main">
            <view class="row__title-row">
              <text class="row__label">{{ row.label }}</text>
              <text v-if="row.badge" class="row__badge">{{ row.badge }}</text>
            </view>
            <text class="row__desc">{{ row.desc }}</text>
          </view>
          <uni-icons type="right" size="14" color="#8D837C" />
        </view>
      </view>
      <text class="rows__note">会员、优惠券与积分能力在支付与账户模块上线后启用；当前入口只展示演示数据或「未接入」说明。</text>
    </view>

    <!-- 列表样式 A：常用工具 -->
    <view class="hb-mt-5">
      <text class="mc-title">常用工具</text>
      <view class="rows">
        <view v-for="row in toolRows" :key="row.label" class="row" @click="openRow(row)">
          <view class="row__icon row__icon--gold"><uni-icons :type="row.icon" size="17" color="#9A681C" /></view>
          <view class="row__main">
            <view class="row__title-row">
              <text class="row__label">{{ row.label }}</text>
              <text v-if="row.badge" class="row__badge">{{ row.badge }}</text>
            </view>
            <text class="row__desc">{{ row.desc }}</text>
          </view>
          <uni-icons type="right" size="14" color="#8D837C" />
        </view>
      </view>
    </view>

    <!-- 列表样式 A：账号与安全（危险项单独标色） -->
    <view class="hb-mt-5">
      <text class="mc-title">账号与安全</text>
      <view class="rows">
        <view v-for="row in accountRows" :key="row.label" class="row" @click="openRow(row)">
          <view class="row__icon" :class="row.danger ? 'row__icon--danger' : 'row__icon--plain'">
            <uni-icons :type="row.icon" size="17" :color="row.danger ? '#C93D4F' : '#716963'" />
          </view>
          <view class="row__main">
            <text class="row__label" :class="{ 'row__label--danger': row.danger }">{{ row.label }}</text>
            <text class="row__desc">{{ row.desc }}</text>
          </view>
          <uni-icons type="right" size="14" color="#8D837C" />
        </view>
      </view>
    </view>

    <view class="mine-footer">
      <HbButton variant="ghost" size="md" @click="handleLogout">退出登录</HbButton>
      <text class="mine-footer__copy">HairBee 2.0 · 日常洗护参考，不作为医疗诊断依据</text>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
/* ---------- 用户卡 ---------- */
.mc {
  border-radius: var(--hb-radius-lg);
  padding: 16px;
  background: var(--hb-gradient-warm);
}

.mc__top {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
}

.mc__avatar {
  width: 60px;
  height: 60px;
  border-radius: 50%;
  border: 2px solid var(--hb-surface);
  background: var(--hb-surface);
  flex-shrink: 0;
}

.mc__info {
  flex: 1;
  min-width: 0;
}

.mc__name-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.mc__name {
  font-size: var(--hb-font-lg);
  font-weight: 700;
  color: var(--hb-text);
  max-width: 148px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.mc__badge {
  padding: 1px 7px;
  border-radius: var(--hb-radius-pill);
  background: rgba(255, 255, 255, 0.8);
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-gold-ink);
  flex-shrink: 0;
}

.mc__badge--vip {
  color: var(--hb-primary-dark);
}

.mc__badge--muted {
  color: var(--hb-text-2);
}

.mc__meta {
  display: block;
  margin-top: 4px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.mc__meta--inline {
  display: inline;
  margin-top: 0;
}

.mc__phone-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
}

.mc__phone-tag {
  font-size: var(--hb-font-xs);
  color: var(--hb-gold-ink);
  background: rgba(255, 255, 255, 0.75);
  border-radius: var(--hb-radius-sm);
  padding: 0 4px;
}

.mc__bind {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.mc__actions {
  display: flex;
  flex-direction: row;
  gap: 10px;
  margin-top: 14px;
}

.mc__hint {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-2);
}

/* ---------- 区块标题 ---------- */
.mc-title {
  font-size: var(--hb-font-lg);
  font-weight: 600;
  color: var(--hb-text);
}

.mc-link {
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
  font-weight: 500;
}

/* ---------- 权益数字块 ---------- */
.benefits {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 10px;
}

.benefit {
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  padding: 12px 4px 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  box-shadow: var(--hb-shadow-card);
}

.benefit__value-row {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  gap: 1px;
  min-height: 26px;
}

.benefit__value {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.2;
}

.benefit__unit {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.benefit__value-text {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  line-height: 26px;
}

.benefit__label {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-2);
}

.benefits__note {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-3);
}

/* ---------- 养护卡 ---------- */
.care-title {
  font-size: var(--hb-font-md);
  font-weight: 600;
  color: var(--hb-text);
  flex: 1;
  min-width: 0;
}

.care-day {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  color: var(--hb-primary-dark);
  flex-shrink: 0;
}

.care-metrics {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 12px;
}

.care-metric {
  flex: 1;
  background: var(--hb-neutral-soft);
  border-radius: var(--hb-radius-md);
  padding: 9px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.care-metric__num {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.care-metric__label {
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.care-bar {
  position: relative;
  margin-top: 14px;
  height: 8px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
  overflow: visible;
}

.care-bar__fill {
  height: 100%;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
}

.care-bar__pin {
  position: absolute;
  top: -2px;
  width: 3px;
  height: 12px;
  border-radius: 2px;
  background: var(--hb-accent);
  transform: translateX(-1px);
}

.care-pins {
  margin-top: 8px;
}

.care-pins__label {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

/* ---------- 统一列表项 ---------- */
.rows {
  margin-top: 10px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
  padding: 2px 14px;
}

.rows__note {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-xs);
  line-height: 1.55;
  color: var(--hb-text-3);
}

.row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 10px;
  min-height: 56px;
  padding: 11px 0;
  border-bottom: 1px solid var(--hb-line);
}

.row:last-child {
  border-bottom: none;
}

.row__icon {
  width: 34px;
  height: 34px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-primary-soft);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.row__icon--gold {
  background: var(--hb-accent-soft);
}

.row__icon--plain {
  background: var(--hb-neutral-soft);
}

.row__icon--danger {
  background: rgba(201, 61, 79, 0.08);
}

.row__main {
  flex: 1;
  min-width: 0;
}

.row__title-row {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
}

.row__label {
  font-size: var(--hb-font-base);
  font-weight: 500;
  color: var(--hb-text);
}

.row__label--danger {
  color: var(--hb-danger);
}

.row__badge {
  padding: 0 6px;
  border-radius: var(--hb-radius-sm);
  background: var(--hb-warning-soft);
  font-size: var(--hb-font-xs);
  line-height: 17px;
  color: var(--hb-warning-ink);
  flex-shrink: 0;
}

.row__desc {
  display: block;
  margin-top: 2px;
  font-size: var(--hb-font-xs);
  line-height: 1.5;
  color: var(--hb-text-3);
}

/* ---------- 底部 ---------- */
.mine-footer {
  margin-top: 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.mine-footer__copy {
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  text-align: center;
}
</style>
