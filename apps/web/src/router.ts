import { createRouter, createWebHashHistory } from "vue-router";

const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior(_to, _from, savedPosition) {
    if (savedPosition) return savedPosition;
    return { top: 0, left: 0 };
  },
  routes: [
    { path: "/", redirect: "/home" },
    {
      path: "/home",
      name: "home",
      component: () => import("@/views/HomeView.vue"),
      meta: { tab: true, title: "首页" },
    },
    {
      path: "/products",
      name: "products",
      component: () => import("@/views/ProductsView.vue"),
      meta: { tab: true, title: "商品推荐" },
    },
    {
      path: "/product/:id",
      name: "product-detail",
      component: () => import("@/views/ProductDetailView.vue"),
      meta: { title: "商品详情" },
    },
    {
      path: "/ingredients",
      name: "ingredients",
      component: () => import("@/views/IngredientsView.vue"),
      meta: { title: "成分速查" },
    },
    {
      path: "/detect/photo",
      name: "detect-photo",
      component: () => import("@/views/PhotoView.vue"),
      meta: { title: "拍照检测" },
    },
    {
      path: "/detect/quiz",
      name: "detect-quiz",
      component: () => import("@/views/QuizView.vue"),
      meta: { title: "发质问卷" },
    },
    {
      path: "/detect/analyzing",
      name: "detect-analyzing",
      component: () => import("@/views/AnalyzingView.vue"),
      meta: { title: "分析中" },
    },
    {
      path: "/report",
      name: "report",
      component: () => import("@/views/ReportView.vue"),
      meta: { tab: true, title: "发质报告" },
    },
    {
      path: "/advisor",
      name: "advisor",
      component: () => import("@/views/AdvisorView.vue"),
      meta: { title: "AI 洗护顾问" },
    },
    {
      path: "/profile",
      name: "profile",
      component: () => import("@/views/ProfileView.vue"),
      meta: { tab: true, title: "个人中心" },
    },
    {
      path: "/checkin",
      name: "checkin",
      component: () => import("@/views/CheckinView.vue"),
      meta: { title: "养护打卡" },
    },
    {
      path: "/history",
      name: "history",
      component: () => import("@/views/HistoryView.vue"),
      meta: { title: "历史报告" },
    },
    { path: "/:pathMatch(.*)*", redirect: "/home" },
  ],
});

router.afterEach((to) => {
  const title = (to.meta.title as string | undefined) ?? "发小蜜";
  document.title = to.path === "/home" ? "发小蜜 · 先懂头皮，再选洗发水" : `${title} · 发小蜜`;
});

export default router;
