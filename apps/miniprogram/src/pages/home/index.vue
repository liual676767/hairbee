<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import ProductCard from "@/components/ProductCard.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SectionHead from "@/components/SectionHead.vue";
import PageGate from "@/components/PageGate.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api, isRemoteMode } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import { useRemoteAuthWatch } from "@/composables/useRemoteAuthWatch";
import type { HomeOverview, Product, ProductWithFit } from "@/types";

const router = useRouter();
const overview = ref<HomeOverview | null>(null);
const loading = ref(true);
const noticesOpen = ref(false);
const notices = ref([
  { id: 1, title: "今日养护提醒", text: "已经连续打卡 6 天，今天完成后解锁第 7 天屏障观察建议。", time: "刚刚", unread: true },
  { id: 2, title: "复测提醒", text: "距离上次检测已 21 天，建议本周再测一次，看看出油变化。", time: "昨天", unread: true },
  { id: 3, title: "成分手帖更新", text: "新增「二硫化硒」与「吡罗克酮乙醇胺盐」的周期使用说明。", time: "12 月 20 日", unread: false },
]);

const loadError = ref("");

const load = async () => {
  loading.value = true;
  loadError.value = "";
  try {
    overview.value = await api.getHomeOverview();
  } catch (err) {
    // 远端模式下未登录 / 服务不可用：保持首页静态内容，但不填充任何示例数据
    overview.value = null;
    loadError.value = err instanceof Error ? err.message : "首页数据加载失败";
  } finally {
    loading.value = false;
  }
};

onMounted(load);
useRemoteAuthWatch(load);

const latestReport = computed(() => overview.value?.latestReport ?? null);
const recommendations = computed<ProductWithFit[]>(() =>
  (overview.value?.recommendations ?? []).map((item) => ({
    product: item.product,
    fitScore: item.fitScore,
    reasons: item.reasons,
    matchedIngredients: item.matchedIngredients,
    favorite: store.favorites.includes(item.product.id),
  })),
);
const heroProducts = computed<Product[]>(() => recommendations.value.slice(0, 2).map((item) => item.product));
const checkin = computed(() => overview.value?.checkin ?? null);

const tipText = computed(() => {
  if (!checkin.value) return "";
  if (checkin.value.todayChecked) {
    if (checkin.value.streak === 7) return "今日已打卡 · 第 7 天「屏障观察建议」已解锁";
    return `今日已打卡 · 已连续养护 ${checkin.value.streak} 天`;
  }
  if (checkin.value.streak === 0) return "今天开始第 1 天养护，打卡领 5 蜜豆";
  return `已连续 ${checkin.value.streak} 天 · 今天打卡可领 ${checkin.value.nextReward} 蜜豆`;
});

const openProduct = (id: string) => router.push(`/product/${id}`);
const toggleFavorite = async (id: string) => {
  try {
    const result = await api.toggleFavorite(id);
    if (overview.value) overview.value.favoriteCount = result.favorites.length;
    store.favorites = result.favorites;
    toast(result.favorite ? "已收入你的收藏" : "已取消收藏", "success");
  } catch (err) {
    toast(err instanceof Error ? err.message : "收藏失败，请稍后再试", "warn");
  }
};
const readAll = () => {
  notices.value = notices.value.map((item) => ({ ...item, unread: false }));
  noticesOpen.value = false;
  toast("已读完小蜜的来信", "success");
};
const goQuick = (to: string) => router.push(to);
</script>

