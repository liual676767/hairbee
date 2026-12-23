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
import { APP_VERSION } from '@/config/env'

const appStore = useAppStore()
const userStore = useUserStore()

const demo = computed(() => appStore.demoOverview)
const user = computed(() => userStore.user)
const isDemoAccount = computed(() => appStore.isDemoMode && userStore.isDemoAccount)
const isLoggedIn = computed(() => userStore.isLoggedIn)

const membershipLabel = computed(() => {
  const level = user.value?.membership_level || 'normal'
  if (level === 'annual_member') return '年度会员'
  if (level === 'honey_member') return '小蜜会员'
  return '普通用户'
})

const benefits = computed(() => {
  const demoStats = demo.value?.stats
  const showDemo = appStore.isDemoMode && demoStats
  return [
    { label: '优惠券', value: showDemo ? String(demoStats.coupons) : '—', icon: 'coupon', url: ROUTES.coupons },
    { label: '蜜豆', value: showDemo ? String(demoStats.points) : '—', icon: 'medal', url: ROUTES.points },
    { label: '收藏', value: showDemo ? String(demoStats.favorites) : '—', icon: 'heart', url: ROUTES.favorites },
    { label: '报告', value: showDemo ? String(demoStats.reports) : '—', icon: 'list', url: '/pages/report/index' }
  ]
})

const tools = [
  { label: '趋势记录', icon: 'up', url: ROUTES.trend },
  { label: '订阅提醒', icon: 'notification', url: ROUTES.subscribe },
  { label: '在线客服', icon: 'headphones', url: ROUTES.help },
  { label: '邀请好友', icon: 'personadd', url: ROUTES.invite },
  { label: '成分查询', icon: 'search', url: ROUTES.ingredients },
  { label: '商品对比', icon: 'tune', url: ROUTES.compare },
  { label: '我的反馈', icon: 'chat', url: ROUTES.feedback },
  { label: '帮助中心', icon: 'help', url: ROUTES.help }
]

