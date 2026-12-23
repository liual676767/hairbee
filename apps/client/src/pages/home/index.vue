<script setup lang="ts">
import { computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import HbSectionHead from '@/components/HbSectionHead.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { formatPrice, greetingByHour } from '@/utils/format'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()

const greeting = computed(() => greetingByHour())
const demo = computed(() => appStore.demoOverview)

onShow(async () => {
  await ensureSessionForMode()
  if (!appStore.isDemoMode && userStore.isLoggedIn) {
    try {
      await userStore.fetchMe()
    } catch (e) {
      // 凭证失效由请求层统一处理
    }
  }
})

const quickActions = [
  { label: 'AI 测发质', icon: 'scan', color: '#C84262', bg: 'rgba(239,98,125,0.1)', run: () => goTab('detect') },
  { label: '洗发水推荐', icon: 'gift', color: '#B07A14', bg: 'rgba(243,184,75,0.16)', run: () => goTab('recommend') },
  { label: '成分查询', icon: 'search', color: '#398F71', bg: 'rgba(57,143,113,0.1)', run: () => go(ROUTES.ingredients) },
  { label: 'AI 洗护顾问', icon: 'chat', color: '#B85742', bg: 'rgba(245,155,130,0.16)', run: () => go(ROUTES.advisor) }
]

const knowledgeTips = [
  { title: '清洁看头皮，护理看发尾', desc: '头皮偏油时重点清洁发根，护发素只涂抹发中至发尾，减少发尾负担。' },
  { title: '水温不宜过高', desc: '接近体温的温水更温和，冲洗时确保泡沫与护发素残留被洗净。' },
  { title: '湿发不直接入睡', desc: '洗发后先用毛巾按压吸水，再及时吹干发根与发尾。' }
]

function retryDemo() {
  appStore.loadDemoOverview(true).catch(() => null)
  ensureSessionForMode()
}
</script>

<template>
  <HbPage brand tab="home">
    <template #nav-right>
      <view class="home-bell hb-press" aria-label="消息通知" @click="go(ROUTES.notifications)">
        <uni-icons type="notification" size="21" color="#292421" />
      </view>
    </template>

    <HbModeBanner />

    <!-- 核心检测主视觉 -->
    <view class="hero">
      <view class="hero__glow" />
      <view class="hero__text">
        <text class="hero__greeting">{{ greeting }}</text>
        <text class="hero__title">你的头发，{{ '\n' }}值得更合适的洗护。</text>
        <text class="hero__sub">拍照 + 简单问卷，了解你的发质特点。</text>
      </view>
      <image class="hero__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
      <view class="hero__action">
        <HbButton size="lg" icon="scan" @click="goTab('detect')">立即测发质</HbButton>
        <text class="hero__meta">目标约 60 秒完成 · 个性化分析 · 洗护推荐</text>
      </view>
    </view>

    <!-- 四个快捷功能 -->
    <view class="quick-grid">
      <view v-for="item in quickActions" :key="item.label" class="quick-item hb-press" @click="item.run">
        <view class="quick-item__icon" :style="{ background: item.bg }">
          <uni-icons :type="item.icon" size="22" :color="item.color" />
        </view>
        <text class="quick-item__label">{{ item.label }}</text>
      </view>
    </view>

    <!-- 我的发质档案 -->
    <view class="hb-mt-5">
      <HbSectionHead title="我的发质档案" action-text="查看报告" @action="goTab('report')" />
      <template v-if="appStore.isDemoMode">
        <HbCard v-if="demo" class="fade">
          <view class="hb-between">
            <view class="hb-row hb-gap-2">
              <HbTag variant="gold">演示数据</HbTag>
              <text class="hb-muted">{{ demo.profile.last_detected_at }}</text>
            </view>
            <uni-icons type="right" size="16" color="#8D837C" />
          </view>
          <text class="profile-summary">{{ demo.profile.scalp_tendency }} · {{ demo.profile.hair_feature }}</text>
          <text class="hb-body profile-desc">{{ demo.profile.summary }}</text>
          <view class="profile-tags">
            <HbTag v-for="tag in demo.profile.tags" :key="tag" variant="gray">{{ tag }}</HbTag>
          </view>
          <HbButton variant="soft" size="md" class="hb-mt-3" @click="goTab('report')">查看最近一次报告</HbButton>
        </HbCard>
        <HbCard v-else-if="appStore.demoLoading">
          <text class="hb-body">正在加载演示数据…</text>
        </HbCard>
        <HbCard v-else>
          <text class="hb-body">演示数据暂时无法加载：{{ appStore.demoError || '请确认后端服务已启动' }}</text>
          <HbButton variant="soft" size="md" class="hb-mt-3" @click="retryDemo">重新加载演示数据</HbButton>
        </HbCard>
      </template>
      <HbCard v-else-if="userStore.isLoggedIn">
        <HbEmpty
          compact
          title="完成第一次检测，建立专属发质档案"
          desc="上传头发照片并完成问卷后，这里会显示你的最近一次分析结果、头皮倾向、发丝特点与主要需求。"
          action-text="立即检测"
          @action="goTab('detect')"
        />
      </HbCard>
      <HbCard v-else>
        <HbEmpty
          compact
          title="登录后建立专属发质档案"
          desc="登录后同步你的检测记录、报告与养护计划。"
          action-text="去登录"
          @action="go(ROUTES.login)"
        />
      </HbCard>
    </view>

    <!-- 今日养护计划 -->
    <view class="hb-mt-5">
      <HbSectionHead title="今日养护计划" action-text="养护计划" @action="go(ROUTES.carePlan)" />
      <HbCard v-if="appStore.isDemoMode && demo" variant="default">
        <view class="hb-between">
          <view class="hb-row hb-gap-2">
            <text class="hb-card-title">{{ demo.care_plan.today_task.title }}</text>
            <HbTag variant="gold">演示数据</HbTag>
          </view>
          <text class="care-day">第 {{ demo.care_plan.current_day }} / {{ demo.care_plan.total_days }} 天</text>
        </view>
        <text class="hb-body care-desc">{{ demo.care_plan.today_task.description }}</text>
        <view class="care-stats">
          <view class="care-stat">
            <text class="care-stat__num">{{ demo.care_plan.streak_days }}</text>
            <text class="care-stat__label">连续打卡（天）</text>
          </view>
          <view class="care-stat">
            <text class="care-stat__num">{{ demo.care_plan.progress_percent }}%</text>
            <text class="care-stat__label">养护进度</text>
          </view>
          <view class="care-stat">
            <text class="care-stat__num">+{{ demo.care_plan.today_task.points_reward }}</text>
            <text class="care-stat__label">今日可得蜜豆</text>
          </view>
        </view>
        <view class="care-progress">
          <view class="care-progress__fill" :style="{ width: demo.care_plan.progress_percent + '%' }" />
        </view>
        <HbButton size="md" class="hb-mt-3" @click="go(ROUTES.checkin)">立即打卡</HbButton>
      </HbCard>
      <HbCard v-else>
        <HbEmpty
          compact
          title="暂无进行中的养护计划"
          desc="完成首次发质检测后，可根据报告生成 21 天养护计划，每天打卡积累蜜豆。"
          action-text="先了解检测流程"
          @action="goTab('detect')"
        />
      </HbCard>
    </view>

    <!-- 为你推荐 -->
    <view class="hb-mt-5">
      <HbSectionHead title="为你推荐" :subtitle="appStore.isDemoMode ? '演示数据' : ''" action-text="全部推荐" @action="goTab('recommend')" />
      <template v-if="appStore.isDemoMode && demo">
        <scroll-view scroll-x class="rec-scroll" :show-scrollbar="false">
          <view class="rec-list">
            <view v-for="item in demo.recommendations" :key="item.rank" class="rec-card hb-press" @click="go(`${ROUTES.productDetail}?id=demo-${item.rank}`)">
              <view class="rec-card__bottle">
                <view class="rec-card__cap" />
                <view class="rec-card__body">
                  <text class="rec-card__initial">{{ item.brand.slice(-1) }}</text>
                </view>
                <HbTag variant="gold" class="rec-card__tag">演示商品</HbTag>
              </view>
              <text class="rec-card__brand">{{ item.brand }}</text>
              <text class="rec-card__name">{{ item.name }}</text>
              <view class="hb-row hb-gap-2">
                <text class="rec-card__price">{{ formatPrice(item.price_cents) }}</text>
                <text class="hb-muted">{{ item.spec }}</text>
              </view>
              <text class="rec-card__reason">{{ item.reason }}</text>
              <text class="rec-card__match">{{ item.match_label }} {{ item.match_score }} · 查看详情</text>
            </view>
          </view>
        </scroll-view>
      </template>
      <HbCard v-else>
        <text class="hb-body">个性化推荐将在真实商品库与推荐算法上线后，根据你的发质报告生成。当前可以先了解洗护成分，或完成一次检测流程预览。</text>
        <view class="hb-row hb-gap-3 hb-mt-3">
          <HbButton variant="soft" size="md" :block="false" @click="go(ROUTES.ingredients)">成分查询</HbButton>
          <HbButton variant="ghost" size="md" :block="false" @click="go(ROUTES.compare)">商品对比</HbButton>
        </view>
      </HbCard>
    </view>

    <!-- 科学洗护知识 -->
    <view class="hb-mt-5">
      <HbSectionHead title="科学洗护知识" subtitle="日常护理小贴士" />
      <view class="tips">
        <view v-for="(tip, index) in knowledgeTips" :key="tip.title" class="tip-item">
          <view class="tip-item__index">{{ index + 1 }}</view>
          <view class="hb-flex-1">
            <text class="tip-item__title">{{ tip.title }}</text>
            <text class="tip-item__desc">{{ tip.desc }}</text>
          </view>
        </view>
      </view>
    </view>

    <text class="home-disclaimer">发小蜜提供日常洗护参考，分析结果不作为医疗诊断依据。{{ appStore.isDemoMode ? '当前页面含演示数据。' : '' }}</text>
  </HbPage>
</template>

<style lang="scss" scoped>
.home-bell {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px rgba(41, 36, 33, 0.06);
}

.hero {
  position: relative;
  overflow: hidden;
  border-radius: 22px;
  padding: 20px 18px 18px;
  background: linear-gradient(155deg, #fff0f2 0%, #ffe8e1 52%, #fff4e3 100%);
  border: 1px solid rgba(239, 98, 125, 0.1);
}

.hero__glow {
  position: absolute;
  width: 200px;
  height: 200px;
  right: -60px;
  top: -70px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(243, 184, 75, 0.28) 0%, rgba(243, 184, 75, 0) 70%);
}

.hero__text {
  position: relative;
  z-index: 1;
  max-width: 230px;
}

.hero__greeting {
  display: block;
  font-size: 12px;
  color: var(--hb-primary-dark);
  font-weight: 500;
  margin-bottom: 8px;
}

.hero__title {
  display: block;
  font-size: 25px;
  line-height: 1.34;
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: -0.3px;
  white-space: pre-line;
}

.hero__sub {
  display: block;
  margin-top: 10px;
  font-size: 13px;
  color: var(--hb-text-2);
  line-height: 1.6;
}

.hero__bee {
  position: absolute;
  right: -10px;
  top: 36px;
  width: 132px;
  height: 132px;
  z-index: 0;
}

.hero__action {
  position: relative;
  z-index: 1;
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.hero__meta {
  text-align: center;
  font-size: 11px;
  color: var(--hb-text-3);
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 14px;
}

.quick-item {
  background: var(--hb-surface);
  border-radius: 16px;
  padding: 12px 4px 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  box-shadow: var(--hb-shadow-card);
}

.quick-item__icon {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.quick-item__label {
  font-size: 12px;
  color: var(--hb-text);
  font-weight: 500;
  text-align: center;
  line-height: 1.3;
}

.profile-summary {
  display: block;
  margin-top: 10px;
  font-size: 20px;
  font-weight: 700;
  color: var(--hb-text);
}

.profile-desc {
  display: block;
  margin-top: 6px;
  font-size: 13px;
}

.profile-tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.care-day {
  font-size: 12px;
  color: var(--hb-primary-dark);
  font-weight: 500;
  flex-shrink: 0;
}

.care-desc {
  display: block;
  margin-top: 8px;
  font-size: 13px;
}

.care-stats {
  display: flex;
  flex-direction: row;
  margin-top: 14px;
  gap: 8px;
}

.care-stat {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 10px 4px;
  border-radius: 12px;
  background: #fbf6f3;
}

.care-stat__num {
  font-size: 20px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
}

.care-stat__label {
  margin-top: 3px;
  font-size: 11px;
  color: var(--hb-text-3);
}

.care-progress {
  margin-top: 12px;
  height: 7px;
  border-radius: 999px;
  background: #f7efea;
  overflow: hidden;
}

.care-progress__fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #f7a6b4 0%, #ef627d 100%);
}

.rec-scroll {
  width: 100%;
  white-space: nowrap;
}

.rec-list {
  display: flex;
  flex-direction: row;
  gap: 12px;
  padding-bottom: 6px;
}

.rec-card {
  width: 208px;
  flex-shrink: 0;
  background: #fff;
  border-radius: 18px;
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
  white-space: normal;
}

.rec-card__bottle {
  position: relative;
  height: 108px;
  border-radius: 14px;
  background: linear-gradient(160deg, #fff6ef 0%, #ffeef0 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  margin-bottom: 10px;
}

.rec-card__cap {
  width: 28px;
  height: 12px;
  border-radius: 4px 4px 2px 2px;
  background: #c84262;
}

.rec-card__body {
  width: 52px;
  height: 66px;
  border-radius: 10px 10px 12px 12px;
  background: linear-gradient(180deg, #ef627d 0%, #f59b82 100%);
  display: flex;
  align-items: center;
  justify-content: center;
}

.rec-card__initial {
  font-size: 20px;
  font-weight: 700;
  color: #fff;
}

.rec-card__tag {
  position: absolute;
  left: 8px;
  top: 8px;
}

.rec-card__brand {
  display: block;
  font-size: 11px;
  color: var(--hb-text-3);
}

.rec-card__name {
  display: block;
  margin: 2px 0 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.4;
  height: 39px;
  overflow: hidden;
}

.rec-card__price {
  font-size: 17px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}

.rec-card__reason {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
  height: 56px;
  overflow: hidden;
}

.rec-card__match {
  display: block;
  margin-top: 8px;
  font-size: 11px;
  color: var(--hb-primary-dark);
  font-weight: 500;
}

.tips {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tip-item {
  display: flex;
  flex-direction: row;
  gap: 12px;
  background: #fff;
  border-radius: 16px;
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
}

.tip-item__index {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--hb-gradient-honey);
  color: #8a5a00;
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.tip-item__title {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
}

.tip-item__desc {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--hb-text-2);
}

.home-disclaimer {
  display: block;
  margin-top: 22px;
  text-align: center;
  font-size: 11px;
  color: var(--hb-text-3);
  line-height: 1.6;
}
</style>