<template>
  <view class="page page--tab home">
    <!-- 品牌顶栏 -->
    <view class="home-top">
      <view class="brand-lockup">
        <BeeAvatar :size="38" ring />
        <view>
          <text class="brand-lockup__name">发小蜜</text>
          <text class="brand-lockup__latin">FA XIAO MI · HAIR ATELIER</text>
        </view>
      </view>
      <view class="home-top__actions">
        <view class="icon-btn" @tap="goQuick('/ingredients')">
          <HbIcon name="search" :size="18"   />
        </view>
        <view class="icon-btn home-top__bell" @tap="noticesOpen = true">
          <HbIcon name="bell" :size="18"   />
          <text v-if="notices.some((item) => item.unread)" class="home-top__dot"></text>
        </view>
      </view>
    </view>

    <!-- Hero -->
    <view class="hero">
      <image class="hero__comb" src="/static/icons/decor-comb-white.png" mode="aspectFit" />

      <view class="hero__copy">
        <text class="eyebrow">AI Hair Diagnosis · 60s</text>
        <view class="hero__title display">
          先懂头皮，<br />再选<text class="hero__accent">洗发水</text>。
          <image class="hero__underline" src="/static/icons/decor-underline.png" mode="aspectFit" />
        </view>
        <view class="hero__lead">
          拍一张头皮照片，答 8 道小题。小蜜为你读出发质信号，从成分到产品，给出有依据的选择。
        </view>
      </view>

      <!-- 静物台：小蜜蜂 + 精选产品 -->
      <view class="hero__stage">
        <BeeAvatar class="hero__bee" :size="88" ring float />
        <view v-if="heroProducts[1]" class="hero__bottle hero__bottle--back">
          <ProductVisual :product="heroProducts[1]" variant="card" />
        </view>
        <view v-if="heroProducts[0]" class="hero__bottle hero__bottle--front">
          <ProductVisual :product="heroProducts[0]" variant="card" />
        </view>
        <view v-if="latestReport" class="hero__score">
          <view class="hero__score-main">
            <text class="hero__score-label">综合状态</text>
            <text class="hero__score-num num">{{ latestReport.score }}</text>
          </view>
          <view class="hero__score-side">
            <text class="hero__score-profile">{{ latestReport.profile.shortName }}</text>
            <text class="hero__score-date">{{ latestReport.createdAt.slice(5, 10).replace("-", ".") }} 测</text>
          </view>
        </view>
      </view>

      <view class="hero__actions">
        <view class="btn btn--dark hero__cta" @tap="router.push('/detect/photo')">
          开始测发质
          <text class="hero__cta-arrow"><HbIcon name="arrow-right" :size="15" color="cream" /></text>
        </view>
        <view class="hero__sample" @tap="router.push('/report')">
          看看我的报告
          <HbIcon name="chevron-right" :size="14"   />
        </view>
      </view>
      <view class="hero__trust">
        <text>不诊断疾病</text><text></text><text>照片 30 天自动删除</text><text></text><text>AI 辅助生成</text>
      </view>
    </view>

    <view v-if="loadError" class="gate-slot">
      <PageGate
        :tone="isRemoteMode ? 'auth' : 'error'"
        :title="isRemoteMode ? '登录后同步你的养护数据' : '首页数据加载失败'"
        :text="loadError"
        :action-text="isRemoteMode ? '去个人中心登录' : '重新加载'"
        @action="isRemoteMode ? router.push('/profile') : load()"
      />
    </view>

    <!-- 今日小蜜提示 -->
    <view v-if="overview" class="tipbar" @tap="router.push('/checkin')">
      <text class="tipbar__icon"><HbIcon name="calendar-check" :size="17"   /></text>
      <text class="tipbar__text">
        <text>21 天养护 · 第 {{ checkin?.displayDay }} 天</text>
        <text>{{ tipText }}</text>
      </text>
      <HbIcon name="chevron-right" :size="16"  class="tipbar__chev"  />
    </view>

    <!-- 快捷服务台 -->
    <view class="home-tools page-pad">
      <view class="tools">
        <view class="tool" @tap="goQuick('/ingredients')">
          <text class="tool__icon tool__icon--sage"><HbIcon name="flask-conical" :size="19"   /></text>
          <text class="tool__copy"><text>成分速查</text><text>看懂瓶身</text></text>
        </view>
        <view class="tool" @tap="goQuick('/history')">
          <text class="tool__icon tool__icon--rose"><HbIcon name="trending-up" :size="19"   /></text>
          <text class="tool__copy"><text>历史报告</text><text>看趋势</text></text>
        </view>
        <view class="tool" @tap="goQuick('/advisor')">
          <text class="tool__icon tool__icon--honey"><HbIcon name="message-circle" :size="19"   /></text>
          <text class="tool__copy"><text>问小蜜</text><text>AI 顾问</text></text>
        </view>
      </view>
    </view>

    <!-- 为你优选 -->
    <view class="home-section">
      <view class="page-pad">
        <SectionHead
          eyebrow="Matched for you"
          :title="latestReport ? `为「${latestReport.profile.shortName}」精选` : '小蜜为你精选'"
          :sub="latestReport ? '按匹配度排序 · 含合作推广链接，不影响结论' : '完成检测后，将按你的发质重新排序'"
          action-text="全部"
          @action="router.push('/products')"
        />
      </view>
      <view v-if="recommendations.length" class="home-scroll scroll-x">
        <ProductCard
          v-for="(item, index) in recommendations"
          :key="item.product.id"
          :item="item"
          compact
          :rank="index + 1"
          @open="openProduct"
          @toggle-favorite="toggleFavorite"
        />
      </view>
      <view v-else-if="loading" class="home-scroll scroll-x">
        <view v-for="n in 2" :key="n" class="pcard-skeleton"></view>
      </view>
      <view v-else-if="!loadError" class="home-empty page-pad">
        <view>还没有匹配结果，先完成一次发质检测吧。</view>
        <view class="btn btn--primary btn--sm" @tap="router.push('/detect/photo')">去检测</view>
      </view>
    </view>

    <!-- 21 天养护计划 -->
    <view v-if="overview" class="home-section page-pad">
      <view class="plan" @tap="router.push('/checkin')">
        <image class="plan__comb" src="/static/icons/decor-comb-white.png" mode="aspectFit" />
        <view class="plan__head">
          <view>
            <text class="eyebrow">21-Day Scalp Ritual</text>
            <view class="plan__title display">把头皮，养回平衡。</view>
          </view>
          <view class="plan__day">
            <text class="plan__day-label">DAY</text>
            <text class="plan__day-num num">{{ String(checkin?.displayDay ?? 1).padStart(2, "0") }}</text>
            <text class="plan__day-total">/ 21</text>
          </view>
        </view>
        <view class="plan__desc">{{ tipText }}。每天 1 分钟，第 7、14、21 天各有一次阶段小礼。</view>
        <view class="plan__dots">
          <text
            v-for="day in 21"
            :key="day"
            class="plan__dot"
            :class="{ 'is-done': day <= (checkin?.streak ?? 0), 'is-today': day === checkin?.displayDay && !checkin?.todayChecked, 'is-flag': [7, 14, 21].includes(day) }"
          ></text>
        </view>
        <view class="plan__foot">
          <text class="plan__reward">
            <text></text>{{ checkin?.todayChecked ? "今日已完成，明天继续" : `今日打卡 +${checkin?.nextReward ?? 5} 蜜豆` }}
          </text>
          <text class="plan__link">{{ checkin?.todayChecked ? "查看记录" : "去打卡" }} <HbIcon name="arrow-up-right" :size="15" color="cream" /></text>
        </view>
      </view>
    </view>

    <!-- 成分手帖 -->
    <view class="home-section page-pad">
      <view class="note" @tap="router.push('/ingredients')">
        <text class="note__watermark num">B5</text>
        <view class="note__main">
          <text class="eyebrow eyebrow--light">Ingredient Notes · 成分手帖</text>
          <view class="note__title display">泛醇：让清洁不紧绷的<br />温柔助手。</view>
          <view class="note__desc">维生素 B5 的稳定形式，能附着在发丝与头皮表面形成保湿层。敏感、换季、染烫后，都可以优先考虑它。</view>
          <text class="note__link">读懂这个成分 <HbIcon name="arrow-right" :size="14"   /></text>
        </view>
        <BeeAvatar class="note__bee" :size="46" />
      </view>
    </view>

    <view class="home-foot page-pad">
      <view class="home-foot__mark">
        <text class="serif">发小蜜</text>
        <text class="num">FA XIAO MI · HAIR ATELIER</text>
      </view>
      <view>提供日常护发参考，不替代医疗诊断。AI 辅助生成的内容均会明确标注。</view>
    </view>

    <SheetModal v-model="noticesOpen" title="小蜜来信" sub="养护提醒与内容更新，都在这里">
      <view class="notices">
        <view v-for="item in notices" :key="item.id" class="notice" :class="{ 'is-unread': item.unread }">
          <text class="notice__dot"></text>
          <view class="notice__body">
            <view class="notice__head">
              <text>{{ item.title }}</text>
              <text>{{ item.time }}</text>
            </view>
            <view>{{ item.text }}</view>
          </view>
        </view>
      </view>
      <template #footer>
        <view class="btn btn--dark btn--block" @tap="readAll">全部已读</view>
      </template>
    </SheetModal>
  </view>