const securityItems = [
  { label: '会员管理', desc: '会员套餐与权益说明', url: ROUTES.membership },
  { label: '手机号管理', desc: '绑定状态与换绑说明', url: ROUTES.bindPhone },
  { label: '授权管理', desc: '查看并撤回已授予的授权', url: ROUTES.privacyAuth },
  { label: '隐私设置', desc: '隐私政策与数据使用说明', url: ROUTES.privacyAuth },
  { label: '数据管理', desc: '报告、照片与聊天记录管理', url: ROUTES.privacyAuth },
  { label: '账号注销', desc: '注销账号与数据清理说明', url: ROUTES.deleteAccount },
  { label: '关于发小蜜', desc: '品牌故事、版本与声明', url: ROUTES.about }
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
    <HbModeBanner text="演示模式 · 以下数据均为演示数据" />

    <!-- 顶部用户信息卡片 -->
    <view class="mine-card">
      <view class="mine-card__top">
        <image class="mine-card__avatar" :src="user?.avatar_url || '/static/brand/bee-avatar.png'" mode="aspectFill" />
        <view class="mine-card__info">
          <view class="hb-row hb-gap-2">
            <text class="mine-card__name">{{ isLoggedIn && user ? user.nickname : '未登录的小蜜蜂' }}</text>
            <text v-if="isDemoAccount" class="mine-card__badge">演示账号</text>
            <text v-else-if="isLoggedIn" class="mine-card__badge mine-card__badge--vip">{{ membershipLabel }}</text>
          </view>
          <text class="mine-card__no">小蜜号：{{ isLoggedIn && user ? user.user_no : '登录后自动生成' }}</text>
          <text class="mine-card__phone">
            手机号：{{ user?.phone ? maskPhone(user.phone) : isDemoAccount ? '138****8000（演示数据）' : '未绑定' }}
            <text v-if="!user?.phone && !isDemoAccount && isLoggedIn" class="mine-card__bind" @click="go(ROUTES.bindPhone)">去绑定</text>
          </text>
        </view>
      </view>

      <view v-if="isLoggedIn" class="mine-card__actions">
        <HbButton variant="soft" size="md" icon="person" @click="go(ROUTES.profile)">个人资料</HbButton>
        <HbButton variant="soft" size="md" icon="gear" @click="go(ROUTES.settings)">设置</HbButton>
      </view>
      <view v-else class="mine-card__actions">
        <HbButton size="md" @click="go(ROUTES.login)">登录 / 注册</HbButton>
        <HbButton variant="secondary" size="md" @click="go(ROUTES.bindPhone)">绑定手机号</HbButton>
      </view>
      <text class="mine-card__hint">{{ isDemoAccount ? '演示账号与正式数据隔离，仅用于展示产品流程。' : '登录后同步检测记录、报告与养护计划。' }}</text>
    </view>

    <!-- 我的权益 -->
    <view class="hb-mt-4">
      <view class="hb-between">
        <text class="hb-card-title">我的权益</text>
        <text v-if="isDemoAccount" class="hb-muted">演示数据</text>
      </view>
      <view class="benefit-grid">
        <view v-for="item in benefits" :key="item.label" class="benefit-item hb-press" @click="openBenefit(item.url)">
          <text class="benefit-item__value">{{ item.value }}</text>
          <text class="benefit-item__label">{{ item.label }}</text>
        </view>
      </view>
    </view>

    <!-- 21 天养护打卡 -->
    <view class="hb-mt-5">
      <view class="hb-between hb-mb-2">
        <text class="hb-card-title">21 天养护打卡</text>
        <text class="hb-link hb-press" @click="go(ROUTES.carePlan)">查看计划</text>
      </view>
      <HbCard v-if="appStore.isDemoMode && demo">
        <view class="hb-between">
          <view class="hb-row hb-gap-2">
            <text class="care-title">{{ demo.care_plan.title }}</text>
            <HbTag variant="gold">演示数据</HbTag>
          </view>
          <text class="care-day">第 {{ demo.care_plan.current_day }} 天</text>
        </view>
        <text class="hb-muted care-sub">{{ demo.care_plan.subtitle }}</text>
        <view class="care-metrics">
          <view class="care-metric"><text class="care-metric__num">{{ demo.care_plan.streak_days }}</text><text class="care-metric__label">连续打卡</text></view>
          <view class="care-metric"><text class="care-metric__num">{{ demo.care_plan.completed_days }}</text><text class="care-metric__label">累计完成</text></view>
          <view class="care-metric"><text class="care-metric__num">+{{ demo.care_plan.today_task.points_reward }}</text><text class="care-metric__label">今日蜜豆</text></view>
        </view>
        <view class="care-bar"><view class="care-bar__fill" :style="{ width: demo.care_plan.progress_percent + '%' }" /></view>
        <text class="hb-muted care-reward">{{ demo.care_plan.stage_rewards }}</text>
        <HbButton size="md" class="hb-mt-3" :disabled="demo.care_plan.today_checked_in" @click="go(ROUTES.checkin)">
          {{ demo.care_plan.today_checked_in ? '今日已打卡（演示）' : '立即打卡' }}
        </HbButton>
      </HbCard>
      <HbCard v-else>
        <HbEmpty
          compact
          :title="isLoggedIn ? '还没有养护计划' : '登录后开启 21 天养护'"
          desc="完成首次检测后可生成专属养护计划，每天打卡积累蜜豆；第 7、14、21 天设有阶段奖励。"
          :action-text="isLoggedIn ? '去检测' : '去登录'"
          @action="isLoggedIn ? goTab('detect') : go(ROUTES.login)"
        />
      </HbCard>
    </view>

    <!-- 会员与优惠券 -->
    <view class="member-grid">
      <view class="member-card hb-press" @click="go(ROUTES.coupons)">
        <view class="member-card__icon"><uni-icons type="coupon" size="20" color="#C84262" /></view>
        <text class="member-card__value">{{ appStore.isDemoMode && demo ? demo.stats.coupons + ' 张' : '—' }}</text>
        <text class="member-card__label">可用优惠券</text>
        <text class="member-card__link">查看优惠券 ›</text>
      </view>
      <view class="member-card hb-press" @click="go(ROUTES.membership)">
        <view class="member-card__icon member-card__icon--gold"><uni-icons type="vip" size="20" color="#B07A14" /></view>
        <text class="member-card__value">{{ membershipLabel }}</text>
        <text class="member-card__label">当前会员等级</text>
        <text class="member-card__link">查看会员权益 ›</text>
      </view>
    </view>

    <!-- 邀请好友 -->
    <view class="invite-card">
      <view class="invite-card__text">
        <text class="invite-card__title">邀请好友一起科学洗护</text>
        <text class="invite-card__desc">邀请码：{{ isDemoAccount ? 'DEMO2026' : isLoggedIn ? user?.user_no : '登录后生成' }} · 邀请状态：{{ appStore.isDemoMode && demo ? demo.stats.invitations + ' 位好友' : '暂无记录' }}</text>
        <text class="invite-card__rule">邀请奖励与分享机制默认关闭，仅在核实平台规则并完成合规配置后启用。</text>
      </view>
      <view class="invite-card__bee">
        <uni-icons type="gift" size="26" color="#B07A14" />
      </view>
      <view class="invite-card__action">
        <HbButton variant="gold" size="md" :block="false" @click="go(ROUTES.invite)">邀请好友</HbButton>
      </view>
    </view>

    <!-- 常用工具 -->
    <view class="hb-mt-5">
      <text class="hb-card-title">常用工具</text>
      <view class="tool-grid">
        <view v-for="tool in tools" :key="tool.label" class="tool-item hb-press" @click="go(tool.url)">
          <view class="tool-item__icon"><uni-icons :type="tool.icon" size="20" color="#C84262" /></view>
          <text class="tool-item__label">{{ tool.label }}</text>
        </view>
      </view>
    </view>

    <!-- 会员与安全 -->
    <view class="hb-mt-5">
      <text class="hb-card-title">会员与安全</text>
      <HbCard class="hb-mt-3" padding="4px 16px">
        <view v-for="item in securityItems" :key="item.label" class="security-item hb-press" @click="go(item.url)">
          <view class="security-item__main">
            <text class="security-item__label">{{ item.label }}</text>
            <text class="security-item__desc">{{ item.desc }}</text>
          </view>
          <uni-icons type="right" size="15" color="#B9AEA7" />
        </view>
      </HbCard>
    </view>

    <view class="mine-footer">
      <HbButton variant="ghost" size="md" @click="handleLogout">退出登录</HbButton>
      <text class="mine-footer__version">发小蜜 HairBee v{{ APP_VERSION }} · 第一阶段基础版本</text>
      <text class="mine-footer__copy">日常洗护参考，不作为医疗诊断依据</text>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.mine-card {
  border-radius: 22px;
  padding: 18px 16px 16px;
  background: linear-gradient(145deg, #ffe3e8 0%, #ffd8cf 55%, #ffe8ca 100%);
  position: relative;
  overflow: hidden;
}

.mine-card__top {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
}

.mine-card__avatar {
  width: 62px;
  height: 62px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.85);
  background: #fff;
  flex-shrink: 0;
}

.mine-card__info {
  flex: 1;
  min-width: 0;
}

.mine-card__name {
  font-size: 19px;
  font-weight: 700;
  color: var(--hb-text);
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mine-card__badge {
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.75);
  color: #7c5206;
  font-weight: 600;
  flex-shrink: 0;
}

.mine-card__badge--vip {
  color: var(--hb-primary-dark);
}

.mine-card__no {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--hb-text-2);
}

