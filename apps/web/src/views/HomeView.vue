<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowRight,
  ArrowUpRight,
  Bell,
  CalendarCheck,
  ChevronRight,
  FlaskConical,
  MessageCircle,
  Search,
  TrendingUp,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import DemoBanner from "@/components/DemoBanner.vue";
import ProductCard from "@/components/ProductCard.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SectionHead from "@/components/SectionHead.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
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

const load = async () => {
  loading.value = true;
  try {
    overview.value = await api.getHomeOverview();
  } catch (err) {
    // remote 模式下首页聚合需要登录态；未登录或服务不可用时保持空状态，不伪造数据
    if (api.mode === "remote") toast(err instanceof Error ? err.message : "首页数据暂不可用", "warn");
  } finally {
    loading.value = false;
  }
};

onMounted(load);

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
  const result = await api.toggleFavorite(id);
  if (overview.value) overview.value.favoriteCount = result.favorites.length;
  store.favorites = result.favorites;
  toast(result.favorite ? "已收入你的收藏" : "已取消收藏", "success");
};
const readAll = () => {
  notices.value = notices.value.map((item) => ({ ...item, unread: false }));
  noticesOpen.value = false;
  toast("已读完小蜜的来信", "success");
};
const goQuick = (to: string) => router.push(to);
</script>

