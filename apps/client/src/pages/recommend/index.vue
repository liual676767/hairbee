<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbModeBanner from '@/components/HbModeBanner.vue'
import HbTag from '@/components/HbTag.vue'
import HbSectionHead from '@/components/HbSectionHead.vue'
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'
import { go, goTab, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'
import { ensureSessionForMode } from '@/utils/session'

const appStore = useAppStore()
const userStore = useUserStore()
const activeTab = ref<'personal' | 'all'>('personal')
const demo = computed(() => appStore.demoOverview)

const categories = ['控油清洁', '保湿柔顺', '温和洗护', '去屑洗护', '蓬松丰盈', '烫染护理', '无香偏好', '平价精选']

onShow(() => {
  ensureSessionForMode()
})

function openCategory(name: string) {
  go(`${ROUTES.category}?name=${encodeURIComponent(name)}`)
}

function retry() {
  appStore.loadDemoOverview(true).catch(() => null)
}
</script>

<template>
  <HbPage title="推荐" tab="recommend" right-text="收藏" @nav-right="go(ROUTES.favorites)">
    <HbModeBanner />

    <view class="search-box hb-press" @click="go(ROUTES.search)">
      <uni-icons type="search" size="18" color="#8D837C" />
      <text class="search-box__placeholder">搜索洗发水、成分或洗护需求</text>
      <text class="search-box__btn">搜索</text>
    </view>

    <!-- 发质档案摘要 -->
    <view class="hb-mt-4">
      <HbSectionHead title="发质档案摘要" action-text="我的报告" @action="goTab('report')" />
      <HbCard v-if="appStore.isDemoMode && demo" variant="warm">
        <view class="hb-row hb-gap-2 hb-wrap">
          <HbTag variant="gold">演示数据</HbTag>
          <text class="archive-main">{{ demo.profile.scalp_tendency }} · {{ demo.profile.hair_feature }}</text>
        </view>
        <view class="archive-needs">
          <text class="archive-needs__label">主要需求</text>
          <HbTag v-for="need in demo.profile.main_needs" :key="need" variant="gray">{{ need }}</HbTag>
        </view>
      </HbCard>
      <HbCard v-else-if="appStore.isDemoMode">
        <text class="hb-body">{{ appStore.demoLoading ? '正在加载演示数据…' : appStore.demoError || '演示数据暂未加载' }}</text>
        <HbButton v-if="!appStore.demoLoading" variant="soft" size="md" class="hb-mt-3" @click="retry">重新加载</HbButton>
      </HbCard>
      <HbCard v-else-if="userStore.isLoggedIn">
        <HbEmpty compact title="还没有发质档案" desc="完成一次检测后，这里会显示你的头皮倾向与主要洗护需求。" action-text="立即检测" @action="goTab('detect')" />
      </HbCard>
      <HbCard v-else>
        <HbEmpty compact title="登录后同步发质档案" desc="登录后可获得基于发质报告的个性化推荐。" action-text="去登录" @action="go(ROUTES.login)" />
      </HbCard>
    </view>

    <!-- 分类入口 -->
    <view class="hb-mt-5">
      <HbSectionHead title="按洗护需求逛一逛" />
      <view class="category-grid">
        <view v-for="name in categories" :key="name" class="category-chip hb-press" @click="openCategory(name)">
          <text class="category-chip__text">{{ name }}</text>
        </view>
      </view>
    </view>

    <!-- 推荐列表 -->
    <view class="hb-mt-5">
      <view class="segment">
        <view class="segment__item" :class="{ 'segment__item--on': activeTab === 'personal' }" @click="activeTab = 'personal'">个性化推荐</view>
        <view class="segment__item" :class="{ 'segment__item--on': activeTab === 'all' }" @click="activeTab = 'all'">全部商品</view>
      </view>

      <template v-if="appStore.isDemoMode && demo">
        <view class="list-tip">
          <text class="hb-muted">以下为演示商品数据，用于展示推荐卡片与排序依据，不代表真实在售商品。</text>
        </view>
        <view class="product-list">
          <view v-for="item in demo.recommendations" :key="item.rank" class="product-card hb-press" @click="go(`${ROUTES.productDetail}?id=demo-${item.rank}`)">
            <view class="product-card__visual">
              <view class="product-bottle">
                <view class="product-bottle__cap" />
                <view class="product-bottle__body"><text class="product-bottle__letter">{{ item.brand.slice(-1) }}</text></view>
              </view>
              <text class="product-card__rank">TOP {{ item.rank }}</text>
            </view>
            <view class="product-card__info">
              <view class="hb-row hb-gap-2">
                <text class="product-card__brand">{{ item.brand }}</text>
                <HbTag variant="gold">演示商品</HbTag>
              </view>
              <text class="product-card__name">{{ item.name }}</text>
              <view class="hb-row hb-gap-2 hb-wrap">
                <text class="product-card__price">{{ formatPrice(item.price_cents) }}</text>
                <text class="hb-muted">{{ item.spec }} · 每 100ml {{ formatPrice(item.price_per_100ml_cents) }}</text>
              </view>
              <text class="product-card__reason">{{ item.reason }}</text>
              <view class="product-card__basis">
                <HbTag v-for="basis in item.match_basis" :key="basis" variant="green">{{ basis }}</HbTag>
              </view>
              <view class="product-card__foot">
                <text class="product-card__score">{{ item.match_label }} {{ item.match_score }}</text>
                <text class="product-card__more">查看详情</text>
              </view>
            </view>
          </view>
        </view>
      </template>

      <HbCard v-else class="hb-mt-4">
        <HbEmpty
          :title="activeTab === 'personal' ? '个性化推荐尚未接入' : '真实商品库正在建设中'"
          desc="第二阶段将接入真实商品数据、审核状态与推荐规则。正式环境不会使用演示商品冒充真实推荐。"
          action-text="先查洗护成分"
          @action="go(ROUTES.ingredients)"
        />
      </HbCard>
    </view>

    <view class="hb-row hb-gap-3 hb-mt-4">
      <HbButton variant="ghost" size="md" icon="tune" @click="go(ROUTES.compare)">商品对比</HbButton>
      <HbButton variant="ghost" size="md" icon="heart" @click="go(ROUTES.favorites)">我的收藏</HbButton>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.search-box {
  height: 46px;
  border-radius: 999px;
  background: #fff;
  padding: 0 6px 0 14px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 8px;
  box-shadow: var(--hb-shadow-card);
}

.search-box__placeholder {
  flex: 1;
  font-size: 13px;
  color: var(--hb-text-3);
}

.search-box__btn {
  font-size: 13px;
  color: #fff;
  font-weight: 600;
  background: linear-gradient(135deg, #ef627d 0%, #c84262 100%);
  padding: 8px 14px;
  border-radius: 999px;
}

.archive-main {
  font-size: 16px;
  font-weight: 600;
  color: var(--hb-text);
}

.archive-needs {
  margin-top: 10px;
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.archive-needs__label {
  font-size: 12px;
  color: var(--hb-text-2);
  margin-right: 2px;
}

.category-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.category-chip {
  height: 38px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid var(--hb-line);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 2px;
}

.category-chip__text {
  font-size: 12px;
  color: var(--hb-text-2);
  text-align: center;
  line-height: 1.2;
}

.segment {
  display: flex;
  flex-direction: row;
  padding: 4px;
  border-radius: 999px;
  background: #f5ece7;
}

.segment__item {
  flex: 1;
  height: 36px;
  border-radius: 999px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  color: var(--hb-text-2);
}

.segment__item--on {
  background: #fff;
  color: var(--hb-primary-dark);
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(41, 36, 33, 0.06);
}

.list-tip {
  margin: 10px 2px 4px;
}

.product-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.product-card {
  display: flex;
  flex-direction: row;
  gap: 12px;
  background: #fff;
  border-radius: 18px;
  padding: 12px;
  box-shadow: var(--hb-shadow-card);
}

.product-card__visual {
  width: 96px;
  border-radius: 14px;
  background: linear-gradient(165deg, #fff6ef 0%, #ffeef0 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: relative;
  flex-shrink: 0;
  padding: 18px 0 12px;
}

.product-bottle {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.product-bottle__cap {
  width: 24px;
  height: 10px;
  border-radius: 4px 4px 2px 2px;
  background: #c84262;
}

.product-bottle__body {
  width: 48px;
  height: 72px;
  border-radius: 11px 11px 14px 14px;
  background: linear-gradient(180deg, #ef627d 0%, #f59b82 100%);
  display: flex;
  align-items: center;
  justify-content: center;
}

.product-bottle__letter {
  font-size: 20px;
  font-weight: 700;
  color: #fff;
}

.product-card__rank {
  position: absolute;
  top: 7px;
  left: 7px;
  font-size: 10px;
  font-weight: 700;
  color: var(--hb-primary-dark);
  background: rgba(255, 255, 255, 0.86);
  border-radius: 999px;
  padding: 2px 6px;
}

.product-card__info {
  flex: 1;
  min-width: 0;
}

.product-card__brand {
  font-size: 11px;
  color: var(--hb-text-3);
}

.product-card__name {
  display: block;
  margin: 3px 0 5px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.45;
}

.product-card__price {
  font-size: 17px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}

.product-card__reason {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.product-card__basis {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 7px;
}

.product-card__foot {
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
}

.product-card__score {
  font-size: 11px;
  color: var(--hb-text-3);
}

.product-card__more {
  font-size: 12px;
  font-weight: 600;
  color: var(--hb-primary-dark);
}
</style>