.mine-card__phone {
  display: block;
  margin-top: 2px;
  font-size: 12px;
  color: var(--hb-text-2);
}

.mine-card__bind {
  color: var(--hb-primary-dark);
  font-weight: 600;
  margin-left: 4px;
}

.mine-card__actions {
  display: flex;
  flex-direction: row;
  gap: 10px;
  margin-top: 14px;
}

.mine-card__hint {
  display: block;
  margin-top: 10px;
  font-size: 11px;
  color: #7d665c;
}

.benefit-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 10px;
}

.benefit-item {
  background: #fff;
  border-radius: 16px;
  padding: 12px 4px 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  box-shadow: var(--hb-shadow-card);
}

.benefit-item__value {
  font-size: 21px;
  font-weight: 700;
  color: var(--hb-text);
  line-height: 1.25;
  font-variant-numeric: tabular-nums;
}

.benefit-item__label {
  font-size: 12px;
  color: var(--hb-text-2);
}

.care-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--hb-text);
}

.care-day {
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}

.care-sub {
  display: block;
  margin-top: 3px;
}

.care-metrics {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-top: 12px;
}

.care-metric {
  flex: 1;
  background: #fbf6f3;
  border-radius: 12px;
  padding: 9px 4px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.care-metric__num {
  font-size: 19px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.care-metric__label {
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.care-bar {
  margin-top: 12px;
  height: 7px;
  border-radius: 999px;
  background: #f5ebe5;
  overflow: hidden;
}

.care-bar__fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #f7a6b4 0%, #ef627d 100%);
}

.care-reward {
  display: block;
  margin-top: 8px;
  line-height: 1.6;
}

.member-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 16px;
}

.member-card {
  background: #fff;
  border-radius: 18px;
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.member-card__icon {
  width: 36px;
  height: 36px;
  border-radius: 12px;
  background: rgba(239, 98, 125, 0.1);
  display: flex;
  align-items: center;
  justify-content: center;
}

.member-card__icon--gold {
  background: rgba(243, 184, 75, 0.18);
}

.member-card__value {
  margin-top: 10px;
  font-size: 19px;
  font-weight: 700;
  color: var(--hb-text);
}

.member-card__label {
  margin-top: 2px;
  font-size: 12px;
  color: var(--hb-text-3);
}

.member-card__link {
  margin-top: 8px;
  font-size: 12px;
  color: var(--hb-primary-dark);
  font-weight: 500;
}

.invite-card {
  margin-top: 12px;
  border-radius: 20px;
  padding: 16px;
  background: linear-gradient(135deg, #fff7e3 0%, #fdecc8 100%);
  position: relative;
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 8px;
}

.invite-card__text {
  flex: 1;
  min-width: 0;
  padding-right: 48px;
}

.invite-card__title {
  display: block;
  font-size: 15px;
  font-weight: 600;
  color: #5f3d00;
}

.invite-card__desc {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: #7c5206;
  line-height: 1.6;
}

.invite-card__rule {
  display: block;
  margin-top: 4px;
  font-size: 11px;
  color: #8a6a2c;
  line-height: 1.55;
}

.invite-card__bee {
  position: absolute;
  top: 14px;
  right: 14px;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
}

.invite-card__action {
  width: 100%;
  display: flex;
  justify-content: flex-end;
  margin-top: 4px;
}

.tool-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 10px;
}

.tool-item {
  background: #fff;
  border-radius: 16px;
  padding: 12px 2px 9px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  box-shadow: var(--hb-shadow-card);
}

.tool-item__icon {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: rgba(239, 98, 125, 0.08);
  display: flex;
  align-items: center;
  justify-content: center;
}

.tool-item__label {
  font-size: 12px;
  color: var(--hb-text);
  line-height: 1.3;
  white-space: nowrap;
}

.security-item {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 12px 0;
  border-bottom: 1px solid var(--hb-line);
  gap: 10px;
}

.security-item:last-child {
  border-bottom: none;
}

.security-item__main {
  flex: 1;
  min-width: 0;
}

.security-item__label {
  display: block;
  font-size: 14px;
  color: var(--hb-text);
  font-weight: 500;
}

.security-item__desc {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.mine-footer {
  margin-top: 22px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.mine-footer__version {
  font-size: 11px;
  color: var(--hb-text-3);
}

.mine-footer__copy {
  font-size: 11px;
  color: var(--hb-text-3);
}
</style>
