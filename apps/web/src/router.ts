import { createRouter, createWebHashHistory } from "vue-router";
import { setPhoto } from "@/store";
import { api } from "@/services";
import { clearSession, isAuthenticated } from "@/services/session";

/** remote 模式下未登录会被拦截的个人页面（浏览型页面不拦） */
const AUTH_REQUIRED = new Set(["profile","checkin","history","detect-photo","detect-quiz","detect-analyzing","report","advisor"]);

const router = createRouter({
  history: createWebHashHistory(),
  async scrollBehavior(_to, _from, savedPosition) {
    // out-in temporarily leaves only the departing page in the DOM.
    const leaving = document.querySelector(".bee-page-leave-active");
    if (leaving) {
      await new Promise<void>((resolve) => {
        const observer = new MutationObserver(() => {
          if (!leaving.isConnected) {
            observer.disconnect();
            resolve();
          }
        });
        observer.observe(leaving.parentNode!, { childList: true });
      });
      await new Promise(requestAnimationFrame);
    }
    if (savedPosition) return savedPosition;
    return { top: 0, left: 0 };
  },
  routes: [
    { path: "/", redirect: "/home" },
    {
      path: "/login",
      name: "login",
      component: () => import("@/views/LoginView.vue"),
      meta: { title: "登录" },
    },
    {
      path: "/logout",
      name: "logout",
      // 退出只清本地会话并回首页；远端令牌吊销由 adapter 的 /auth/logout 负责（见 ProfileView）
      beforeEnter: () => {
        clearSession();
        return { path: "/home", replace: true };
      },
      component: () => import("@/views/HomeView.vue"),
      meta: { title: "退出登录" },
    },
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

router.beforeEach((to) => {
  // mock 模式是离线演示，不需要登录；只有接真实服务时才启用守卫，避免破坏既有 e2e 流程。
  if (api.mode !== "remote") return to.name === "login" ? {path:"/profile", replace:true} : true;
  const name = typeof to.name === "string" ? to.name : "";
  if (AUTH_REQUIRED.has(name) && !isAuthenticated()) {
    return { path: "/login", query: { redirect: to.fullPath } };
  }
  if (to.name === "login" && isAuthenticated()) {
    const redirect = typeof to.query.redirect === "string" ? to.query.redirect : "/home";
    return redirect.startsWith("/") ? redirect : "/home";
  }
  return true;
});

// 首页标签页标题沿用 index.html 的 <title>（与 meta description 同源），避免路由里再写一份口号导致两处不一致。
const HOME_TITLE = document.title || "发小蜜 · 懂你的发质，选对每一次洗护";

router.afterEach((to, from, failure) => {
  if (failure) return;
  if (from.path.startsWith("/detect/") && !to.path.startsWith("/detect/")) setPhoto(null);
  const title = (to.meta.title as string | undefined) ?? "发小蜜";
  document.title = to.path === "/home" ? HOME_TITLE : `${title} · 发小蜜`;
});

export default router;
