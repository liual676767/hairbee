<script setup lang="ts">
import { ref, onMounted, computed, onBeforeUnmount } from "vue";
import { useRoute } from "vue-router";
import { Bookmark, Share2, Heart } from "lucide-vue-next";
import BeeMark from "@/components/atelier/BeeMark.vue";
import SectionTitle from "@/components/atelier/SectionTitle.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SheetModal from "@/components/SheetModal.vue";
import ReportCoverCard from "@/components/report/ReportCoverCard.vue";
import ReportPoster from "@/components/report/ReportPoster.vue";
import ReportSignals from "@/components/report/ReportSignals.vue";
import {
  answer,
  fixture,
  local,
  known,
  lead,
  steps,
  still,
  source,
} from "@/components/report/report";
import "@/components/report/journal.css";
import { api } from "@/services";
import { store } from "@/store";
import { toast } from "@/composables/useToast";
import type { AnalysisReport } from "@/types";

// Trigger motion on entry without hiding content from slow devices or screenshots.
const observer =
  !still && "IntersectionObserver" in window
    ? new IntersectionObserver((entries) => {
        for (const e of entries)
          if (e.isIntersecting) {
            e.target.classList.add("rise");
            observer?.unobserve(e.target);
          }
      })
    : undefined;
const vReveal = {
  mounted(el: HTMLElement) {
    observer?.observe(el);
  },
};
onBeforeUnmount(() => observer?.disconnect());
const route = useRoute();
const report = ref<AnalysisReport>(),
  error = ref(""),
  sample = ref(false),
  share = ref(false),
  saved = ref(false);
