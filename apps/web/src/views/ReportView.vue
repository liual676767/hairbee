<script setup lang="ts">
/**
 * 发质报告（H5 演示态）
 *
 * 本轮改动（按 PAGE_AUDIT.md §3）：
 *  1. 「置信度 92%」加「规则推导」说明 —— mock 下该值来自问卷完整度与照片质量的
 *     规则公式（domain/recommendation.ts:274），不是模型置信度；
 *  2. 拆分子组件（原 1301 行 → 现约 700 行）：
 *       components/report/ReportCoverCard.vue   封面主卡 + 环形评分
 *       components/report/ReportSignals.vue     五项信号
 *       components/report/ReportPoster.vue      分享海报弹层内容
 *  3. 硬编码 hex 收敛到 --hb-* 令牌（除海报内渐变占位与二维码点阵）。
 */
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  ArrowRight,
  Bookmark,
  Check,
  ChevronRight,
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
import DemoBanner from "@/components/DemoBanner.vue";
import ProductCard from "@/components/ProductCard.vue";
import SectionHead from "@/components/SectionHead.vue";
import SheetModal from "@/components/SheetModal.vue";
import ReportCoverCard from "@/components/report/ReportCoverCard.vue";
import ReportSignals from "@/components/report/ReportSignals.vue";
import ReportPoster from "@/components/report/ReportPoster.vue";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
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
    toast("报告已生成，+30 蜜豆已到账（演示数据）", "success", 2600);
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
    // 忽略存储异常
  }
  toast(saved.value ? "已收藏这份报告" : "已取消收藏", "success");
};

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

/**
 * 数据来源说明：优先使用报告自带的 aiMetadata。
 * mock 模式下 generationMethod === 'rule_engine'，此时不能称「AI 模型生成」。
 */
const sourceNote = computed(() => {
  const meta = report.value?.aiMetadata;
  if (!meta) return { isRule: true, text: "本报告由规则引擎推导，未调用视觉模型或大模型" };
  const isRule = meta.generationMethod === "rule_engine";
  return {
    isRule,
    text: isRule
      ? `规则引擎推导 · ${meta.provider} · ${meta.schemaVersion}（未调用视觉模型）`
      : `${meta.model} · ${meta.promptVersion} · ${meta.provider}`,
  };
});

const qualityLabel = computed(() => {
  const q = report.value?.imageQuality;
  if (q === "good") return "照片 + 问卷";
  if (q === "fair") return "照片质量一般 · 问卷为主";
  return "问卷为主";
});

const openProduct = (id: string) => router.push(`/product/${id}`);

const toggleFavorite = async (id: string) => {
  const result = await api.toggleFavorite(id);
  store.favorites = result.favorites;
  toast(result.favorite ? "已收藏商品" : "已取消收藏", "success");
};

const shareText = computed(() => {
  if (!report.value) return "";
  return `我的发小蜜发质报告：${report.value.title}，综合状态 ${report.value.score} 分（规则推导）。`;
});

const nativeShare = async () => {
  const data = { title: "发小蜜 · 我的发质报告", text: shareText.value, url: window.location.href };
  if (navigator.share) {
    try {
      await navigator.share(data);
      return;
    } catch {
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
  toast("演示环境未实现图片导出，可长按海报截图保存", "warn", 2800);
};
</script>

<template>
  <div class="page page--tab report">
    <!-- 演示模式统一标注（只在 mock 适配层出现） -->
    <div class="page-pad report-demo-banner">
      <DemoBanner text="演示模式 · 报告与评分为规则推导的演示数据" />
    </div>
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
        <button
          type="button"
          class="icon-btn"
          :aria-label="saved ? '取消收藏报告' : '收藏报告'"
          :aria-pressed="saved"
          @click="toggleSaved"
        >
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
        <span><Sparkles :size="13" :stroke-width="2" /> 这是一份示例报告（演示数据）</span>
        <button type="button" @click="router.push('/detect/photo')">测测我的 <ChevronRight :size="13" :stroke-width="2" /></button>
      </div>

      <ReportCoverCard :report="report" :quality-label="qualityLabel" :fresh="fresh" />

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
        <p class="source-note">{{ sourceNote.text }}</p>
      </section>

      <ReportSignals :issues="report.issues" />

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
            sub="排序依据：发质匹配 → 成分适配 → 预算；匹配度为规则推导，商品为演示数据，不影响排序。"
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
        <p class="recs__note page-pad">推荐为护理方向参考，不替代医生或药师建议。商品为演示数据集，无购买链接。</p>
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
            <b>{{ sourceNote.isRule ? "规则引擎推导 · 仅供日常护发参考，不构成医疗诊断或治疗建议。" : "AI 辅助生成 · 仅供日常护发参考，不构成医疗诊断或治疗建议。" }}</b>
            若出现明显红斑、破损、渗液、疼痛或突然大量脱发，请及时前往医院皮肤科。
          </p>
        </div>
        <span class="report-disclaimer__meta num">{{ report.aiMetadata.model }} · {{ report.aiMetadata.promptVersion }} · {{ report.id }}</span>
      </footer>
    </template>

    <!-- 分享海报弹层 -->
    <SheetModal v-model="shareOpen" title="分享你的发质报告" sub="保存海报或分享给好友，一起把头皮养好" tall>
      <ReportPoster v-if="report" :report="report" @save="savePoster" @share="nativeShare" />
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
  border-radius: var(--hb-radius-lg);
  background: var(--hb-neutral-soft);
}

.report-loading__line {
  height: 14px;
  margin-top: 18px;
  border-radius: 999px;
  background: var(--hb-neutral-soft);
}

.report-loading__line--short {
  width: 62%;
}

.report-demo {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  padding: 9px 13px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
  font-size: 11.5px;
  color: var(--hb-warning-ink);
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
  color: var(--hb-gold-ink);
}

.report-block {
  margin-top: 22px;
}

.report-block--flush {
  margin-top: 26px;
}

/* 解读 */
.insight {
  padding: 15px 15px 12px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--hb-radius-lg);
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
  color: var(--sage-deep);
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

.source-note {
  margin-top: 8px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--faint);
  text-align: center;
}

/* 成分方向 */
.dirs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.dir {
  padding: 13px 12px;
  border-radius: var(--hb-radius-card);
  border: 1px solid transparent;
  min-width: 0;
}

.dir--yes {
  background: var(--hb-neutral-soft);
  border-color: rgba(57, 143, 113, 0.18);
}

.dir--no {
  background: var(--hb-primary-soft);
  border-color: rgba(239, 98, 125, 0.16);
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
  border-radius: var(--hb-radius-sm);
  flex-shrink: 0;
}

.dir--yes .dir__mark {
  background: var(--hb-success);
  color: var(--hb-bg);
}

.dir--no .dir__mark {
  background: var(--hb-primary);
  color: var(--hb-bg);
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
  background: var(--hb-success);
}

.dir--no li::before {
  background: var(--hb-primary);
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
  border-radius: var(--hb-radius-card);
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
  border-radius: var(--hb-radius-md);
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
  border-radius: var(--hb-radius-card);
  background: var(--hb-neutral-soft);
  color: var(--ink-3);
}

.report-disclaimer__box svg {
  flex-shrink: 0;
  margin-top: 2px;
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
</style>
