<script setup lang="ts">
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { FileText, Home, LayoutGrid, ScanLine, UserRound } from "lucide-vue-next";

const route = useRoute();
const router = useRouter();

const tabs = [
  { key: "home", label: "首页", to: "/home", icon: Home },
  { key: "products", label: "推荐", to: "/products", icon: LayoutGrid },
  { key: "report", label: "报告", to: "/report", icon: FileText },
  { key: "profile", label: "我的", to: "/profile", icon: UserRound },
];

const activeKey = computed(() => {
  const path = route.path;
  if (path.startsWith("/products") || path.startsWith("/product/")) return "products";
  if (path.startsWith("/report") || path.startsWith("/history")) return "report";
  if (path.startsWith("/profile")) return "profile";
  return "home";
});

const go = (to: string) => {
  if (route.path !== to) router.push(to);
};
</script>

<template>
  <nav class="tabbar" aria-label="主导航">
    <button
      type="button"
      class="tab"
      :class="{ 'is-active': activeKey === 'home' }"
      :aria-current="activeKey === 'home' ? 'page' : undefined"
      @click="go('/home')"
    >
      <span class="tab__icon"><Home :size="20" :stroke-width="activeKey === 'home' ? 2.3 : 1.8" /></span>
      <span class="tab__label">首页</span>
    </button>

    <button
      type="button"
      class="tab"
      :class="{ 'is-active': activeKey === 'products' }"
      :aria-current="activeKey === 'products' ? 'page' : undefined"
      @click="go('/products')"
    >
      <span class="tab__icon"><LayoutGrid :size="19" :stroke-width="activeKey === 'products' ? 2.3 : 1.8" /></span>
      <span class="tab__label">推荐</span>
    </button>

    <button type="button" class="tab tab--scan" aria-label="拍照检测" @click="go('/detect/photo')">
      <span class="tab__scan"><ScanLine :size="24" :stroke-width="2" /></span>
      <span class="tab__label">检测</span>
    </button>

    <button
      type="button"
      class="tab"
      :class="{ 'is-active': activeKey === 'report' }"
      :aria-current="activeKey === 'report' ? 'page' : undefined"
      @click="go('/report')"
    >
      <span class="tab__icon"><FileText :size="19" :stroke-width="activeKey === 'report' ? 2.3 : 1.8" /></span>
      <span class="tab__label">报告</span>
    </button>

    <button
      type="button"
      class="tab"
      :class="{ 'is-active': activeKey === 'profile' }"
      :aria-current="activeKey === 'profile' ? 'page' : undefined"
      @click="go('/profile')"
    >
      <span class="tab__icon"><UserRound :size="20" :stroke-width="activeKey === 'profile' ? 2.3 : 1.8" /></span>
      <span class="tab__label">我的</span>
    </button>
  </nav>
</template>
