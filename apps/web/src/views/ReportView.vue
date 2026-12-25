<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  ArrowRight,
  BadgeCheck,
  Bookmark,
  Camera,
  CalendarDays,
  Check,
  ChevronRight,
  Download,
  Leaf,
  MessageCircle,
  RefreshCw,
  Share2,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  X,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import ProductCard from "@/components/ProductCard.vue";
import ScoreRing from "@/components/ScoreRing.vue";
import SectionHead from "@/components/SectionHead.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import { formatDateCN } from "@/domain/recommendation";
import type { AnalysisReport, ProductWithFit } from "@/types";

const route = useRoute();
const router = useRouter();
const report = ref<AnalysisReport | null>(null);
const isDemo = ref(false);
const loading = ref(true);
const shareOpen = ref(false);
const fresh = ref(route.query.fresh === "1");

const savedIds = ref<string[]>([]);
try {
  savedIds.value = JSON.parse(window.localStorage.getItem("fxm:savedReports") ?? "[]");
} catch {
  savedIds.value = [];
}

onMounted(async () => {
  const result = await api.getReport();
  report.value = result.report;
  isDemo.value = result.isDemo;
  loading.value = false;
  if (fresh.value) {
    toast("报告已生成，+30 蜜豆已到账", "success", 2600);
  }
});

const saved = computed(() => (report.value ? savedIds.value.includes(report.value.id) : false));

const toggleSaved = () => {
  if (!report.value) return;
  const id = report.value.id;
  savedIds.value = savedIds.value.includes(id) ? savedIds.value.filter((item) => item !== id) : [...savedIds.value, id];
  try {
    window.localStorage.setItem("fxm:savedReports", JSON.stringify(savedIds.value));
  } catch {
    // ignore storage errors
  }
  toast(saved.value ? "已收藏这份报告" : "已取消收藏", "success");
};

const topIssue = computed(() => {
  if (!report.value) return null;
  return [...report.value.issues].sort((a, b) => b.score - a.score)[0];
});

const recommendations = computed<ProductWithFit[]>(() => {
  if (!report.value) return [];
  return report.value.recommendations.map((item) => ({
    product: item.product,
    fitScore: item.fitScore,
    reasons: item.reasons,
    matchedIngredients: item.matchedIngredients,
    favorite: store.favorites.includes(item.product.id),
  }));
});

const qualityLabel = computed(() => {
  const q = report.value?.imageQuality;
  if (q === "good") return "照片 + 问卷";
  if (q === "fair") return "照片质量一般 · 问卷为主";
  return "问卷为主";
});