<template>
  <div class="page page--tab home">
    <!-- 品牌顶栏 -->
    <header class="home-top">
      <div class="brand-lockup">
        <BeeAvatar :size="38" ring />
        <div>
          <span class="brand-lockup__name">发小蜜</span>
          <span class="brand-lockup__latin">FA XIAO MI · HAIR ATELIER</span>
        </div>
      </div>
      <div class="home-top__actions">
        <button type="button" class="icon-btn" aria-label="搜索成分或产品" @click="goQuick('/ingredients')">
          <Search :size="18" :stroke-width="1.9" />
        </button>
        <button type="button" class="icon-btn home-top__bell" aria-label="小蜜来信" @click="noticesOpen = true">
          <Bell :size="18" :stroke-width="1.9" />
          <span v-if="notices.some((item) => item.unread)" class="home-top__dot"></span>
        </button>
      </div>
    </header>

    <!-- 演示模式横幅（契约 §2.5：mock 模式下必须渲染） -->
    <div v-if="api.mode === 'mock'" class="home-demo page-pad">
      <DemoBanner />
    </div>

    <!-- Hero -->
    <section class="hero">
      <svg class="hero__comb" viewBox="0 0 200 200" fill="none" aria-hidden="true">
        <path d="M104 12 L144 35 V81 L104 104 L64 81 V35 Z" stroke="currentColor" stroke-width="1" />
        <path d="M164 47 L204 70 V116 L164 139 L124 116 V70 Z" transform="translate(-16 26)" stroke="currentColor" stroke-width="1" />
        <path d="M44 57 L84 80 V126 L44 149 L4 126 V80 Z" transform="translate(12 48)" stroke="currentColor" stroke-width="1" />
      </svg>

      <div class="hero__copy">
        <span class="eyebrow">AI Hair Diagnosis · 60s</span>
        <h1 class="hero__title display">
          懂你的发质，<br />选对<span class="hero__accent">每一次洗护</span>。
          <svg class="hero__underline" viewBox="0 0 118 10" fill="none" aria-hidden="true">
            <path d="M2 7 C 20 2, 38 9, 58 5 C 78 1, 98 8, 116 4" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" />
          </svg>
        </h1>
        <p class="hero__lead">
          拍一张头皮照片，答 8 道小题。小蜜为你读出发质信号，从成分到产品，给出有依据的选择。
        </p>
      </div>

      <!-- 静物台：小蜜蜂 + 精选产品 -->
      <div class="hero__stage" aria-hidden="true">
        <BeeAvatar class="hero__bee" :size="88" ring float />
        <div v-if="heroProducts[1]" class="hero__bottle hero__bottle--back">
          <ProductVisual :product="heroProducts[1]" variant="card" />
        </div>
        <div v-if="heroProducts[0]" class="hero__bottle hero__bottle--front">
          <ProductVisual :product="heroProducts[0]" variant="card" />
        </div>
        <div v-if="latestReport" class="hero__score">
          <div class="hero__score-main">
            <span class="hero__score-label">综合状态</span>
            <span class="hero__score-num num">{{ latestReport.score }}</span>
          </div>
          <div class="hero__score-side">
            <span class="hero__score-profile">{{ latestReport.profile.shortName }}</span>
            <span class="hero__score-date">{{ latestReport.createdAt.slice(5, 10).replace("-", ".") }} 测</span>
          </div>
        </div>
      </div>

      <div class="hero__actions">
        <button type="button" class="btn btn--primary hero__cta" @click="router.push('/detect/photo')">
          立即检测发质
          <span class="hero__cta-arrow"><ArrowRight :size="15" :stroke-width="2.2" /></span>
        </button>
        <button type="button" class="btn btn--ghost hero__sub-cta" @click="router.push('/products')">查看洗护方案</button>
      </div>
      <p class="hero__trust">
        <span>不诊断疾病</span><i></i><span v-if="api.mode === 'mock'">演示照片仅留本机内存</span><span v-else>照片处理以隐私说明为准</span><i></i><span>{{ api.mode === 'mock' ? '规则演示' : '分析结果以实际服务为准' }}</span>
      </p>
    </section>

    <!-- 今日小蜜提示 -->
    <button v-if="overview" type="button" class="tipbar" @click="router.push('/checkin')">
      <span class="tipbar__icon"><CalendarCheck :size="17" :stroke-width="2" /></span>
      <span class="tipbar__text">
        <strong>21 天养护 · 第 {{ checkin?.displayDay }} 天</strong>
        <span>{{ tipText }}</span>
      </span>
      <ChevronRight :size="16" :stroke-width="2" class="tipbar__chev" />
    </button>

    <!-- 快捷服务台 -->
    <section class="home-tools page-pad">
      <div class="tools">
        <button type="button" class="tool" @click="goQuick('/ingredients')">
          <span class="tool__icon tool__icon--sage"><FlaskConical :size="19" :stroke-width="1.9" /></span>
          <span class="tool__copy"><b>成分速查</b><em>看懂瓶身</em></span>
        </button>
        <button type="button" class="tool" @click="goQuick('/history')">
          <span class="tool__icon tool__icon--rose"><TrendingUp :size="19" :stroke-width="1.9" /></span>
          <span class="tool__copy"><b>历史报告</b><em>看趋势</em></span>
        </button>
        <button type="button" class="tool" @click="goQuick('/advisor')">
          <span class="tool__icon tool__icon--honey"><MessageCircle :size="19" :stroke-width="1.9" /></span>
          <span class="tool__copy"><b>问小蜜</b><em>AI 顾问</em></span>
        </button>
      </div>
    </section>

    <!-- 为你优选 -->
    <section class="home-section">
      <div class="page-pad">
        <SectionHead
          eyebrow="Matched for you"
          :title="latestReport ? `为「${latestReport.profile.shortName}」精选` : '小蜜为你精选'"
          :sub="latestReport ? '按匹配度排序 · 商品为演示数据，无购买链接' : '完成检测后，将按你的发质重新排序'"
          action-text="全部"
          @action="router.push('/products')"
        />
      </div>
      <div v-if="recommendations.length" class="home-scroll scroll-x">
        <ProductCard
          v-for="(item, index) in recommendations"
          :key="item.product.id"
          :item="item"
          compact
          :rank="index + 1"
          @open="openProduct"
          @toggle-favorite="toggleFavorite"
        />
      </div>
      <div v-else-if="loading" class="home-scroll scroll-x">
        <div v-for="n in 2" :key="n" class="pcard-skeleton"></div>
      </div>
      <div v-else class="home-empty page-pad">
        <p>还没有匹配结果，先完成一次发质检测吧。</p>
        <button type="button" class="btn btn--primary btn--sm" @click="router.push('/detect/photo')">去检测</button>
      </div>
    </section>

    <!-- 21 天养护计划 -->
    <section v-if="overview" class="home-section page-pad">
      <button type="button" class="plan" @click="router.push('/checkin')">
        <svg class="plan__comb" viewBox="0 0 180 180" fill="none" aria-hidden="true">
          <path d="M90 8 L128 30 V74 L90 96 L52 74 V30 Z" stroke="currentColor" stroke-width="1" />
          <path d="M146 48 L184 70 V114 L146 136 L108 114 V70 Z" stroke="currentColor" stroke-width="1" />
          <path d="M52 106 L90 128 V172 L52 194 L14 172 V128 Z" stroke="currentColor" stroke-width="1" />
        </svg>
        <div class="plan__head">
          <div>
            <span class="eyebrow">21-Day Scalp Ritual</span>
            <h3 class="plan__title display">把头皮，养回平衡。</h3>
          </div>
          <div class="plan__day">
            <span class="plan__day-label">DAY</span>
            <span class="plan__day-num num">{{ String(checkin?.displayDay ?? 1).padStart(2, "0") }}</span>
            <span class="plan__day-total">/ 21</span>
          </div>
        </div>
        <p class="plan__desc">{{ tipText }}。每天 1 分钟，第 7、14、21 天各有一次阶段小礼。</p>
        <div class="plan__dots" aria-hidden="true">
          <span
            v-for="day in 21"
            :key="day"
            class="plan__dot"
            :class="{ 'is-done': day <= (checkin?.streak ?? 0), 'is-today': day === checkin?.displayDay && !checkin?.todayChecked, 'is-flag': [7, 14, 21].includes(day) }"
          ></span>
        </div>
        <div class="plan__foot">
          <span class="plan__reward">
            <i></i>{{ checkin?.todayChecked ? "今日已完成，明天继续" : `今日打卡 +${checkin?.nextReward ?? 5} 蜜豆` }}
          </span>
          <span class="plan__link">{{ checkin?.todayChecked ? "查看记录" : "去打卡" }} <ArrowUpRight :size="15" :stroke-width="2.1" /></span>
        </div>
      </button>
    </section>

    <!-- 成分手帖 -->
    <section class="home-section page-pad">
      <button type="button" class="note" @click="router.push('/ingredients')">
        <span class="note__watermark num">B5</span>
        <div class="note__main">
          <span class="eyebrow eyebrow--light">Ingredient Notes · 成分手帖</span>
          <h3 class="note__title display">泛醇：让清洁不紧绷的<br />温柔助手。</h3>
          <p class="note__desc">维生素 B5 的稳定形式，能附着在发丝与头皮表面形成保湿层。敏感、换季、染烫后，都可以优先考虑它。</p>
          <span class="note__link">读懂这个成分 <ArrowRight :size="14" :stroke-width="2" /></span>
        </div>
        <BeeAvatar class="note__bee" :size="46" />
      </button>
    </section>

    <footer class="home-foot page-pad">
      <div class="home-foot__mark">
        <span class="serif">发小蜜</span>
        <span class="num">FA XIAO MI · HAIR ATELIER</span>
      </div>
      <p>提供日常护发参考，不替代医疗诊断。AI 辅助生成的内容均会明确标注。</p>
    </footer>

    <SheetModal v-model="noticesOpen" title="小蜜来信" sub="养护提醒与内容更新，都在这里">
      <ul class="notices">
        <li v-for="item in notices" :key="item.id" class="notice" :class="{ 'is-unread': item.unread }">
          <span class="notice__dot"></span>
          <div class="notice__body">
            <div class="notice__head">
              <b>{{ item.title }}</b>
              <span>{{ item.time }}</span>
            </div>
            <p>{{ item.text }}</p>
          </div>
        </li>
      </ul>
      <template #footer>
        <button type="button" class="btn btn--dark btn--block" @click="readAll">全部已读</button>
      </template>
    </SheetModal>
  </div>
