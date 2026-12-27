/**
 * 本地 Mock 适配层 —— 仅用于未接入真实服务端的演示与前端联调。
 * 通过 VITE_API_MODE=mock 启用；所有业务组件只依赖 ApiClient 接口，
 * 切换到 remote 时无需改动任何页面组件。
 */
import { advisorSuggestions, buildAdvisorReply } from "@/domain/advisor";
import { analyzeHair, dateKey, rankProducts, toReportListItem } from "@/domain/recommendation";
import { defaultAnswers, diagnosisQuestions, hairProfiles } from "@/data/questionnaire";
import { productMap, products } from "@/data/products";
import { ingredients } from "@/data/ingredients";
import {
  addAnalysisReport,
  careTasks,
  claimCoupon as claimCouponStore,
  computeCheckinStatus,
  doCheckIn,
  getActiveReport,
  maskPhone,
  persist,
  store,
  toggleCareTask as toggleCareTaskStore,
  toggleFavorite as toggleFavoriteStore,
  updatePhone as updatePhoneStore,
} from "@/store";
import type { AnalysisReport, ChatMessage, CheckinStatus, Product, ProductWithFit, Recommendation } from "@/types";
import { ApiError, type ApiClient } from "./types";

const MOCK_FLAG = true;
const delay = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

const activeReport = (): AnalysisReport => {
  const report = getActiveReport();
  if (report) return report;
  return analyzeHair(defaultAnswers, { id: "sample", photoQuality: "questionnaire_only" });
};

const toProductWithFit = (item: Recommendation): ProductWithFit => ({
  product: item.product,
  fitScore: item.fitScore,
  reasons: item.reasons,
  matchedIngredients: item.matchedIngredients,
  favorite: store.favorites.includes(item.product.id),
});

const buildIntro = (report: AnalysisReport): ChatMessage => ({
  id: "m-intro",
  role: "assistant",
  createdAt: new Date().toISOString(),
  text: !getActiveReport() ? "你好，我是小蜜。先完成问卷可查看个人建议。" : `嗨，我是小蜜。\n我看过你最新的报告：「${report.title}」，综合状态 ${report.score} 分。今天想从哪聊起？`,
  productIds: [],
  ingredientIds: [],
  chips: advisorSuggestions,
});

const matchProductQuery = (product: Product, query: string): boolean => {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  const tagNames = product.tags.flatMap((tag) => [hairProfiles[tag].name, hairProfiles[tag].shortName]);
  const haystack = [
    product.name,
    product.shortName,
    product.brand,
    product.brandEn,
    product.descriptor,
    product.series,
    ...product.ingredients.map((item) => item.name),
    ...tagNames,
  ]
    .join(" ")
    .toLowerCase();
  return q.split(/\s+/).every((word) => haystack.includes(word));
};