const dateLabel = computed(() => (report.value ? formatDateCN(report.value.createdAt, true) : ""));
const shortDate = computed(() => {
  if (!report.value) return "";
  const d = new Date(report.value.createdAt);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}`;
});

const openProduct = (id: string) => router.push(`/product/${id}`);

const toggleFavorite = async (id: string) => {
  const result = await api.toggleFavorite(id);
  store.favorites = result.favorites;
  toast(result.favorite ? "已收藏商品" : "已取消收藏", "success");
};

const shareText = computed(() => {
  if (!report.value) return "";
  return `我的发小蜜发质报告：${report.value.title}，综合状态 ${report.value.score} 分。`;
});

const nativeShare = async () => {
  const data = { title: "发小蜜 · 我的发质报告", text: shareText.value, url: window.location.href };
  if (navigator.share) {
    try {
      await navigator.share(data);
      return;
    } catch {
      // 用户取消分享时静默返回
      return;
    }
  }
  try {
    await navigator.clipboard.writeText(`${shareText.value} ${window.location.href}`);
    toast("报告链接已复制，去分享给好友吧", "success");
  } catch {
    toast("长按地址栏复制链接即可分享");
  }
};

const savePoster = () => {
  toast("海报已生成，长按海报即可保存（演示环境）", "success", 2600);
};

const issueTone = (score: number) => (score >= 58 ? "high" : score >= 35 ? "mid" : "low");
</script>

<template>
  <div class="page page--tab report">
    <!-- 顶栏 -->
    <header class="report-top">
      <div class="brand-lockup">
        <BeeAvatar :size="34" ring />
        <div>
          <span class="report-top__title">发质报告</span>
          <span class="brand-lockup__latin">HAIR DIAGNOSIS REPORT</span>
        </div>
      </div>
      <div class="report-top__actions">
        <button type="button" class="icon-btn" :aria-label="saved ? '取消收藏报告' : '收藏报告'" :aria-pressed="saved" @click="toggleSaved">
          <Bookmark :size="17" :stroke-width="1.9" :fill="saved ? 'currentColor' : 'none'" :class="{ 'is-saved': saved }" />
        </button>
        <button type="button" class="icon-btn" aria-label="分享报告" @click="shareOpen = true">
          <Share2 :size="17" :stroke-width="1.9" />
        </button>
      </div>
    </header>

    <div v-if="loading" class="report-loading page-pad">
      <div class="report-loading__hero"></div>
      <div class="report-loading__line"></div>
      <div class="report-loading__line report-loading__line--short"></div>
    </div>

    <template v-else-if="report">
      <div v-if="isDemo" class="report-demo page-pad">
        <span><Sparkles :size="13" :stroke-width="2" /> 这是一份示例报告</span>
        <button type="button" @click="router.push('/detect/photo')">测测我的 <ChevronRight :size="13" :stroke-width="2" /></button>
      </div>

      <!-- 报告主卡 -->
      <section class="page-pad report-hero">
        <div class="hero-card">
          <svg class="hero-card__comb" viewBox="0 0 220 220" fill="none" aria-hidden="true">
            <path d="M110 10 L154 35 V85 L110 110 L66 85 V35 Z" stroke="currentColor" stroke-width="1" />
            <path d="M172 48 L216 73 V123 L172 148 L128 123 V73 Z" transform="translate(-10 24)" stroke="currentColor" stroke-width="1" />
            <path d="M48 120 L92 145 V195 L48 220 L4 195 V145 Z" transform="translate(8 18)" stroke="currentColor" stroke-width="1" />
          </svg>
          <div class="hero-card__top">
            <div class="hero-card__headline">
              <span class="eyebrow eyebrow--light">{{ shortDate }} · 发质诊断</span>
              <h1 class="hero-card__title display">
                {{ report.profile.shortName }}<br />
                <em>兼顾{{ report.secondaryProfile.shortName }}</em>
              </h1>
            </div>
            <ScoreRing :score="report.score" :size="110" :stroke="8" tone="cream" :track="'rgba(255,255,255,0.2)'" :duration="1100">
              <template #default="{ display }">
                <span class="hero-card__score num">{{ display }}</span>
                <em class="hero-card__score-label">综合状态</em>
              </template>
            </ScoreRing>
          </div>

          <p class="hero-card__desc">{{ report.profile.description }}</p>

          <div class="hero-card__meta">
            <span><BadgeCheck :size="13" :stroke-width="2" /> 置信度 {{ report.confidence }}%</span>
            <span><Camera :size="13" :stroke-width="2" /> {{ qualityLabel }}</span>
          </div>
          <div v-if="fresh" class="hero-card__fresh"><i></i> 刚刚生成 · 已存入历史报告</div>
        </div>
      </section>

      <!-- 小蜜解读 -->
      <section class="page-pad report-block">
        <div class="insight">
          <div class="insight__avatar">
            <BeeAvatar :size="46" ring />
            <span>小蜜解读</span>
          </div>
          <p>{{ report.summary }}</p>
          <div class="insight__foot">
            <span><Leaf :size="13" :stroke-width="2" /> 先调整一个变量，观察 7–14 天</span>
            <button type="button" @click="router.push('/advisor')">继续问小蜜 <ArrowRight :size="13" :stroke-width="2.1" /></button>
          </div>
        </div>
      </section>

      <!-- 五项信号 -->
      <section class="page-pad report-block">
        <SectionHead
          eyebrow="Five Signals"
          title="头皮的五个信号"
          :sub="topIssue ? `当前最值得留意的是「${topIssue.label} · ${topIssue.level}」` : ''"
        />
        <div class="signals">
          <div
            v-for="issue in report.issues"
            :key="issue.key"
            class="signal"
            :class="{ 'is-top': issue.key === topIssue?.key }"
          >
            <div class="signal__row">
              <div class="signal__name">
                <b>{{ issue.label }}</b>
                <span class="signal__level" :class="`signal__level--${issueTone(issue.score)}`">{{ issue.level }}</span>
                <em v-if="issue.key === topIssue?.key">重点留意</em>
              </div>
              <span class="signal__score num">{{ issue.score }}</span>
            </div>
            <div class="signal__bar">
              <i :style="{ width: `${Math.max(8, issue.score)}%` }"></i>
            </div>
            <p v-if="issue.key === topIssue?.key" class="signal__summary">{{ issue.summary }}</p>
          </div>
        </div>
      </section>

      <!-- 成分方向 -->
      <section class="page-pad report-block">
        <SectionHead eyebrow="Ingredients" title="成分方向：宜与忌" sub="不是越多越好，先选对方向，再谈浓度。" />
        <div class="dirs">
          <div class="dir dir--yes">
            <div class="dir__head">
              <span class="dir__mark"><Check :size="14" :stroke-width="2.6" /></span>
              <div><b>建议靠近</b><em>优先考虑的成分</em></div>
            </div>
            <ul>
              <li v-for="item in report.ingredientGoals" :key="item">{{ item }}</li>
            </ul>
          </div>
          <div class="dir dir--no">
            <div class="dir__head">
              <span class="dir__mark"><X :size="14" :stroke-width="2.6" /></span>
              <div><b>尽量避开</b><em>近期减少接触</em></div>
            </div>
            <ul>
              <li v-for="item in report.avoidIngredients" :key="item">{{ item }}</li>
            </ul>
          </div>
        </div>
        <p class="dirs__note">功效成分需要周期使用；若头皮有破损、明显红肿或渗液，请先就医。</p>
      </section>

      <!-- 小蜜优选 -->
      <section class="report-block report-block--flush">
        <div class="page-pad">
          <SectionHead
            eyebrow="Top 3 for you"
            title="按匹配度，只推三款"
            sub="排序依据：发质匹配 → 成分适配 → 预算；商品为演示数据，不影响排序。"
          />
        </div>
        <div class="page-pad recs">
          <ProductCard
            v-for="(item, index) in recommendations"
            :key="item.product.id"
            :item="item"
            :rank="index + 1"
            @open="openProduct"
            @toggle-favorite="toggleFavorite"
          />
        </div>
        <p class="recs__note page-pad">
          推荐为护理方向参考，不替代医生或药师建议。商品为演示数据集，无购买链接。
        </p>
      </section>

      <!-- 行动区 -->
      <section class="page-pad report-block">
        <div class="actions">
          <button type="button" class="btn btn--primary btn--block" @click="router.push('/advisor')">
            <MessageCircle :size="17" :stroke-width="2" />
            问小蜜：接下来怎么用？
          </button>
          <div class="actions__row">
            <button type="button" class="btn btn--ghost btn--sm" @click="shareOpen = true">
              <Share2 :size="15" :stroke-width="1.9" />
              生成分享海报
            </button>
            <button type="button" class="btn btn--ghost btn--sm" @click="router.push('/history')">
              <TrendingUp :size="15" :stroke-width="1.9" />
              看历史趋势
            </button>
          </div>
        </div>
      </section>

      <!-- 复测提示 -->
      <section class="page-pad">
        <button type="button" class="retest" @click="router.push('/detect/photo')">
          <span class="retest__icon"><RefreshCw :size="17" :stroke-width="1.9" /></span>
          <span class="retest__text">
            <b>3–4 周后复测，看看变化</b>
            <em>同样的光线与角度，趋势对比会更有意义</em>
          </span>
          <ChevronRight :size="17" :stroke-width="2" />
        </button>
      </section>

      <!-- 免责声明 -->
      <footer class="report-disclaimer page-pad">
        <div class="report-disclaimer__box">
          <ShieldCheck :size="15" :stroke-width="1.9" />
          <p>
            <b>AI 辅助生成 · 仅供日常护发参考，不构成医疗诊断或治疗建议。</b>
            若出现明显红斑、破损、渗液、疼痛或突然大量脱发，请及时前往医院皮肤科。
          </p>
        </div>
        <span class="report-disclaimer__meta num">{{ report.aiMetadata.model }} · {{ report.aiMetadata.promptVersion }} · {{ report.id }}</span>
      </footer>
    </template>

    <!-- 分享海报弹层 -->
    <SheetModal v-model="shareOpen" title="分享你的发质报告" sub="保存海报或分享给好友，一起把头皮养好" tall>
      <template v-if="report">
        <div class="poster-wrap">
          <div class="poster" aria-label="发质报告分享海报">
            <div class="poster__head">
              <div class="poster__brand">
                <BeeAvatar :size="34" ring />
                <div><b>发小蜜</b><em>FA XIAO MI · HAIR ATELIER</em></div>
              </div>
              <span class="poster__tag">发质报告</span>
            </div>
            <div class="poster__hero">
              <div class="poster__score">
                <span class="poster__score-num num">{{ report.score }}</span>
                <em>/ 100 综合状态</em>
              </div>
              <div class="poster__profile">
                <b>{{ report.profile.shortName }}</b>
                <em>兼顾{{ report.secondaryProfile.shortName }}</em>
              </div>
            </div>
            <div class="poster__signals">
              <div v-for="issue in report.issues.slice(0, 3)" :key="issue.key" class="poster__signal">
                <span>{{ issue.label }} <em>{{ issue.level }}</em></span>
                <i><b :style="{ width: `${issue.score}%` }"></b></i>
              </div>
            </div>
            <p class="poster__quote">“{{ report.summary.split("。")[0] }}。”</p>
            <div class="poster__pick">
              <span>小蜜首选</span>
              <b>{{ report.recommendations[0]?.product.name }}</b>
              <em>匹配度 {{ report.recommendations[0]?.fitScore }}% · ¥{{ report.recommendations[0]?.product.price }}</em>
            </div>
            <div class="poster__foot">
              <div>
                <b>长按识别，测测你的发质</b>
                <em>AI 辅助生成 · 仅供日常护理参考，不构成医疗诊断</em>
              </div>
              <div class="poster__qr" aria-hidden="true">
                <span v-for="n in 25" :key="n" :class="{ 'is-on': [1, 2, 4, 5, 7, 8, 9, 11, 13, 15, 17, 18, 19, 21, 22, 24, 25].includes(n) }"></span>
              </div>
            </div>
          </div>
        </div>
        <div class="share-actions">
          <button type="button" class="btn btn--primary btn--block" @click="savePoster">
            <Download :size="16" :stroke-width="2.1" />
            保存海报
          </button>
          <button type="button" class="btn btn--ghost btn--block" @click="nativeShare">
            <Share2 :size="16" :stroke-width="1.9" />
            分享给好友
          </button>
        </div>
      </template>
    </SheetModal>
  </div>
</template>

<style scoped>
.report {
  padding-bottom: calc(var(--tabbar-space) + 8px);
}

.report-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: calc(env(safe-area-inset-top, 0px) + 14px) var(--pad-x) 10px;
}

.report-top__title {
  display: block;
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 17px;
  line-height: 1.15;
  color: var(--ink);
}

.report-top__actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.report-top__actions .is-saved {
  color: var(--rose);
}

.report-loading {
  padding-top: 10px;
}

.report-loading__hero {
  height: 248px;
  border-radius: 30px;
  background: linear-gradient(100deg, #f0dfd2 20%, #f9ede3 40%, #f0dfd2 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.report-loading__line {
  height: 14px;
  margin-top: 18px;
  border-radius: 999px;
  background: #f0e5d8;
}

.report-loading__line--short {
  width: 62%;
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

.report-demo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  padding: 9px 13px;
  border-radius: 14px;
  background: var(--honey-soft);
  font-size: 11.5px;
  color: #6f4a15;
}

.report-demo span,
.report-demo button {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.report-demo button {
  font-weight: 700;
  color: var(--honey-deep);
}

/* 主卡 */
.report-hero {
  padding-top: 4px;
}

.hero-card {
  position: relative;
  padding: 19px 18px 15px;
  border-radius: 30px;
  overflow: hidden;
  color: #fff5e6;
  background:
    radial-gradient(85% 70% at 100% 0%, rgba(252, 208, 132, 0.5) 0%, rgba(252, 208, 132, 0) 60%),
    linear-gradient(148deg, #b43c52 0%, #d55869 30%, #ec8061 68%, #f1ae5c 112%);
  box-shadow: 0 28px 52px -28px rgba(170, 74, 62, 0.68), inset 0 1px 0 rgba(255, 255, 255, 0.25);
}

.hero-card__comb {
  position: absolute;
  top: -34px;
  right: -40px;
  width: 220px;
  height: 220px;
  color: rgba(255, 255, 255, 0.18);
  pointer-events: none;
}

.hero-card__top {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.hero-card__headline {
  min-width: 0;
}

.hero-card__title {
  margin-top: 9px;
  color: #fff7ec;
  font-size: clamp(23px, 6.6vw, 28px);
  line-height: 1.32;
}

.hero-card__title em {
  font-style: normal;
  font-weight: 500;
  font-size: 0.82em;
  color: rgba(255, 238, 214, 0.88);
}

.hero-card__score {
  display: block;
  font-size: 34px;
  font-weight: 700;
  line-height: 1;
  color: #fffaf0;
}

.hero-card__score-label {
  display: block;
  margin-top: 4px;
  font-style: normal;
  font-family: var(--font-sans);
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.14em;
  color: rgba(255, 244, 228, 0.78);
}

.hero-card__desc {
  position: relative;
  margin-top: 11px;
  font-size: 11.8px;
  line-height: 1.68;
  color: rgba(255, 243, 228, 0.82);
  text-wrap: pretty;
}

.hero-card__meta {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.hero-card__meta span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 9px;
  border-radius: 999px;
  background: rgba(255, 250, 242, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.16);
  font-size: 9.8px;
  font-weight: 500;
  color: rgba(255, 248, 238, 0.92);
  white-space: nowrap;
  backdrop-filter: blur(6px);
}

.hero-card__fresh {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 10px;
  font-size: 10px;
  color: #ffe3b5;
}

.hero-card__fresh i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #ffe3b5;
  box-shadow: 0 0 0 3px rgba(255, 227, 181, 0.22);
}

/* 解读 */
.report-block {
  margin-top: 22px;
}

.report-block--flush {
  margin-top: 26px;
}

.insight {
  padding: 15px 15px 12px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
}

.insight__avatar {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 9px;
}

.insight__avatar span {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: var(--honey-deep);
}

.insight > p {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 500;
  line-height: 1.82;
  color: var(--ink-2);
  text-wrap: pretty;
}

.insight__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 11px;
  padding-top: 10px;
  border-top: 1px solid var(--line);
}

.insight__foot span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10px;
  color: var(--muted);
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.insight__foot span svg {
  color: var(--sage);
  flex-shrink: 0;
}

.insight__foot button {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
  font-size: 11px;
  font-weight: 600;
  color: var(--rose-deep);
  white-space: nowrap;
}

/* 信号 */
.signals {
  padding: 5px 15px 4px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
}

.signal {
  padding: 11px 0 12px;
}

.signal + .signal {
  border-top: 1px solid var(--line);
}

.signal__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.signal__name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px 6px;
  min-width: 0;
}

.signal__name b {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
}

.signal__level {
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 9.5px;
  font-weight: 600;
  line-height: 1.5;
  white-space: nowrap;
  background: var(--surface-3);
  color: var(--ink-3);
}

.signal__level--high {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.signal__level--mid {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.signal__level--low {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.signal__name em {
  font-style: normal;
  padding: 2px 6px;
  border-radius: 6px;
  background: var(--rose);
  color: #fff8ee;
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.signal__score {
  font-size: 17px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1;
  flex-shrink: 0;
}

.signal__bar {
  height: 4px;
  margin-top: 8px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.08);
  overflow: hidden;
}

.signal__bar i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #e2666f 0%, #ee9560 58%, #f1bb63 100%);
}

.signal.is-top .signal__bar i {
  background: linear-gradient(90deg, #d9556a 0%, #ef8b5f 100%);
}

.signal__summary {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 11px;
  background: var(--rose-tint);
  font-size: 11px;
  line-height: 1.6;
  color: var(--ink-3);
  text-wrap: pretty;
}

/* 成分方向 */
.dirs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.dir {
  padding: 13px 12px 13px;
  border-radius: 22px;
  border: 1px solid transparent;
  min-width: 0;
}

.dir--yes {
  background: linear-gradient(160deg, #f1f7ee 0%, #e6f0e2 100%);
  border-color: rgba(94, 138, 106, 0.18);
}

.dir--no {
  background: linear-gradient(160deg, #fff3ee 0%, #fbe5df 100%);
  border-color: rgba(223, 91, 108, 0.16);
}

.dir__head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dir__mark {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 10px;
  flex-shrink: 0;
}

.dir--yes .dir__mark {
  background: #5e8a6a;
  color: #f7fbf4;
}

.dir--no .dir__mark {
  background: var(--rose);
  color: #fff8ee;
}

.dir__head b {
  display: block;
  font-family: var(--font-serif);
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--ink);
}

.dir__head em {
  display: block;
  font-style: normal;
  font-size: 9.5px;
  color: var(--muted);
  line-height: 1.4;
  margin-top: 1px;
}

.dir ul {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 12px;
}

.dir li {
  position: relative;
  padding-left: 11px;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--ink-2);
  text-wrap: pretty;
}

.dir li::before {
  content: "";
  position: absolute;
  left: 0;
  top: 6px;
  width: 4px;
  height: 4px;
  border-radius: 50%;
}

.dir--yes li::before {
  background: var(--sage);
}

.dir--no li::before {
  background: var(--rose);
}

.dirs__note {
  margin-top: 9px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--faint);
}

/* 推荐 */
.recs {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.recs__note {
  margin-top: 12px;
  font-size: 10px;
  line-height: 1.65;
  color: var(--faint);
}

/* 行动 */
.actions {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.actions__row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 9px;
}

.actions__row .btn {
  width: 100%;
  padding: 0 8px;
  font-size: 12px;
  min-height: 44px;
}

.retest {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  margin-top: 20px;
  padding: 12px 13px;
  text-align: left;
  border-radius: 20px;
  background: rgba(255, 253, 249, 0.72);
  border: 1px dashed var(--line-strong);
  transition: background 0.2s ease, transform 0.18s var(--ease);
}

.retest:active {
  transform: scale(0.985);
}

.retest__icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 12px;
  background: var(--honey-soft);
  color: var(--honey-deep);
  flex-shrink: 0;
}

.retest__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.retest__text b {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.retest__text em {
  font-style: normal;
  font-size: 10px;
  color: var(--muted);
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.retest > svg {
  color: var(--faint);
  flex-shrink: 0;
}

.report-disclaimer {
  margin-top: 20px;
}

.report-disclaimer__box {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 11px 12px;
  border-radius: 16px;
  background: rgba(247, 238, 227, 0.7);
  color: var(--ink-3);
}

.report-disclaimer__box svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--ink-3);
}

.report-disclaimer__box p {
  font-size: 10.5px;
  line-height: 1.7;
}

.report-disclaimer__box b {
  color: var(--ink-2);
  font-weight: 600;
}

.report-disclaimer__meta {
  display: block;
  margin-top: 9px;
  text-align: center;
  font-size: 8px;
  letter-spacing: 0.06em;
  color: var(--faint);
}

/* ---------- 分享海报 ---------- */
.poster-wrap {
  padding: 4px 2px 6px;
}

.poster {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 16px 16px 14px;
  border-radius: 24px;
  overflow: hidden;
  background:
    radial-gradient(70% 46% at 100% 0%, #ffe2c8 0%, rgba(255, 226, 200, 0) 64%),
    linear-gradient(162deg, #fffaf1 0%, #fcebdd 54%, #f7d9c6 100%);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 18px 36px -20px rgba(110, 62, 34, 0.45);
}

.poster__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.poster__brand {
  display: flex;
  align-items: center;
  gap: 8px;
}

.poster__brand b {
  display: block;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--ink);
}

.poster__brand em {
  display: block;
  margin-top: 2px;
  font-style: normal;
  font-family: var(--font-num);
  font-size: 6px;
  letter-spacing: 0.2em;
  color: var(--honey-deep);
}

.poster__tag {
  padding: 4px 9px;
  border-radius: 999px;
  border: 1px solid rgba(70, 42, 24, 0.16);
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--ink-2);
}

.poster__hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(70, 42, 24, 0.12);
}

.poster__score-num {
  font-size: 54px;
  font-weight: 700;
  line-height: 0.9;
  color: var(--rose-deep);
}

.poster__score em {
  display: block;
  margin-top: 5px;
  font-style: normal;
  font-size: 9px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.poster__profile {
  text-align: right;
}

.poster__profile b {
  display: block;
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

.poster__profile em {
  display: block;
  margin-top: 2px;
  font-style: normal;
  font-size: 10.5px;
  color: var(--ink-3);
}

.poster__signals {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}

.poster__signal span {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 10.5px;
  font-weight: 500;
  color: var(--ink-2);
}

.poster__signal em {
  font-style: normal;
  font-size: 9px;
  color: var(--muted);
}

.poster__signal i {
  display: block;
  height: 3px;
  margin-top: 4px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.1);
  overflow: hidden;
}

.poster__signal b {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #dd5f6d, #f1ad60);
}

.poster__quote {
  margin-top: 12px;
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.65;
  color: var(--ink-2);
  text-wrap: pretty;
}

.poster__pick {
  margin-top: 10px;
  padding: 9px 11px;
  border-radius: 14px;
  background: rgba(255, 253, 248, 0.78);
  border: 1px solid rgba(70, 42, 24, 0.08);
}

.poster__pick span {
  display: inline-block;
  margin-right: 6px;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--espresso);
  color: #ffe8c4;
  font-size: 8px;
  font-weight: 600;
  vertical-align: 1px;
}

.poster__pick b {
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
}

.poster__pick em {
  display: block;
  margin-top: 3px;
  font-style: normal;
  font-size: 9.5px;
  color: var(--muted);
}

.poster__foot {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  margin-top: 13px;
}

.poster__foot b {
  display: block;
  font-size: 10px;
  font-weight: 600;
  color: var(--ink-2);
  line-height: 1.5;
}

.poster__foot em {
  display: block;
  margin-top: 3px;
  max-width: 200px;
  font-style: normal;
  font-size: 7.5px;
  line-height: 1.5;
  color: var(--faint);
}

.poster__qr {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 2px;
  width: 46px;
  height: 46px;
  padding: 4px;
  border-radius: 9px;
  background: #fffaf2;
  border: 1px solid rgba(70, 42, 24, 0.14);
  flex-shrink: 0;
}

.poster__qr span {
  border-radius: 1.5px;
  background: transparent;
}

.poster__qr span.is-on {
  background: var(--espresso);
}

.share-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 14px;
}

.share-actions .btn {
  min-height: 46px;
  font-size: 13.5px;
}
</style>
