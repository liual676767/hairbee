<script setup lang="ts">
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import HbPage from '@/components/HbPage.vue'
import HbButton from '@/components/HbButton.vue'
import HbCard from '@/components/HbCard.vue'
import HbEmpty from '@/components/HbEmpty.vue'
import HbTag from '@/components/HbTag.vue'
import { useAppStore } from '@/stores/app'
import { go, goTab, ROUTES } from '@/router/navigation'
import { formatPrice } from '@/utils/format'

const appStore = useAppStore()
const categoryName = ref('全部商品')

const categories = ['控油清洁', '保湿柔顺', '温和洗护', '去屑洗护', '蓬松丰盈', '烫染护理', '无香偏好', '平价精选']

const descriptions: Record<string, string> = {
  控油清洁: '适合头皮偏油、发根容易贴伏的人群，重点关注温和而有效的清洁力。',
  保湿柔顺: '适合发丝干燥、毛躁打结的人群，重点关注发丝保湿与顺滑感。',
  温和洗护: '适合头皮容易不适或日常维稳护理，关注温和表活与简洁配方。',
  去屑洗护: '适合有头屑困扰的人群；如头屑持续或伴随明显不适，建议寻求专业帮助。',
  蓬松丰盈: '适合发根扁塌、细软发质，关注轻盈配方与发根支撑感。',
  烫染护理: '适合烫染后发丝干枯毛躁，关注发丝修护与色彩护理需求。',
  无香偏好: '适合明确偏好无香或对香精敏感的人群，推荐时会排除含香精产品。',
  平价精选: '适合预算有限的学生党与日常高频洗护人群。'
}

const demo = computed(() => appStore.demoOverview)
const desc = computed(() => descriptions[categoryName.value] || '按洗护需求浏览商品。')

onLoad((query) => {
  if (query?.name) categoryName.value = decodeURIComponent(String(query.name))
})

function switchCategory(name: string) {
  categoryName.value = name
}

function openDemoProduct(rank: number) {
  go(`${ROUTES.productDetail}?id=demo-${rank}`)
}
</script>

<template>
  <HbPage :title="categoryName" :back="true">
    <view class="cat-chips">
      <view
        v-for="name in categories"
        :key="name"
        class="hb-chip"
        :class="{ 'hb-chip--active': name === categoryName }"
        @click="switchCategory(name)"
      >
        {{ name }}
      </view>
    </view>

    <HbCard variant="warm" class="hb-mt-3" padding="14px 16px">
      <text class="cat-desc">{{ desc }}</text>
    </HbCard>

    <view class="hb-mt-4">
      <HbButton variant="secondary" size="md" icon="search" @click="go(`${ROUTES.search}?keyword=${encodeURIComponent(categoryName)}`)">
        在「{{ categoryName }}」中搜索
      </HbButton>
    </view>

    <view class="hb-mt-5">
      <view class="hb-between hb-mb-3">
        <text class="hb-card-title">{{ categoryName }} · 商品</text>
        <HbTag v-if="appStore.isDemoMode" variant="gold">演示数据</HbTag>
      </view>

      <template v-if="appStore.isDemoMode && demo">
        <view class="hb-notice hb-notice--info hb-mb-3">
          演示商品不参与真实分类过滤，以下展示全部 3 款演示商品，用于说明分类页与商品卡片结构。
        </view>
        <view class="cat-list">
          <view v-for="item in demo.recommendations" :key="item.rank" class="cat-item hb-press" @click="openDemoProduct(item.rank)">
            <view class="cat-item__visual">
              <view class="cat-bottle"><view class="cat-bottle__cap" /><view class="cat-bottle__body">{{ item.brand.slice(-1) }}</view></view>
            </view>
            <view class="hb-flex-1">
              <view class="hb-row hb-gap-2">
                <text class="cat-item__brand">{{ item.brand }}</text>
                <HbTag variant="gold">演示商品</HbTag>
              </view>
              <text class="cat-item__name">{{ item.name }}</text>
              <view class="hb-row hb-gap-2">
                <text class="cat-item__price">{{ formatPrice(item.price_cents) }}</text>
                <text class="hb-muted">{{ item.spec }} · 每 100ml {{ formatPrice(item.price_per_100ml_cents) }}</text>
              </view>
              <text class="cat-item__reason">{{ item.reason }}</text>
            </view>
          </view>
        </view>
      </template>

      <HbCard v-else>
        <HbEmpty
          :title="`「${categoryName}」暂无真实商品`"
          desc="真实商品库与分类筛选将在第二阶段接入，当前不会使用演示商品冒充真实在售商品。"
          action-text="返回推荐页"
          @action="goTab('recommend')"
        />
      </HbCard>
    </view>

    <view class="cat-links">
      <text class="hb-link hb-press" @click="go(ROUTES.ingredients)">成分查询</text>
      <text class="hb-link hb-press" @click="go(ROUTES.compare)">商品对比</text>
      <text class="hb-link hb-press" @click="go(ROUTES.favorites)">我的收藏</text>
    </view>
  </HbPage>
</template>

<style lang="scss" scoped>
.cat-chips {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: 8px;
}

.cat-desc {
  font-size: 13px;
  line-height: 1.65;
  color: var(--hb-text-2);
}

.cat-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cat-item {
  display: flex;
  flex-direction: row;
  gap: 12px;
  background: #fff;
  border-radius: 18px;
  padding: 12px;
  box-shadow: var(--hb-shadow-card);
}

.cat-item__visual {
  width: 86px;
  border-radius: 14px;
  background: linear-gradient(165deg, #fff6ef 0%, #ffeef0 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.cat-bottle {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.cat-bottle__cap {
  width: 22px;
  height: 9px;
  border-radius: 4px 4px 2px 2px;
  background: #c84262;
}

.cat-bottle__body {
  width: 44px;
  height: 66px;
  border-radius: 10px 10px 13px 13px;
  background: linear-gradient(180deg, #ef627d 0%, #f59b82 100%);
  color: #fff;
  font-size: 19px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.cat-item__brand {
  font-size: 11px;
  color: var(--hb-text-3);
}

.cat-item__name {
  display: block;
  margin: 2px 0 5px;
  font-size: 14px;
  font-weight: 600;
  color: var(--hb-text);
  line-height: 1.4;
}

.cat-item__price {
  font-size: 16px;
  font-weight: 700;
  color: var(--hb-primary-dark);
}

.cat-item__reason {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--hb-text-2);
}

.cat-links {
  margin-top: 18px;
  display: flex;
  flex-direction: row;
  justify-content: space-around;
  padding: 12px 0;
}
</style>
