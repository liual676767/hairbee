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

/**
 * 4 宫格快捷入口：文案收敛到 ≤4 字，保证 320px 下每格单行不折行。
 * 强调色只用两种职能色：玫红（主操作/品牌）+ 蜂蜜金（商品/成分）。
 */
const quickActions = [
  {
    label: '测发质',
    icon: 'scan',
    tone: 'rose',
    run: () => goTab('detect')
  },
  {
    label: '洗发水',
    icon: 'gift',
    tone: 'gold',
    run: () => goTab('recommend')
  },
  {
    label: '成分查询',
    icon: 'search',
    tone: 'neutral',
    run: () => go(ROUTES.ingredients)
  },
  {
    label: '洗护顾问',
    icon: 'chat',
    tone: 'neutral',
    run: () => go(ROUTES.advisor)
  }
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
        <uni-icons type="notification" size="21" color="currentColor" />
      </view>
    </template>

    <HbModeBanner />

    <!-- ============ 首屏（DESIGN_BASELINE §10.4） ============
         只有：品牌区（导航栏 bee + 发小蜜 + HairBee）、主标题、主按钮、次按钮、一张品牌图 -->
    <view class="hero">
      <view class="hero__stage">
        <text class="hero__greeting">{{ greeting }}</text>
        <!-- 逐字照抄任务书主标题；断行位置固定为逗号后，避免 320px 出现「护。」孤字 -->
        <view class="hero__title">
          <text class="hero__title-line">懂你的发质，</text>
          <text class="hero__title-line">选对每一次洗护。</text>
        </view>
        <view class="hero__figure">
          <image class="hero__bee" src="/static/brand/bee-avatar.png" mode="aspectFit" />
        </view>
      </view>
      <view class="hero__actions">
        <HbButton size="lg" icon="scan" @click="goTab('detect')">立即检测发质</HbButton>
        <HbButton variant="secondary" size="md" @click="goTab('recommend')">查看洗护方案</HbButton>
        <text class="hero__meta">约 60 秒完成 · 拍照 + 8 道小题</text>
      </view>
    </view>

    <!-- ============ 四个快捷功能（320px 单行） ============ -->
    <view class="quick-grid">
      <view v-for="item in quickActions" :key="item.label" class="quick-item hb-press" @click="item.run">
        <view class="quick-item__icon" :class="`quick-item__icon--${item.tone}`">
          <uni-icons :type="item.icon" size="22" color="currentColor" />
        </view>
        <text class="quick-item__label">{{ item.label }}</text>
      </view>
    </view>

    <!-- ============ 我的发质档案 ============ -->
    <view class="hb-mt-6">
      <HbSectionHead eyebrow="My Profile" title="我的发质档案" action-text="查看报告" @action="goTab('report')" />
      <template v-if="appStore.isDemoMode">
        <HbCard v-if="demo">
          <view class="hb-between">
            <view class="hb-row hb-gap-2">
              <HbTag variant="gold">演示数据</HbTag>
              <text class="hb-muted">{{ demo.profile.last_detected_at }}</text>
            </view>
            <uni-icons type="right" size="16" color="currentColor" class="icon-tertiary" />
          </view>
          <text class="profile-summary">{{ demo.profile.scalp_tendency }} · {{ demo.profile.hair_feature }}</text>
          <text class="hb-body profile-desc">{{ demo.profile.summary }}</text>
          <view class="profile-tags">
            <HbTag v-for="tag in demo.profile.tags" :key="tag" variant="gray">{{ tag }}</HbTag>
          </view>
          <HbButton variant="soft" size="md" class="hb-mt-3" @click="goTab('report')">查看最近一次报告</HbButton>
        </HbCard>
        <HbCard v-else-if="appStore.demoLoading">
          <text class="hb-muted">正在加载演示数据…</text>
        </HbCard>
        <!-- 演示数据不可用：降级为一行轻提示，不占首屏视觉 -->
        <view v-else class="data-hint">
          <view class="data-hint__main">
            <view class="data-hint__dot" />
            <text class="data-hint__text">演示数据暂未加载成功，可不影响浏览其它内容</text>
          </view>
          <text class="data-hint__retry" @click="retryDemo">重试</text>
        </view>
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

    <!-- ============ 今日养护计划 ============ -->
    <view class="hb-mt-6">
      <HbSectionHead eyebrow="Daily Ritual" title="今日养护计划" action-text="养护计划" @action="go(ROUTES.carePlan)" />
      <HbCard v-if="appStore.isDemoMode && demo">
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

    <!-- ============ 为你推荐 ============ -->
    <view class="hb-mt-6">
      <HbSectionHead
        eyebrow="Matched for you"
        title="为你推荐"
        :subtitle="appStore.isDemoMode ? '演示数据' : ''"
        action-text="全部推荐"
        @action="goTab('recommend')"
      />
      <template v-if="appStore.isDemoMode && demo">
        <scroll-view scroll-x class="rec-scroll" :show-scrollbar="false">
          <view class="rec-list">
            <view
              v-for="item in demo.recommendations"
              :key="item.rank"
              class="rec-card hb-press"
              @click="go(`${ROUTES.productDetail}?id=demo-${item.rank}`)"
            >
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
              <text class="rec-card__match">{{ item.match_label }} {{ item.match_score }} · 规则推导</text>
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

    <!-- ============ 科学洗护知识 ============ -->
    <view class="hb-mt-6">
      <HbSectionHead eyebrow="Hair Notes" title="科学洗护知识" subtitle="日常护理小贴士" />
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

    <!-- ============ 品牌介绍区域（任务一第 12 项） ============ -->
    <view class="brand-story">
      <view class="brand-story__main">
        <text class="brand-story__eyebrow">About HairBee</text>
        <text class="brand-story__title">让「懂你的头发」，成为一件每天可执行的小事。</text>
        <text class="brand-story__desc">
          发小蜜从一张照片和几道小题开始，把你的头皮与发丝状态讲清楚，再给出有依据的洗护选择与 21 天养护节奏。我们相信，好的护发不是堆叠功效，而是先理解，再坚持。
        </text>
      </view>
      <image class="brand-story__bee" src="/static/brand/bee.png" mode="aspectFit" />
      <view class="brand-story__claim">
        <text class="brand-story__claim-text">日常洗护参考，不替代医疗诊断</text>
      </view>
    </view>

    <text class="home-disclaimer">发小蜜 HairBee · {{ appStore.isDemoMode ? '当前页面含演示数据，正式上线后自动切换为真实数据。' : '分析结果与推荐均为日常护理参考。' }}</text>
  </HbPage>
</template>

<style lang="scss" scoped>
.home-bell {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: var(--hb-surface);
  color: var(--hb-text);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: var(--hb-shadow-card);
}

.icon-tertiary {
  color: var(--hb-text-3);
}

/* ---------- Hero：首屏唯一主角；文案区 min-width:0、图片 flex-shrink:0，结构性避免 320px 遮挡 ---------- */
.hero {
  position: relative;
  overflow: hidden;
  border-radius: var(--hb-radius-lg);
  padding: 20px 16px 18px;
  background: var(--hb-gradient-warm);
  border: 1px solid var(--hb-line);
  /* 高度由内容决定，不撑到折线。旧写法 min-height:calc(100vh - 180px) +
     space-between 会把 Hero 拉到 tabbar 上沿（390×844 实测 Hero 底 773、
     tabbar 顶 781），紧随其后的 4 宫格落在 789–875，整行被固定 tabbar
     （781–844）盖住；320×844 下还会在标题/蜜蜂/按钮之间各撑出约 113px 空白。
     首屏「只含品牌区/主标题/主次按钮/品牌图」由内容自然满足，无需撑高。 */
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
}

.hero__stage {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  min-width: 0;
}

.hero__greeting {
  font-size: var(--hb-font-xs);
  line-height: var(--hb-leading-base);
  color: var(--hb-primary-dark);
  font-weight: 600;
  letter-spacing: 0.02em;
}

.hero__title {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0;
  margin-top: 8px;
  font-size: var(--hb-font-2xl);
  line-height: var(--hb-leading-tight);
  font-weight: 700;
  color: var(--hb-text);
  letter-spacing: 0;
  max-width: 100%;
}

.hero__title-line {
  display: block;
  white-space: nowrap;
  font-size: inherit;
  font-weight: inherit;
  line-height: inherit;
  color: inherit;
}

.hero__figure {
  flex: 0 0 auto;
  width: 100%;
  margin-top: 14px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.hero__bee {
  width: 240px;
  height: 240px;
}

.hero__actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;
  padding-top: 20px;
}

.hero__meta {
  text-align: center;
  font-size: var(--hb-font-xs);
  line-height: var(--hb-leading-base);
  color: var(--hb-text-3);
}

/* ---------- 4 宫格快捷入口 ---------- */
.quick-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 16px;
}