import { getStoredUser } from "@/services/session";
const savedKey = local ? "fxm:savedReports" : "fxm:savedReports:" + (getStoredUser()?.id || "guest");
function ids(): string[] {
  const stored = JSON.parse(localStorage.getItem(savedKey) || "[]");
  return Array.isArray(stored) ? stored : [];
}
async function load() {
  error.value = "";
  try {
    const id = typeof route.query.id === "string" ? route.query.id : undefined;
    const result = await api.getReport(id);
    if (id && result.report.id !== id) {
      error.value = "这份报告已不可用，请从历史中重新选择。";
      return;
    }
    report.value = {
      ...result.report,
      recommendations: result.report.recommendations.filter(
        (x) => x.product.id && x.product.name !== "未命名商品",
      ),
    };
    sample.value = result.isDemo || fixture(result.report.id);
    try {
      saved.value = ids().includes(result.report.id);
    } catch {}

  } catch (e) {
    error.value =
      (e as { status?: number })?.status === 404
        ? "暂无报告，完成检测后再来查看。"
        : "暂时无法读取报告，请检查登录状态或重试。";
  }
}
onMounted(load);
function save() {
  if (!report.value) return;
  const id = report.value.id;
  try {
    const current = ids();
    const next = current.includes(id)
      ? current.filter((x) => x !== id)
      : [...current, id];
    localStorage.setItem(savedKey, JSON.stringify(next));
    saved.value = next.includes(id);
    toast(saved.value ? "已在此浏览器收藏" : "已取消收藏", "success");
  } catch {
    toast("无法写入本地收藏", "warn");
  }
}
async function favorite(id: string) {
  try {
    const result = await api.toggleFavorite(id);
    store.favorites = result.favorites;
    toast(result.favorite ? "已收藏商品" : "已取消收藏", "success");
  } catch {
    toast("操作失败，请稍后重试", "warn");
  }
}
const today = computed(() => report.value && lead(report.value));
</script>
<template>
  <main class="journal" :class="{ still }">
    <header>
      <RouterLink to="/home" class="link brand"
        ><BeeMark width="36" />HairBee</RouterLink
      >
      <div class="links" v-if="report">
        <button class="link" :aria-pressed="saved" @click="save">
          <Bookmark :size="17" :fill="saved ? 'currentColor' : 'none'" />{{
            saved ? "已收藏" : "收藏"
          }}
        </button>
        <button class="link" @click="share = true">
          <Share2 :size="17" />保存与分享
        </button>
      </div>
    </header>
    <template v-if="report">
      <p role="status" class="cap" v-if="!sample && route.query.fresh === '1'">已生成本次洗护报告</p>
      <ReportCoverCard :report="report" :sample="sample" />
      <ReportSignals :report="report" />
      <section v-reveal>
        <SectionTitle label="02　/　DAILY RITUAL">今日洗护建议</SectionTitle>
        <div class="plan pair">
          <div>
            <h3>
              {{ known(report) ? report.profile.shortName : "日常基础护理" }}
            </h3>
            <p>
              {{
                today && today.rank >= 0
                  ? today.care + "。"
                  : "先记录洗后感受，再调整习惯。"
              }}
            </p>
            <small>日常建议 · 每次只调整一个习惯</small>
            <h4>推荐洗护步骤</h4>
            <ol>
              <li v-for="step in steps" :key="step" class="line">{{ step }}</li>
            </ol>
          </div>
          <div class="note">
            <small>{{ source(report) }}</small>
            <h4>值得关注的成分</h4>
            <p>{{ report.ingredientGoals.join("、") || "暂无成分建议" }}</p>
            <h4>个人避用参考</h4>
            <p>
              {{
                report.avoidIngredients.join("、") || "暂无记录"
              }}。仅为护理建议，不能确定个人过敏原。
            </p>
            <h4>单瓶预算</h4>
            <p>
              {{
                answer(report, "budget")
                  ? "问卷偏好 · " + answer(report, "budget")
                  : "未提供预算"
              }}。优先选小规格试用，再决定是否回购。
            </p>
            <h4>建议复测时间</h4>
            <p>3–4 周后，尽量保持相同光线、角度和洗后间隔。</p>
          </div>
        </div>
      </section>
      <section v-reveal>
        <SectionTitle label="03　/　SELECTION">洗护选品</SectionTitle>
        <small
          >{{ local ? "演示商品 · 依问卷规则排序" : "云端报告推荐"
          }}{{ !report.recommendations.length ? " · 暂无结果" : "" }}</small
        >
        <div
          v-for="{ product } in report.recommendations"
          :key="product.id"
          class="line pick"
        >
          <RouterLink :to="'/product/' + encodeURIComponent(product.id)"
            ><div class="visual">
              <ProductVisual :product="product" variant="mini" />
            </div>
            <span
              ><small>{{ product.brand }}</small
              ><br />{{ product.name }} ↗</span
            ></RouterLink
          >
          <button
            class="link"
            :aria-label="'收藏' + product.name"
            :aria-pressed="store.favorites.includes(product.id)"
            @click="favorite(product.id)"
          >
            <Heart
              :size="21"
              :fill="
                store.favorites.includes(product.id) ? 'currentColor' : 'none'
              "
            />
          </button>
        </div>
        <div class="links">
          <RouterLink class="link" to="/products">全部商品 ↗</RouterLink
          ><RouterLink class="link" to="/advisor">问小蜜 ↗</RouterLink
          ><button class="link" @click="share = true">导出报告 ↗</button>
        </div>
        <small>仅供日常洗护参考，不能作为医疗诊断。</small>
      </section>
      <SheetModal v-model="share" title="保存与分享" tall
        ><ReportPoster v-if="share" :report="report" :sample="sample"
      /></SheetModal>
    </template>
    <div v-else role="status">
      {{ error || "正在读取报告…" }}
      <div class="links" v-if="error">
        <button class="link" @click="load">重试</button
        ><RouterLink class="link" to="/detect/photo">开始检测</RouterLink
        ><RouterLink class="link" to="/history">历史报告</RouterLink>
      </div>
    </div>
  </main>
</template>
<style scoped>
.journal .brand {
  font: 22px Georgia;
  color: var(--bee-ink);
}
.plan {
  margin: 28px 0;
}
.plan h4 {
  margin-top: 16px;
}
ol {
  margin: 18px 0 0;
  padding-left: 22px;
  list-style: decimal-leading-zero;
}
li::marker {
  color: var(--bee-bronze);
  font: 16px Georgia;
}
.pick,
.pick a {
  display: flex;
  align-items: center;
  gap: 18px;
}
.pick a {
  flex: 1;
}
.pick button {
  width: 44px;
  justify-content: center;
}
.visual {
  width: 72px;
  height: 84px;
  flex: none;
}
</style>