</template>

<style scoped>
.home {
  /* 悬浮 tabbar 占位：92px + 安全区；再留 12px 呼吸，最后一行不被遮挡 */
  padding-bottom: calc(var(--tabbar-space) + 12px);
}

.home-demo {
  margin: 0 0 10px;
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

/* ---------- Hero ---------- */
.hero {
  position: relative;
  margin: 2px 14px 0;
  padding: 22px 18px 14px;
  border-radius: var(--hb-radius-lg);
  overflow: hidden;
  background: var(--hb-gradient-warm);
  border: 1px solid var(--hb-line);
  box-shadow: var(--hb-shadow-card);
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
  font-size: clamp(30px, 8.6vw, 36px);
  line-height: var(--hb-leading-tight);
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
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-relaxed);
  color: var(--ink-3);
  letter-spacing: 0.01em;
  text-wrap: pretty;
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
  border-radius: var(--hb-radius-card);
  overflow: hidden;
  box-shadow: var(--hb-shadow-card);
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
  border-radius: var(--hb-radius-card);
  background: var(--hb-surface);
  border: 1px solid var(--hb-line);
  box-shadow: var(--hb-shadow-card);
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
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
}

.hero__cta {
  padding: 0 8px 0 22px;
  gap: 12px;
  min-height: 50px;
  flex: 1 1 auto;
}