.quick-item {
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  padding: 12px 2px 10px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  box-shadow: var(--hb-shadow-card);
  min-width: 0;
}

.quick-item__icon {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.quick-item__icon--rose {
  background: var(--hb-primary-soft);
  color: var(--hb-primary-dark);
}

.quick-item__icon--gold {
  background: var(--hb-accent-soft);
  color: var(--hb-warning-ink);
}

.quick-item__icon--neutral {
  background: var(--hb-neutral-soft);
  color: var(--hb-text-2);
}

.quick-item__label {
  font-size: var(--hb-font-sm);
  color: var(--hb-text);
  font-weight: 500;
  text-align: center;
  line-height: 1.3;
  white-space: nowrap;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* ---------- 演示数据不可用：一行轻提示 ---------- */
.data-hint {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
  border: 1px solid rgba(243, 184, 75, 0.28);
}

.data-hint__main {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.data-hint__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--hb-accent);
  flex-shrink: 0;
}

.data-hint__text {
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  color: var(--hb-warning-ink);
}

.data-hint__retry {
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-warning-ink);
  text-decoration: underline;
  flex-shrink: 0;
  padding: 2px 0;
}

/* ---------- 发质档案 ---------- */
.profile-summary {
  display: block;
  margin-top: 10px;
  font-size: var(--hb-font-xl);
  font-weight: 700;
  line-height: var(--hb-leading-tight);
  color: var(--hb-text);
}