</template>

<style scoped>
.home {
  padding-bottom: calc(var(--tabbar-space) + 6px);
}

.home-top {
  position: relative;
  z-index: 5;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: calc(env(safe-area-inset-top, 0px) + 14px) var(--pad-x) 10px;
}

.home-top__actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.home-top__bell {
  position: relative;
}

.home-top__dot {
  position: absolute;
  top: 8px;
  right: 9px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--rose);
  box-shadow: 0 0 0 2px var(--surface);
}


.hero {
  position: relative;
  margin: 2px 14px 0;
  padding: 22px 18px 14px;
  border-radius: 32px;
  overflow: hidden;
  background:
    radial-gradient(100% 70% at 92% 0%, #ffe8d5 0%, rgba(255, 232, 213, 0) 62%),
    radial-gradient(80% 60% at 0% 100%, #fbd9d0 0%, rgba(251, 217, 208, 0) 62%),
    linear-gradient(168deg, #fff8ef 0%, #fdece2 46%, #f6d5c4 100%);
  border: 1px solid rgba(255, 255, 255, 0.72);
  box-shadow: 0 28px 54px -34px rgba(150, 84, 48, 0.5);
}

.hero__comb {
  position: absolute;
  top: -32px;
  right: -46px;
  width: 210px;
  height: 210px;
  color: rgba(255, 255, 255, 0.62);
  pointer-events: none;
}

.hero__copy {
  position: relative;
  z-index: 2;
}

.hero__title {
  position: relative;
  margin-top: 11px;
  font-size: 30px;
  line-height: 1.26;
  letter-spacing: 0.015em;
  color: var(--ink);
  width: fit-content;
}

.hero__accent {
  position: relative;
  display: inline-block;
  color: var(--rose-deep);
}

.hero__underline {
  position: absolute;
  right: -6px;
  bottom: -3px;
  width: 108px;
  color: var(--peach);
  opacity: 0.85;
}

.hero__lead {
  margin-top: 14px;
  max-width: 100%;
  font-size: 12.8px;
  line-height: 1.75;
  color: var(--ink-3);
  letter-spacing: 0.01em;

}

.hero__stage {
  position: relative;
  height: 174px;
  margin: 8px -8px 0;
}

.hero__bee {
  position: absolute;
  left: 6px;
  top: 22px;
  z-index: 4;
}

.hero__bottle {
  position: absolute;
  border-radius: 22px;
  overflow: hidden;
  box-shadow: 0 18px 26px -18px rgba(110, 62, 34, 0.5);
}

.hero__bottle--back {
  left: 92px;
  top: 38px;
  width: 92px;
  height: 132px;
  transform: rotate(-7deg);
  z-index: 2;
  opacity: 0.96;
}

.hero__bottle--front {
  right: 4px;
  top: -2px;
  width: 124px;
  height: 170px;
  transform: rotate(4.5deg);
  z-index: 3;
}

.hero__score {
  position: absolute;
  left: 76px;
  bottom: 6px;
  z-index: 5;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px 8px 12px;
  border-radius: 16px;
  background: rgba(255, 252, 246, 0.9);
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow: 0 14px 26px -16px rgba(92, 52, 28, 0.5);

}

.hero__score-main {
  display: flex;
  align-items: baseline;
  gap: 5px;
}

.hero__score-label {
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.hero__score-num {
  font-size: 25px;
  font-weight: 700;
  line-height: 1;
  color: var(--rose-deep);
}

.hero__score-side {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-left: 10px;
  border-left: 1px solid var(--line);
}

.hero__score-profile {
  font-family: var(--font-serif);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.2;
  white-space: nowrap;
}

.hero__score-date {
  font-size: 9px;
  color: var(--muted);
  line-height: 1.2;
  white-space: nowrap;
}

.hero__actions {
  position: relative;
  z-index: 3;
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 10px;
}

.hero__cta {
  padding: 0 8px 0 22px;
  gap: 12px;
  min-height: 50px;
}

.hero__cta-arrow {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: rgba(255, 244, 228, 0.16);
  color: #ffe9c9;
}

.hero__sample {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-2);
  white-space: nowrap;
  padding: 8px 0;
}

.hero__trust {
  position: relative;
  z-index: 3;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
  font-size: 9.5px;
  letter-spacing: 0.02em;
  color: rgba(109, 87, 72, 0.78);
}

.hero__trust i {
  width: 2px;
  height: 2px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.6;
}


.tipbar {
  display: flex;
  align-items: center;
  gap: 10px;
  width: calc(100% - 36px);
  margin: 14px 18px 0;
  padding: 10px 12px;
  text-align: left;
  background: rgba(255, 253, 249, 0.9);
  border: 1px solid var(--line);
  border-radius: 18px;
  box-shadow: var(--shadow-1);
  transition: transform 0.2s var(--ease);
}

.tipbar:active {
  transform: scale(0.985);
}

.tipbar__icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 12px;
  background: var(--honey-soft);
  color: var(--honey-deep);
  flex-shrink: 0;
}

.tipbar__text {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
  gap: 1px;
}

.tipbar__text strong {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.35;
}

.tipbar__text span {
  font-size: 11px;
  color: var(--muted);
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tipbar__chev {
  color: var(--faint);
  flex-shrink: 0;
}


.home-tools {
  margin-top: 14px;
}

.tools {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0;
  padding: 4px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 22px;
  box-shadow: var(--shadow-1);
}

.tool {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 9px 6px 9px 8px;
  text-align: left;
  border-radius: 16px;
  transition: background 0.2s ease, transform 0.18s var(--ease);
}

.tool:active {
  transform: scale(0.96);
  background: var(--surface-2);
}

.tool + .tool::before {
  content: "";
  position: absolute;
  left: 0;
  top: 12px;
  bottom: 12px;
  width: 1px;
  background: var(--line);
}

.tool__icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 12px;
  flex-shrink: 0;
}

.tool__icon--sage {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.tool__icon--rose {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.tool__icon--honey {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.tool__copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}

.tool__copy b {
  font-family: var(--font-serif);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.25;
  white-space: nowrap;
}

.tool__copy em {
  font-style: normal;
  font-size: 9.5px;
  color: var(--muted);
  line-height: 1.3;
  white-space: nowrap;
}


.home-section {
  margin-top: 28px;
}

.home-scroll {
  padding: 2px 18px 10px;
  scroll-padding-left: 18px;
}

.home-scroll .pcard {
  margin-right: 0;
}

.pcard-skeleton {
  width: 196px;
  height: 310px;
  flex-shrink: 0;
  border-radius: 24px;
  background: linear-gradient(100deg, #f5ecdf 20%, #fbf5ec 40%, #f5ecdf 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

.home-empty {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 12.5px;
  color: var(--muted);
}


.plan {
  position: relative;
  display: block;
  width: 100%;
  padding: 18px 18px 16px;
  text-align: left;
  overflow: hidden;
  border-radius: 28px;
  background:
    radial-gradient(90% 70% at 100% 0%, #fbe2ac 0%, rgba(251, 226, 172, 0) 60%),
    linear-gradient(155deg, #fffaf0 0%, #fdf1d9 52%, #f8e1b8 100%);
  border: 1px solid rgba(255, 255, 255, 0.7);
  box-shadow: 0 24px 46px -32px rgba(150, 100, 36, 0.52);
  color: var(--ink);
  transition: transform 0.2s var(--ease);
}

.plan:active {
  transform: scale(0.988);
}

.plan__comb {
  position: absolute;
  top: -28px;
  right: -42px;
  width: 190px;
  height: 190px;
  color: rgba(255, 255, 255, 0.7);
  pointer-events: none;
}

.plan__head {
  position: relative;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.plan__title {
  margin-top: 7px;
  font-size: 21px;
  line-height: 1.3;
  white-space: nowrap;
}

.plan__day {
  display: flex;
  align-items: baseline;
  gap: 2px;
  padding-top: 2px;
  color: var(--honey-deep);
  flex-shrink: 0;
}

.plan__day-label {
  font-family: var(--font-num);
  font-size: 9px;
  letter-spacing: 0.16em;
  font-weight: 700;
}

.plan__day-num {
  font-size: 38px;
  font-weight: 700;
  line-height: 0.9;
  color: #8f5a17;
}

.plan__day-total {
  font-family: var(--font-num);
  font-size: 11px;
  color: rgba(143, 90, 23, 0.65);
}

.plan__desc {
  position: relative;
  margin-top: 8px;
  max-width: none;
  padding-right: 6px;
  font-size: 11.8px;
  line-height: 1.65;
  color: rgba(75, 55, 42, 0.82);

}

.plan__dots {
  position: relative;
  display: grid;
  grid-template-columns: repeat(21, minmax(0, 1fr));
  gap: 4px;
  margin-top: 14px;
}

.plan__dot {
  height: 6px;
  border-radius: 999px;
  background: rgba(165, 109, 28, 0.16);
}

.plan__dot.is-done {
  background: linear-gradient(90deg, #e8a948, #d88f2e);
}

.plan__dot.is-today {
  background: var(--rose);
  box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.16);
}

.plan__dot.is-flag {
  background: rgba(143, 90, 23, 0.42);
}

.plan__dot.is-flag.is-done {
  background: #b9761f;
}

.plan__foot {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 13px;
}

.plan__reward {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-2);
  white-space: nowrap;
}

.plan__reward i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--rose);
  flex-shrink: 0;
}

.plan__link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 7px 13px;
  border-radius: 999px;
  background: var(--espresso);
  color: #fff3e0;
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}


.note {
  position: relative;
  display: flex;
  gap: 12px;
  width: 100%;
  padding: 20px 18px 18px;
  text-align: left;
  overflow: hidden;
  border-radius: 28px;
  color: #fff3e2;
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(216, 143, 58, 0.42) 0%, rgba(216, 143, 58, 0) 60%),
    linear-gradient(155deg, #352016 0%, #2a1810 55%, #22130c 100%);
  box-shadow: 0 26px 48px -26px rgba(44, 26, 17, 0.7);
  transition: transform 0.2s var(--ease);
}

.note:active {
  transform: scale(0.988);
}

.note__watermark {
  position: absolute;
  right: 8px;
  bottom: -34px;
  font-size: 138px;
  font-weight: 700;
  font-style: italic;
  line-height: 1;
  color: rgba(246, 201, 109, 0.08);
  pointer-events: none;
}

.note__main {
  position: relative;
  z-index: 1;
  min-width: 0;
  flex: 1;
}

.note__title {
  margin-top: 10px;
  color: #fff5e6;
  font-size: 22px;
  line-height: 1.42;
  font-weight: 700;
}

.note__desc {
  margin-top: 9px;
  max-width: 275px;
  font-size: 11.5px;
  line-height: 1.7;
  color: rgba(255, 240, 222, 0.72);
}

.note__link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 13px;
  padding-bottom: 3px;
  border-bottom: 1px solid rgba(246, 201, 109, 0.5);
  font-size: 12px;
  font-weight: 600;
  color: #f6c96d;
}

.note__bee {
  position: relative;
  z-index: 1;
  flex-shrink: 0;
  margin-top: 2px;
  opacity: 0.96;
}


.home-foot {
  margin-top: 30px;
  text-align: center;
}

.home-foot__mark {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  color: var(--ink-2);
}

.home-foot__mark .serif {
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.home-foot__mark .num {
  font-size: 8px;
  letter-spacing: 0.22em;
  color: var(--muted);
}

.home-foot p {
  margin-top: 7px;
  font-size: 9.5px;
  line-height: 1.6;
  color: var(--faint);
}


.notices {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.notice {
  display: flex;
  gap: 10px;
  padding: 13px 14px;
  border-radius: 18px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.notice__dot {
  width: 6px;
  height: 6px;
  margin-top: 6px;
  border-radius: 50%;
  background: var(--faint);
  flex-shrink: 0;
}

.notice.is-unread .notice__dot {
  background: var(--rose);
  box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.14);
}

.notice__body {
  min-width: 0;
  flex: 1;
}

.notice__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.notice__head b {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}

.notice__head span {
  font-size: 10px;
  color: var(--faint);
  white-space: nowrap;
}

.notice__body p {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--ink-3);
}


</style>