.hero__cta-arrow {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: var(--hb-radius-pill);
  background: rgba(255, 249, 245, 0.18);
  color: var(--hb-surface);
}

/* 次按钮：btn--ghost 与主按钮等高；窄屏自动换行到第二行整行显示 */
.hero__sub-cta {
  min-height: 50px;
  padding: 0 16px;
  background: var(--hb-surface);
  font-size: var(--hb-font-base);
  flex: 0 0 auto;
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
  color: var(--hb-text-3);
}

.hero__trust i {
  width: 2px;
  height: 2px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.6;
}

/* ---------- Tip bar ---------- */
.tipbar {
  display: flex;
  align-items: center;
  gap: 10px;
  width: calc(100% - 36px);
  margin: 14px 18px 0;
  padding: 10px 12px;
  text-align: left;
  background: var(--hb-surface);
  border: 1px solid var(--line);
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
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
  border-radius: var(--hb-radius-md);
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
  font-size: var(--hb-font-sm);
  font-weight: 700;
  color: var(--ink);
  line-height: 1.35;
}

.tipbar__text span {
  font-size: var(--hb-font-xs);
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

/* ---------- Tools ---------- */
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
  border-radius: var(--hb-radius-card);
  box-shadow: var(--hb-shadow-card);
}

.tool {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 9px 6px 9px 8px;
  text-align: left;
  border-radius: var(--hb-radius-md);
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
  border-radius: var(--hb-radius-md);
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
  font-size: var(--hb-font-base);
  font-weight: 700;
  color: var(--ink);
  line-height: 1.25;
  white-space: nowrap;
}

.tool__copy em {
  font-style: normal;
  font-size: var(--hb-font-xs);
  color: var(--muted);
  line-height: 1.3;
  white-space: nowrap;
}

/* ---------- Sections ---------- */
.home-section {
  margin-top: 28px;
}

.home-scroll {
  padding: 2px 18px 10px;
  scroll-padding-left: 18px;
}

.home-scroll :deep(.pcard) {
  margin-right: 0;
}

.pcard-skeleton {
  width: 196px;
  height: 310px;
  flex-shrink: 0;
  border-radius: var(--hb-radius-card);
  background: linear-gradient(100deg, var(--hb-neutral-soft) 20%, var(--hb-bg) 40%, var(--hb-neutral-soft) 60%);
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

/* ---------- 21-day plan ---------- */
.plan {
  position: relative;
  display: block;
  width: 100%;
  padding: 18px 18px 16px;
  text-align: left;
  overflow: hidden;
  border-radius: var(--hb-radius-lg);
  background: var(--hb-gradient-honey);
  border: 1px solid var(--hb-line);
  box-shadow: var(--hb-shadow-card);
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
  font-size: var(--hb-font-xl);
  line-height: var(--hb-leading-tight);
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
  color: var(--hb-warning-ink);
}

.plan__day-total {
  font-family: var(--font-num);
  font-size: 11px;
  color: rgba(154, 104, 28, 0.65);
}

.plan__desc {
  position: relative;
  margin-top: 8px;
  max-width: none;
  padding-right: 6px;
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-base);
  color: rgba(41, 36, 33, 0.82);
  text-wrap: pretty;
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
  border-radius: var(--hb-radius-pill);
  background: rgba(154, 104, 28, 0.16);
}

