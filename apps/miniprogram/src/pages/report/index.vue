<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import ProductCard from "@/components/ProductCard.vue";
import ScoreRing from "@/components/ScoreRing.vue";
import PageGate from "@/components/PageGate.vue";
import SectionHead from "@/components/SectionHead.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api, isRemoteMode } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import { useRemoteAuthWatch } from "@/composables/useRemoteAuthWatch";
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
  savedIds.value = JSON.parse(uni.getStorageSync("fxm:savedReports") ?? "[]");
} catch {
  savedIds.value = [];
}

const loadError = ref("");

const load = async () => {
  loading.value = true;
  loadError.value = "";
  // 历史列表点击时带 ?id=，remote 模式下按该 id 读取真实报告
  const requestedId = route.query.id ? String(route.query.id) : "";
  try {
    let result;
    try {
      result = await api.getReport(requestedId || undefined);
    } catch (err) {
      // 指定的报告读不到（例如被清理）时退回最近一次报告，避免整页空白
      if (!requestedId) throw err;
      result = await api.getReport();
    }
    report.value = result.report;
    isDemo.value = result.isDemo;
    if (fresh.value) {
      // 蜜豆到账是 mock 演示口径；remote 模式的积分由服务端结算，不在前端编造
      toast(isRemoteMode ? "报告已生成" : "报告已生成，+30 蜜豆已到账", "success", 2600);
    }
  } catch (err) {
    report.value = null;
    loadError.value = err instanceof Error ? err.message : "报告加载失败";
  } finally {
    loading.value = false;
  }
};

onMounted(load);
useRemoteAuthWatch(load);

const saved = computed(() => (report.value ? savedIds.value.includes(report.value.id) : false));