.profile-desc {
  display: block;
  margin-top: 6px;
}

.profile-tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

/* ---------- 养护计划 ---------- */
.care-day {
  font-size: var(--hb-font-sm);
  color: var(--hb-primary-dark);
  font-weight: 500;
  flex-shrink: 0;
}

.care-desc {
  display: block;
  margin-top: 8px;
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
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
  min-width: 0;
}

.care-stat__num {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-primary-dark);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.care-stat__label {
  margin-top: 3px;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  text-align: center;
  line-height: 1.3;
}

.care-progress {
  margin-top: 12px;
  height: 6px;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-neutral-soft);
  overflow: hidden;
}

.care-progress__fill {
  height: 100%;
  border-radius: var(--hb-radius-pill);
  background: var(--hb-primary);
}

/* ---------- 推荐横滑 ---------- */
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
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
  white-space: normal;
}

.rec-card__bottle {
  position: relative;
  height: 108px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-neutral-soft);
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
  background: var(--hb-primary-dark);
}

.rec-card__body {
  width: 52px;
  height: 66px;
  border-radius: 10px 10px 12px 12px;
  background: var(--hb-primary);
  display: flex;
  align-items: center;
  justify-content: center;
}

.rec-card__initial {
  font-size: var(--hb-font-xl);
  font-weight: 700;
  color: var(--hb-surface);
}

.rec-card__tag {
  position: absolute;
  left: 8px;
  top: 8px;
}

.rec-card__brand {
  display: block;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
}

.rec-card__name {
  display: block;
  margin: 2px 0 6px;
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.4;
  height: 40px;
  overflow: hidden;
}

.rec-card__price {
  font-size: var(--hb-font-lg);
  font-weight: 700;
  color: var(--hb-primary-dark);
  font-variant-numeric: tabular-nums;
}

.rec-card__reason {
  display: block;
  margin-top: 6px;
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  color: var(--hb-text-2);
  height: 58px;
  overflow: hidden;
}

.rec-card__match {
  display: block;
  margin-top: 8px;
  font-size: var(--hb-font-xs);
  color: var(--hb-primary-dark);
  font-weight: 500;
}

/* ---------- 洗护知识 ---------- */
.tips {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tip-item {
  display: flex;
  flex-direction: row;
  gap: 12px;
  background: var(--hb-surface);
  border-radius: var(--hb-radius-card);
  padding: 14px;
  box-shadow: var(--hb-shadow-card);
}

.tip-item__index {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--hb-accent-soft);
  color: var(--hb-warning-ink);
  font-size: var(--hb-font-sm);
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.tip-item__title {
  display: block;
  font-size: var(--hb-font-base);
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.45;
}

.tip-item__desc {
  display: block;
  margin-top: 3px;
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  color: var(--hb-text-2);
}

/* ---------- 品牌介绍 ---------- */
.brand-story {
  position: relative;
  margin-top: 24px;
  padding: 20px 16px 14px;
  border-radius: var(--hb-radius-lg);
  background: var(--hb-neutral-soft);
  overflow: hidden;
}

.brand-story__main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding-right: 76px;
}

.brand-story__eyebrow {
  font-size: var(--hb-font-xs);
  font-weight: 600;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--hb-gold-ink);
}

.brand-story__title {
  margin-top: 6px;
  font-size: var(--hb-font-lg);
  font-weight: 700;
  line-height: var(--hb-leading-tight);
  color: var(--hb-text);
}

.brand-story__desc {
  margin-top: 8px;
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-relaxed);
  color: var(--hb-text-2);
}

.brand-story__bee {
  position: absolute;
  right: 8px;
  top: 20px;
  width: 68px;
  height: 68px;
  opacity: 0.96;
}

.brand-story__claim {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--hb-line);
}

.brand-story__claim-text {
  font-size: var(--hb-font-xs);
  line-height: var(--hb-leading-base);
  color: var(--hb-text-3);
}

.home-disclaimer {
  display: block;
  margin-top: 16px;
  text-align: center;
  font-size: var(--hb-font-xs);
  color: var(--hb-text-3);
  line-height: var(--hb-leading-base);
}

/* ---------- 320px 小屏：缩小蜜蜂、标题降一级，保证单行/不遮挡 ---------- */
@media (max-width: 340px) {
  .hero {
    padding: 16px 12px 14px;
  }
  .hero__figure {
    min-height: 96px;
  }
  .hero__bee {
    width: 168px;
    height: 168px;
  }
  .hero__title {
    font-size: var(--hb-font-xl);
  }
  .quick-grid {
    gap: 6px;
  }
  .quick-item {
    padding: 10px 2px 8px;
  }
  .quick-item__icon {
    width: 36px;
    height: 36px;
  }
  .quick-item__label {
    font-size: var(--hb-font-xs);
  }
  .brand-story__main {
    padding-right: 60px;
  }
  .brand-story__bee {
    width: 54px;
    height: 54px;
  }
}
</style>
