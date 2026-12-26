<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from "vue";
import {
  ArrowRight,
  ArrowUpRight,
  ArrowDown,
  Bell,
  CalendarDays,
  FileText,
  FlaskConical,
  GitCompare,
  Heart,
  History,
  MessageCircle,
  Search,
  ShieldCheck,
  UserRound,
  X,
  ChevronLeft,
  ChevronRight,
} from "lucide-vue-next";
import BeeAction from "@/components/atelier/BeeAction.vue";
import BeeMark from "@/components/atelier/BeeMark.vue";
import SilkScene from "@/components/atelier/SilkScene.vue";
import SectionTitle from "@/components/atelier/SectionTitle.vue";
import { constrained } from "@/composables/motion";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { api } from "@/services";
import { isAuthenticated } from "@/services/session";
import { store } from "@/store";
import { analyzeHair } from "@/domain/recommendation";
import { defaultAnswers } from "@/data/questionnaire";
import { toast } from "@/composables/useToast";
import type { HomeOverview } from "@/types";
const mock = api.mode === "mock";
const sample = analyzeHair(defaultAnswers, {
  id: "sample",
  photoQuality: "questionnaire_only",
});
const data = ref<HomeOverview>();
// Only completed local analyses have a three-digit suffix. The legacy fixtures use 01/21/41/66.
const latest = computed(() =>
  mock
    ? store.reports.find((r) => /^FXM-\d{8}-\d{3}$/.test(r.id))
    : data.value?.latestReport,
);
const picks = computed(() =>
  mock
    ? (latest.value ?? sample).recommendations
    : (data.value?.recommendations ?? []),
);
const index = ref(0);
const pick = computed(() => picks.value[index.value]);
const pending = ref(false);
async function favorite() {
  if (!pick.value || pending.value) return;
  pending.value = true;
  try {
    const result = await api.toggleFavorite(pick.value.product.id);
    store.favorites = result.favorites;
    toast(result.favorite ? "已加入收藏" : "已取消收藏", "success");
  } catch {
    toast("暂时无法更新收藏", "warn");
  } finally {
    pending.value = false;
  }
}
const steps = [
  ["照片采集", "拍下自然光下的发缝，或跳过照片。演示版只提供本机预览。"],
  ["问卷分析", "回答 8 个日常洗护问题，记录出油速度、头皮感受和烫染习惯。"],
  ["知识检索", "演示版用内置规则关联洗护成分，不进行在线知识库检索。"],
  ["商品匹配", "结合问卷中的洗护需求与产品成分，列出匹配理由。"],
  ["报告生成", "汇总头皮与发丝特征，给出日常养护建议，方便下次复测时对照。"],
];
const tools = [
  {
    name: "成分速查",
    icon: FlaskConical,
    to: "/ingredients",
    note: "查作用与注意事项",
  },
  {
    name: "AI 顾问",
    icon: MessageCircle,
    to: "/advisor",
    note: mock ? "规则对话演示" : "咨询洗护问题",
  },
  { name: "产品对比", icon: GitCompare, to: "", note: "暂未开放" },
  {
    name: "养护计划",
    icon: CalendarDays,
    to: "/checkin",
    note: "查看任务与打卡",
  },
  {
    name: "历史报告",
    icon: History,
    to: "/history",
    note: mock ? "含预置演示记录" : "回顾历次检测",
  },
];
const step = ref(0);
const root = ref<HTMLElement>();
const modal = ref<HTMLDialogElement>();
const notices = ref(false),
  read = ref(false);