export const mockAdapter: ApiClient = {
  mode: "mock",

  async getHomeOverview() {
    const report = activeReport();
    const latest = store.reports[0] ?? null;
    return {
      user: { ...store.user },
      latestReport: latest,
      checkin: computeCheckinStatus(store.checkins),
      beans: store.beans,
      couponCount: store.coupons.filter((item) => !item.used).length,
      favoriteCount: store.favorites.length,
      reportCount: store.reports.length,
      recommendations: report.recommendations,
    };
  },

  async getQuestionnaire() {
    return { questions: diagnosisQuestions.map((item) => ({ ...item, options: item.options.map((opt) => ({ ...opt })) })) };
  },

  async listProducts(query = {}) {
    const report = activeReport();
    const ranked = rankProducts(report.input);
    const category = query.category && query.category !== "all" ? query.category : "";
    let items = ranked.map(toProductWithFit).filter((item) => {
      const inCategory = !category || item.product.tags.includes(category as Product["tags"][number]);
      return inCategory && matchProductQuery(item.product, query.q ?? "");
    });
    if (query.sort === "price-asc") {
      items = [...items].sort((a, b) => a.product.price - b.product.price);
    } else if (query.sort === "price-desc") {
      items = [...items].sort((a, b) => b.product.price - a.product.price);
    }
    return { items, total: items.length };
  },

  async getProduct(id: string) {
    const product = productMap[id];
    if (!product) throw new ApiError(404, "PRODUCT_NOT_FOUND", "商品不存在或已下架");
    const report = activeReport();
    const ranked = rankProducts(report.input);
    const found = ranked.find((item) => item.product.id === id);
    if (!found) throw new ApiError(404, "PRODUCT_NOT_FOUND", "商品不存在或已下架");
    const topThreeIds = ranked.slice(0, 3).map((item) => item.product.id);
    const related = products
      .filter((item) => item.id !== id && item.tags.some((tag) => product.tags.includes(tag)))
      .slice(0, 3);
    return {
      product,
      fitScore: found.fitScore,
      reasons: found.reasons,
      matchedIngredients: found.matchedIngredients,
      favorite: store.favorites.includes(id),
      inTopThree: topThreeIds.includes(id),
      related,
    };
  },

  async listIngredients(query = {}) {
    const q = (query.q ?? "").trim().toLowerCase();
    const verdict = query.verdict && query.verdict !== "all" ? query.verdict : "";
    const items = ingredients.filter((item) => {
      const inVerdict = !verdict || item.verdict === verdict;
      const haystack = [item.name, item.inci, item.short, item.what, item.group].join(" ").toLowerCase();
      return inVerdict && (!q || q.split(/\s+/).every((word) => haystack.includes(word)));
    });
    return { items, total: items.length };
  },

  async listReports() {
    const items = store.reports.map(toReportListItem);
    const count = items.length;
    const average = count ? Math.round(items.reduce((sum, item) => sum + item.score, 0) / count) : 0;
    const latestConfidence = items[0]?.confidence ?? 0;
    const delta = count > 1 ? items[0].score - items[count - 1].score : 0;
    return { items, stats: { count, average, latestConfidence, delta } };
  },

  async getReport(id?: string) {
    if (id) {
      const found = store.reports.find((item) => item.id === id);
      if (!found) throw new ApiError(404, "REPORT_NOT_FOUND", "报告不存在或已被清理");
      return { report: found, isDemo: false };
    }
    const report = getActiveReport();
    if (!report) {
      return { report: analyzeHair(defaultAnswers, { id: "sample", photoQuality: "questionnaire_only" }), isDemo: true };
    }
    return { report, isDemo: false };
  },

  async submitAnalysis(payload) {
    await delay(180);
    const mergedAnswers = { ...defaultAnswers, ...payload.answers };
    const report = analyzeHair(mergedAnswers, {
      photoQuality: payload.hasPhoto ? payload.photoQuality ?? "fair" : "questionnaire_only",
      source: "mock",
      personalized: true,
    });
    addAnalysisReport(report);
    return report;
  },

  async getProfileOverview() {
    const reportCount = store.reports.length;
    const target = 6;
    const current = Math.min(reportCount, target);
    const remaining = Math.max(0, target - reportCount);
    return {
      user: { ...store.user },
      beans: store.beans,
      couponCount: store.coupons.filter((item) => !item.used).length,
      coupons: store.coupons.map((item) => ({ ...item })),
      favoriteCount: store.favorites.length,
      reportCount,
      checkin: computeCheckinStatus(store.checkins),
      member: {
        level: store.user.member,
        nextLevel: "蜜享会员",
        current,
        target,
        remaining,
        hint: remaining > 0 ? `再完成 ${remaining} 次检测，升级${"蜜享会员"}` : "已满足升级条件，权益将在下个周期生效",
      },
    };
  },

  async getCheckinOverview() {
    const status = computeCheckinStatus(store.checkins);
    const today = dateKey(new Date());
    if (store.care.date !== today) {
      store.care = { date: today, done: [] };
    }
    const tasks = careTasks.map((task) => ({
      ...task,
      done: store.care.done.includes(task.key),
    }));
    let todayTip = "今天试着用指腹按摩头皮 1 分钟，别用指甲；洗后记得及时吹干发根。";
    if (status.todayChecked && status.streak === 7) {
      todayTip = "第 7 天屏障观察建议已解锁：接下来 7 天，留意洗后紧绷、刺痒和出油速度的变化。";
    } else if (!status.todayChecked && status.displayDay === 7) {
      todayTip = "今天打卡就能解锁「屏障观察建议」，再坚持一下，第一阶段的观察就要开始了。";
    } else if (status.streak >= 14 && status.streak < 21) {
      todayTip = "你已经进入第 3 周，本周适合做一次成分复盘：把正在用的产品对照你的“宜 / 忌”清单。";
    } else if (status.streak >= 21) {
      todayTip = "21 天完整周期已达成，去历史报告看看你的综合状态变化吧。";
    }
    return { status, tasks, beans: store.beans, todayTip };
  },

  async checkIn() {
    const result = doCheckIn();
    return { ...result, beans: store.beans };
  },

  async toggleCareTask(key: string) {
    toggleCareTaskStore(key);
    return { done: [...store.care.done] };
  },

  async toggleFavorite(productId: string) {
    if (!productMap[productId]) throw new ApiError(404, "PRODUCT_NOT_FOUND", "商品不存在或已下架");
    const favorites = toggleFavoriteStore(productId);
    return { favorites, favorite: favorites.includes(productId) };
  },

  async updatePhone(phone: string) {
    if (!/^1[3-9]\d{9}$/.test(phone)) {
      throw new ApiError(422, "INVALID_PHONE", "请输入正确的 11 位手机号");
    }
    updatePhoneStore(phone);
    return { phoneMasked: maskPhone(phone) };
  },

  async listMessages() {
    if (store.advisorMessages.length === 0) {
      store.advisorMessages = [buildIntro(activeReport())];
      persist();
    }
    return { messages: store.advisorMessages.map((item) => ({ ...item })), suggestions: advisorSuggestions };
  },

  async sendAdvisorMessage(text: string) {
    const content = text.trim();
    if (!content) throw new ApiError(422, "EMPTY_MESSAGE", "和小蜜说点什么吧");
    await delay(620 + Math.min(content.length * 16, 420));
    const report = activeReport();
    const reply = buildAdvisorReply(content, report);
    const message: ChatMessage = {
      id: `m-${Date.now()}-${Math.floor(Math.random() * 900 + 100)}`,
      role: "assistant",
      text: getActiveReport() ? reply.text : "【示例问卷，未检测你的发质】\n" + reply.text.replaceAll("你的", "示例中的"),
      createdAt: new Date().toISOString(),
      productIds: reply.productIds ?? [],
      ingredientIds: reply.ingredientIds ?? [],
      chips: reply.chips ?? [],
      disclaimer: reply.disclaimer,
      link: reply.link,
    };
    return { reply: message };
  },

  async claimCoupon(id: string) {
    const coupon = claimCouponStore(id);
    return { coupon: coupon ? { ...coupon } : null, beans: store.beans };
  },
};

export const MOCK_MODE_FLAG = MOCK_FLAG;