.plan__dot.is-done {
  background: var(--hb-accent);
}

.plan__dot.is-today {
  background: var(--rose);
  box-shadow: 0 0 0 3px rgba(239, 98, 125, 0.16);
}

.plan__dot.is-flag {
  background: rgba(154, 104, 28, 0.42);
}

.plan__dot.is-flag.is-done {
  background: var(--hb-gold-ink);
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
  color: var(--hb-bg);
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

/* ---------- Ingredient note ---------- */
.note {
  position: relative;
  display: flex;
  gap: 12px;
  width: 100%;
  padding: 20px 18px 18px;
  text-align: left;
  overflow: hidden;
  border-radius: var(--hb-radius-lg);
  color: var(--hb-bg);
  background: var(--hb-ink-deep);
  box-shadow: var(--hb-shadow-card);
  transition: transform 0.2s var(--ease);
}

.note:active {
  transform: scale(0.988);
}

.note__watermark {
  position: absolute;
  right: 8px;
  bottom: -34px;
  font-size: var(--hb-font-3xl);
  font-weight: 700;
  font-style: italic;
  line-height: 1;
  color: rgba(243, 184, 75, 0.08);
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
  color: var(--hb-bg);
  font-size: var(--hb-font-xl);
  line-height: var(--hb-leading-tight);
  font-weight: 700;
}

.note__desc {
  margin-top: 9px;
  max-width: 275px;
  font-size: var(--hb-font-sm);
  line-height: var(--hb-leading-relaxed);
  color: rgba(255, 249, 245, 0.72);
}

.note__link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 13px;
  padding-bottom: 3px;
  border-bottom: 1px solid rgba(243, 184, 75, 0.5);
  font-size: var(--hb-font-sm);
  font-weight: 600;
  color: var(--hb-accent);
}

.note__bee {
  position: relative;
  z-index: 1;
  flex-shrink: 0;
  margin-top: 2px;
  opacity: 0.96;
}

/* ---------- Footer ---------- */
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

/* ---------- Notices ---------- */
.notices {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.notice {
  display: flex;
  gap: 10px;
  padding: 13px 14px;
  border-radius: var(--hb-radius-card);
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
  box-shadow: 0 0 0 3px rgba(239, 98, 125, 0.14);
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

@media (max-width: 380px) {
  .tool {
    gap: 4px;
    padding: 9px 4px;
  }

  .tool__icon {
    width: 28px;
    height: 28px;
  }

  .tool__copy b {
    font-family: var(--font-sans);
    font-size: var(--hb-font-sm);
    letter-spacing: 0;
  }
}

@media (max-width: 374px) {
  .hero {
    margin: 2px 12px 0;
    padding: 20px 16px 12px;
  }

  .hero__bottle--front {
    width: 112px;
    height: 158px;
    right: 2px;
  }

  .hero__bottle--back {
    left: 82px;
    width: 84px;
    height: 122px;
  }

  .hero__bee {
    left: 2px;
  }

  .hero__score {
    left: 48px;
    right: 8px;
    bottom: 2px;
  }

  .hero__actions {
    flex-direction: column;
    align-items: stretch;
  }

  .hero__cta,
  .hero__sub-cta {
    width: 100%;
    justify-content: space-between;
  }

  .hero__sub-cta {
    justify-content: center;
  }

  .tool__copy em {
    font-size: var(--hb-font-xs);
  }
}
</style>