function show(letter = false) {
  notices.value = letter;
  modal.value?.showModal();
}
const reduce = matchMedia("(prefers-reduced-motion: reduce)");
function scrollToSection(id: string) {
  document
    .getElementById(id)
    ?.scrollIntoView({ behavior: reduce.matches || constrained ? "instant" : "smooth" });
}
let cleanup: (() => void) | undefined;
onMounted(() => {
  if (!mock && isAuthenticated())
    api
      .getHomeOverview()
      .then((v) => (data.value = v))
      .catch(() => toast("首页推荐暂不可用", "warn"));
  if (!root.value || constrained || reduce.matches) return;
  gsap.registerPlugin(ScrollTrigger);
  const scene = gsap.context(
    () => {
      gsap.from(".intro > *", {
        opacity: 0,
        y: 14,
        stagger: 0.07,
        duration: 0.62,
        ease: "power3.out",
        clearProps: "transform,opacity",
      });
      root.value
        ?.querySelectorAll(".reveal")
        .forEach((el) =>
          gsap.from(el, {
            y: 26,
            opacity: 0.55,
            duration: 0.75,
            ease: "power2.out",
            clearProps: "transform,opacity",
            scrollTrigger: { trigger: el, start: "top 96%", once: true },
          }),
        );
    },
    root.value,
  );
  const visibility = () => {
    for (const tween of gsap.getTweensOf(root.value!.querySelectorAll(".intro > *, .reveal"))) {
      if (document.hidden && tween.isActive()) paused.add(tween.pause());
      else if (!document.hidden && paused.delete(tween)) tween.resume();
    }
  };
  const paused = new Set<gsap.core.Tween>();
  document.addEventListener("visibilitychange", visibility);
  const dispose = () => {
    reduce.removeEventListener("change", dispose);
    document.removeEventListener("visibilitychange", visibility);
    paused.clear();
    scene.revert();
  };
  reduce.addEventListener("change", dispose);
  cleanup = dispose;
});
onBeforeUnmount(() => cleanup?.());
</script>
<template>
  <main class="atelier bee-home" ref="root">
    <header class="mast">
      <button class="word" @click="scrollToSection('top')">
        <BeeMark />HairBee<span>发小蜜</span>
      </button>
      <nav aria-label="主导航">
        <button aria-current="page" class="current" @click="scrollToSection('top')">首页</button>
        <button @click="scrollToSection('method')">AI 发质检测</button>
        <RouterLink to="/products">洗护推荐</RouterLink>
        <RouterLink to="/checkin">养护打卡</RouterLink>
        <button @click="scrollToSection('tools')">洗护工具</button>
        <RouterLink :to="latest ? '/report' : '/history'">我的报告</RouterLink>
      </nav>
      <div class="utilities">
        <RouterLink to="/ingredients" aria-label="搜索成分"
          ><Search
        /></RouterLink>
        <button
          aria-label="小蜜来信"
          :class="{ unread: !read }"
          @click="show(true)"
        >
          <Bell />
        </button>
        <RouterLink to="/profile" aria-label="个人中心"
          ><UserRound
        /></RouterLink>
      </div>
    </header>
    <section class="cover" id="top">
      <SilkScene />
      <div class="intro">
        <div class="signature">AI 私人洗护顾问</div>
        <h1>读懂每一根发丝<span>。</span></h1>
        <p>让每一次洗护，都更适合你。</p>
        <div class="actions">
          <BeeAction to="/detect/photo">开始发质检测</BeeAction>
          <BeeAction secondary @click="show()"
            ><FileText :size="16" />体验示例报告</BeeAction
          >
        </div>
        <RouterLink v-if="latest" class="returning" to="/history"
          >最近{{ mock ? "问卷" : "检测" }} · {{ latest.title }}
          <ArrowUpRight :size="16"
        /></RouterLink>
        <button v-if="mock" class="mode" @click="scrollToSection('privacy')">
          <ShieldCheck :size="16" />演示模式 · 问卷规则分析，照片不上传
        </button>
      </div>
      <button class="explore" @click="scrollToSection('method')">
        <ArrowDown :size="16" />向下探索
      </button>
    </section>
    <section id="method" class="spread reveal">
      <button
        class="photo micro"
        aria-label="查看下一个分析步骤"
        @click="step = (step + 1) % 5"
      >
        <img
          loading="lazy"
          src="@/assets/micro.webp"
          alt="发丝表面毛鳞片微观示意"
          :style="{
            transform: 'scale(' + (1 + step * 0.09) + ')',
            transformOrigin: 22 + step * 14 + '% center',
          }"
        />
        <span :style="{ left: 21 + step * 14 + '%', top: 69 - step * 10 + '%' }"
          >0{{ step + 1 }}</span
        >
        <small>微观示意图 · 点击切换步骤</small>
      </button>
      <div>
        <SectionTitle label="AI 检测流程 · 功能示意">从发根到发梢</SectionTitle>
        <div class="steps">
          <button
            v-for="([title, desc], n) in steps"
            :key="title"
            :aria-expanded="n === step"
            @click="step = n"
          >
            <i>0{{ n + 1 }}</i
            >{{ title }}<ArrowRight :size="18" />
            <span v-show="n === step">{{ desc }}</span>
          </button>
        </div>
      </div>
    </section>
    <section id="selection" class="spread reveal">
      <div>
        <SectionTitle
          :label="
            mock
              ? latest
                ? '根据最近问卷 · 演示商品'
                : '示例发质匹配 · 演示商品'
              : '洗护推荐'
          "
          >适合你的洗护方案</SectionTitle
        >
        <template v-if="pick">
          <div class="choice" aria-live="polite">
            <h3>{{ pick.product.name }}</h3>
            <p>{{ pick.reasons[0] || pick.product.descriptor }}</p>
            <p>
              主要成分　{{
                pick.product.ingredients
                  .slice(0, 3)
                  .map((i) => i.name)
                  .join("、")
              }}
            </p>
            <b>¥ {{ pick.product.price }}</b
            >　/　{{ pick.product.capacity }}
          </div>
          <div class="controls">
            <RouterLink class="line-link" :to="'/product/' + pick.product.id"
              >查看详情 <ArrowUpRight :size="17"
            /></RouterLink>
            <button
              aria-label="切换收藏"
              :aria-pressed="store.favorites.includes(pick.product.id)"
              @click="favorite"
            >
              <Heart
                :fill="
                  store.favorites.includes(pick.product.id)
                    ? 'currentColor'
                    : 'none'
                "
              />
            </button>
            <button
              aria-label="上一款"
              @click="index = (index + picks.length - 1) % picks.length"
            >
              <ChevronLeft />
            </button>
            {{ index + 1 }} / {{ picks.length }}
            <button
              aria-label="下一款"
              @click="index = (index + 1) % picks.length"
            >
              <ChevronRight />
            </button>
          </div>
        </template>
        <p v-else class="choice">登录并完成检测后，在这里查看匹配结果。</p>
        <RouterLink class="line-link" to="/products"
          >全部洗护产品 <ArrowRight :size="17"
        /></RouterLink>
      </div>
      <figure class="photo still">
        <img
          loading="lazy"
          src="@/assets/ritual.webp"
          alt="洗发露、发膜和精华的品牌概念静物图"
        /><small>包装概念图 · 非商品实拍</small>
      </figure>
    </section>
    <section id="tools" class="reveal">
      <SectionTitle label="洗护工具">日常洗护，从这里开始</SectionTitle>
      <div class="toolset">
        <component
          v-for="t in tools"
          :key="t.name"
          :is="t.to ? 'router-link' : 'div'"
          :to="t.to"
          :aria-disabled="!t.to"
        >
          <component :is="t.icon" :size="29" :stroke-width="1.4" />
          <h3>{{ t.name }}</h3>
          <p>{{ t.note }}</p>
          <ArrowUpRight v-if="t.to" :size="16" />
        </component>
      </div>
    </section>
    <footer id="privacy">
      <div class="word"><BeeMark />HairBee<span>发小蜜</span></div>
      <div>
        <h3>你的洗护数据，由你掌握</h3>
        <p v-if="mock">
          当前为演示模式。问卷用于生成本地规则报告和商品建议，不进行真实 AI
          识别。照片仅在本页内存中预览，刷新后清除。报告、收藏和打卡记录保存在此浏览器，含预置样例。可在个人中心「关于与设置」中重置演示数据。
        </p>
        <p v-else>
          问卷用于生成报告与商品建议。选择照片并同意分析后，照片会上传至服务端。可跳过照片，仅填写问卷。请在个人中心查看隐私与授权选项。
        </p>
        <p>洗护建议仅供日常参考，不构成医疗诊断。</p>
        <RouterLink class="line-link" to="/profile"
          >个人中心与数据管理 <ArrowUpRight :size="16"
        /></RouterLink>
      </div>
    </footer>
    <dialog
      ref="modal"
      aria-labelledby="dialog-title"
      @click.self="modal?.close()"
    >
      <article>
        <button class="close" aria-label="关闭" @click="modal?.close()">
          <X />
        </button>
        <h2 id="dialog-title">{{ notices ? "小蜜来信" : "示例报告" }}</h2>
        <template v-if="notices"
          ><h3>第一次体验发质检测？</h3>
          <p>
            没有合适的照片也可以开始。选择「跳过照片，仅做问卷」，按最近的洗护习惯作答即可。
          </p>
          <BeeAction
            @click="
              read = true;
              modal?.close();
            "
            >全部已读</BeeAction
          >
        </template>
        <template v-else>
          <p>虚构问卷 · 规则演示，不写入你的历史</p>
          <h3>{{ sample.title }}</h3>
          <p>{{ sample.summary }}</p>
          <div v-for="issue in sample.issues" :key="issue.key" class="signal">
            {{ issue.label }}<span>{{ issue.level }}</span>
          </div>
          <p>
            洗护成分建议　{{ sample.ingredientGoals.slice(0, 3).join("、") }}
          </p>
          <BeeAction to="/detect/photo">开始发质检测</BeeAction>
        </template>
      </article>
    </dialog>
  </main>
</template>
<style scoped src="../styles/home.css"></style>