const toggleSaved = () => {
  if (!report.value) return;
  const id = report.value.id;
  savedIds.value = savedIds.value.includes(id) ? savedIds.value.filter((item) => item !== id) : [...savedIds.value, id];
  try {
    uni.setStorageSync("fxm:savedReports", JSON.stringify(savedIds.value));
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
  try {
    const result = await api.toggleFavorite(id);
    store.favorites = result.favorites;
    toast(result.favorite ? "已收藏商品" : "已取消收藏", "success");
  } catch (err) {
    toast(err instanceof Error ? err.message : "收藏失败，请稍后再试", "warn");
  }
};

const shareText = computed(() => {
  if (!report.value) return "";
  return `我的发小蜜发质报告：${report.value.title}，综合状态 ${report.value.score} 分。`;
});

const nativeShare = async () => {
  try {
    await uni.setClipboardData({ data: `${shareText.value} ${"发小蜜 HairBee 演示版"}` });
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
  <view class="page page--tab report">
    <!-- 顶栏 -->
    <view class="report-top">
      <view class="brand-lockup">
        <BeeAvatar :size="34" ring />
        <view>
          <text class="report-top__title">发质报告</text>
          <text class="brand-lockup__latin">HAIR DIAGNOSIS REPORT</text>
        </view>
      </view>
      <view class="report-top__actions">
        <view class="icon-btn" @tap="toggleSaved">
          <HbIcon name="bookmark" :size="17" :filled="saved " :class="{ 'is-saved': saved }"  />
        </view>
        <view class="icon-btn" @tap="shareOpen = true">
          <HbIcon name="share2" :size="17"   />
        </view>
      </view>
    </view>

    <view v-if="loading" class="report-loading page-pad">
      <view class="report-loading__hero"></view>
      <view class="report-loading__line"></view>
      <view class="report-loading__line report-loading__line--short"></view>
    </view>

    <view v-else-if="loadError" class="gate-slot">
      <PageGate
        tone="error"
        title="还没有可以查看的报告"
        :text="loadError"
        action-text="去测一次发质"
        @action="router.push('/detect/photo')"
      />
    </view>

    <template v-else-if="report">
      <view v-if="isDemo" class="report-demo page-pad">
        <text><HbIcon name="sparkles" :size="13"   /> 这是一份示例报告</text>
        <view @tap="router.push('/detect/photo')">测测我的 <HbIcon name="chevron-right" :size="13"   /></view>
      </view>

      <!-- 报告主卡 -->
      <view class="page-pad report-hero">
        <view class="hero-card">
          <image class="hero-card__comb" src="/static/icons/decor-comb-white.png" mode="aspectFit" />
          <view class="hero-card__top">
            <view class="hero-card__headline">
              <text class="eyebrow eyebrow--light">{{ shortDate }} · 发质诊断</text>
              <view class="hero-card__title display">
                {{ report.profile.shortName }}<br />
                <text>兼顾{{ report.secondaryProfile.shortName }}</text>
              </view>
            </view>
            <ScoreRing :score="report.score" :size="110" :stroke="8" tone="cream" :track="'rgba(255,255,255,0.2)'" :duration="1100">
              <template #default="{ display }">
                <text class="hero-card__score num">{{ display }}</text>
                <text class="hero-card__score-label">综合状态</text>
              </template>
            </ScoreRing>
          </view>

          <view class="hero-card__desc">{{ report.profile.description }}</view>

          <view class="hero-card__meta">
            <text><HbIcon name="badge-check" :size="13"   /> 置信度 {{ report.confidence }}%</text>
            <text><HbIcon name="camera" :size="13"   /> {{ qualityLabel }}</text>
          </view>
          <view v-if="fresh" class="hero-card__fresh"><text></text> 刚刚生成 · 已存入历史报告</view>
        </view>
      </view>

      <!-- 小蜜解读 -->
      <view class="page-pad report-block">
        <view class="insight">
          <view class="insight__avatar">
            <BeeAvatar :size="46" ring />
            <text>小蜜解读</text>
          </view>
          <view>{{ report.summary }}</view>
          <view class="insight__foot">
            <text><HbIcon name="leaf" :size="13"   /> 先调整一个变量，观察 7–14 天</text>
            <view @tap="router.push('/advisor')">继续问小蜜 <HbIcon name="arrow-right" :size="13"   /></view>
          </view>
        </view>
      </view>

      <!-- 五项信号 -->
      <view class="page-pad report-block">
        <SectionHead
          eyebrow="Five Signals"
          title="头皮的五个信号"
          :sub="topIssue ? `当前最值得留意的是「${topIssue.label} · ${topIssue.level}」` : ''"
        />
        <view class="signals">
          <view
            v-for="issue in report.issues"
            :key="issue.key"
            class="signal"
            :class="{ 'is-top': issue.key === topIssue?.key }"
          >
            <view class="signal__row">
              <view class="signal__name">
                <text>{{ issue.label }}</text>
                <text class="signal__level" :class="`signal__level--${issueTone(issue.score)}`">{{ issue.level }}</text>
                <text v-if="issue.key === topIssue?.key">重点留意</text>
              </view>
              <text class="signal__score num">{{ issue.score }}</text>
            </view>
            <view class="signal__bar">
              <text :style="{ width: `${Math.max(8, issue.score)}%` }"></text>
            </view>
            <view v-if="issue.key === topIssue?.key" class="signal__summary">{{ issue.summary }}</view>
          </view>
        </view>
      </view>

      <!-- 成分方向 -->
      <view class="page-pad report-block">
        <SectionHead eyebrow="Ingredients" title="成分方向：宜与忌" sub="不是越多越好，先选对方向，再谈浓度。" />
        <view class="dirs">
          <view class="dir dir--yes">
            <view class="dir__head">
              <text class="dir__mark"><HbIcon name="check" :size="14"   /></text>
              <view><text>建议靠近</text><text>优先考虑的成分</text></view>
            </view>
            <view>
              <view v-for="item in report.ingredientGoals" :key="item">{{ item }}</view>
            </view>
          </view>
          <view class="dir dir--no">
            <view class="dir__head">
              <text class="dir__mark"><HbIcon name="x" :size="14"   /></text>
              <view><text>尽量避开</text><text>近期减少接触</text></view>
            </view>
            <view>
              <view v-for="item in report.avoidIngredients" :key="item">{{ item }}</view>
            </view>
          </view>
        </view>
        <view class="dirs__note">功效成分需要周期使用；若头皮有破损、明显红肿或渗液，请先就医。</view>
      </view>

      <!-- 小蜜优选 -->
      <view class="report-block report-block--flush">
        <view class="page-pad">
          <SectionHead
            eyebrow="Top 3 for you"
            title="按匹配度，只推三款"
            sub="排序依据：发质匹配 → 成分适配 → 预算；合作推广不影响排序。"
          />
        </view>
        <view class="page-pad recs">
          <ProductCard
            v-for="(item, index) in recommendations"
            :key="item.product.id"
            :item="item"
            :rank="index + 1"
            @open="openProduct"
            @toggle-favorite="toggleFavorite"
          />
        </view>
        <view class="recs__note page-pad">
          推荐为护理方向参考，不替代医生或药师建议。购买前请确认产品资质与个人过敏史。
        </view>
      </view>

      <!-- 行动区 -->
      <view class="page-pad report-block">
        <view class="actions">
          <view class="btn btn--primary btn--block" @tap="router.push('/advisor')">
            <HbIcon name="message-circle" :size="17"   />
            问小蜜：接下来怎么用？
          </view>
          <view class="actions__row">
            <view class="btn btn--ghost btn--sm" @tap="shareOpen = true">
              <HbIcon name="share2" :size="15"   />
              生成分享海报
            </view>
            <view class="btn btn--ghost btn--sm" @tap="router.push('/history')">
              <HbIcon name="trending-up" :size="15"   />
              看历史趋势
            </view>
          </view>
        </view>
      </view>

      <!-- 复测提示 -->
      <view class="page-pad">
        <view class="retest" @tap="router.push('/detect/photo')">
          <text class="retest__icon"><HbIcon name="refresh-cw" :size="17"   /></text>
          <text class="retest__text">
            <text>3–4 周后复测，看看变化</text>
            <text>同样的光线与角度，趋势对比会更有意义</text>
          </text>
          <HbIcon name="chevron-right" :size="17"   />
        </view>
      </view>

      <!-- 免责声明 -->
      <view class="report-disclaimer page-pad">
        <view class="report-disclaimer__box">
          <HbIcon name="shield-check" :size="15"   />
          <view>
            <text>AI 辅助生成 · 仅供日常护发参考，不构成医疗诊断或治疗建议。</text>
            若出现明显红斑、破损、渗液、疼痛或突然大量脱发，请及时前往医院皮肤科。
          </view>
        </view>
        <text class="report-disclaimer__meta num">{{ report.aiMetadata.model }} · {{ report.aiMetadata.promptVersion }} · {{ report.id }}</text>
      </view>
    </template>

    <!-- 分享海报弹层 -->
    <SheetModal v-model="shareOpen" title="分享你的发质报告" sub="保存海报或分享给好友，一起把头皮养好" tall>
      <template v-if="report">
        <view class="poster-wrap">
          <view class="poster">
            <view class="poster__head">
              <view class="poster__brand">
                <BeeAvatar :size="34" ring />
                <view><text>发小蜜</text><text>FA XIAO MI · HAIR ATELIER</text></view>
              </view>
              <text class="poster__tag">发质报告</text>
            </view>
            <view class="poster__hero">
              <view class="poster__score">
                <text class="poster__score-num num">{{ report.score }}</text>
                <text>/ 100 综合状态</text>
              </view>
              <view class="poster__profile">
                <text>{{ report.profile.shortName }}</text>
                <text>兼顾{{ report.secondaryProfile.shortName }}</text>
              </view>
            </view>
            <view class="poster__signals">
              <view v-for="issue in report.issues.slice(0, 3)" :key="issue.key" class="poster__signal">
                <text>{{ issue.label }} <text>{{ issue.level }}</text></text>
                <text><text :style="{ width: `${issue.score}%` }"></text></text>
              </view>
            </view>
            <view class="poster__quote">“{{ report.summary.split("。")[0] }}。”</view>
            <view class="poster__pick">
              <text>小蜜首选</text>
              <text>{{ report.recommendations[0]?.product.name }}</text>
              <text>匹配度 {{ report.recommendations[0]?.fitScore }}% · ¥{{ report.recommendations[0]?.product.price }}</text>
            </view>
            <view class="poster__foot">
              <view>
                <text>长按识别，测测你的发质</text>
                <text>AI 辅助生成 · 仅供日常护理参考，不构成医疗诊断</text>
              </view>
              <view class="poster__qr">
                <text v-for="n in 25" :key="n" :class="{ 'is-on': [1, 2, 4, 5, 7, 8, 9, 11, 13, 15, 17, 18, 19, 21, 22, 24, 25].includes(n) }"></text>
              </view>
            </view>
          </view>
        </view>
        <view class="share-actions">
          <view class="btn btn--primary btn--block" @tap="savePoster">
            <HbIcon name="download" :size="16"   />
            保存海报
          </view>
          <view class="btn btn--ghost btn--block" @tap="nativeShare">
            <HbIcon name="share2" :size="16"   />
            分享给好友
          </view>
        </view>
      </template>
    </SheetModal>
  </view>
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
  font-size: 30px;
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

}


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

