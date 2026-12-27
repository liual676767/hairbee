<script setup lang="ts">
import { useRoute } from "vue-router";
import {
  Home,
  ScanLine,
  BookOpen,
  CalendarDays,
  UserRound,
  FileText,
} from "lucide-vue-next";
import BeeMark from "./atelier/BeeMark.vue";
const route = useRoute();
const tabs = [
  { label: "首页", full: "首页", path: "/home", icon: Home, match: /^\/home/ },
  {
    label: "检测",
    full: "AI 发质检测",
    path: "/detect/photo",
    icon: ScanLine,
    match: /^\/detect\//,
  },
  {
    label: "推荐",
    full: "洗护推荐",
    path: "/products",
    icon: BookOpen,
    match: /^\/product/,
  },
  {
    label: "养护",
    full: "养护打卡",
    path: "/checkin",
    icon: CalendarDays,
    match: /^\/checkin/,
  },
  {
    label: "报告",
    full: "我的报告",
    path: "/report",
    icon: FileText,
    match: /^\/(report|history)/,
  },
  {
    label: "我的",
    full: "个人中心",
    path: "/profile",
    icon: UserRound,
    match: /^\/profile/,
  },
];
function repeat(event: MouseEvent, path: string) {
  if (route.path === path && !event.ctrlKey && !event.metaKey) {
    event.preventDefault();
    window.scrollTo({
      top: 0,
      behavior:
        document.documentElement.dataset.motion === "lite"
          ? "instant"
          : "smooth",
    });
  }
}
</script>
<template>
  <nav class="bee-nav" aria-label="主导航">
    <RouterLink to="/home" class="bee-brand"
      ><BeeMark />HairBee<span>发小蜜</span></RouterLink
    >
    <RouterLink
      v-for="tab in tabs"
      :key="tab.path"
      :to="tab.path"
      custom
      v-slot="{ href, navigate }"
    >
      <a
        :href="href"
        class="bee-link"
        :data-item="tab.label"
        :aria-current="tab.match.test(route.path) ? 'page' : undefined"
        @click="
          repeat($event, tab.path);
          navigate($event);
        "
      >
        <component
          :is="tab.icon"
          :size="21"
          :stroke-width="1.65"
          aria-hidden="true"
        />
        <span>{{ tab.full }}</span
        ><small>{{ tab.label }}</small>
      </a>
    </RouterLink>
  </nav>
</template>
<style scoped>
.bee-nav {
  position: fixed;
  inset: 0 0 auto;
  z-index: 65;
  height: var(--bee-header);
  padding: env(safe-area-inset-top) var(--bee-gutter) 0;
  display: flex;
  align-items: center;
  gap: clamp(18px, 2.6vw, 56px);
  background: var(--bee-paper);
  border-bottom: 1px solid var(--bee-rule);
  color: var(--bee-ink);
}
.bee-brand {
  display: flex;
  align-items: center;
  margin-right: auto;
  font: 30px Georgia;
  letter-spacing: -1px;
}
.bee-brand svg {
  width: 42px;
  margin-right: 7px;
}
.bee-brand span {
  font: 600 16px var(--bee-display);
  margin-left: 14px;
  padding-left: 14px;
  border-left: 1px solid var(--bee-rule);
}
.bee-link {
  display: flex;
  align-items: center;
  gap: 7px;
  position: relative;
  min-height: 44px;
  font-size: 15px;
  transition:
    color var(--bee-fast),
    scale var(--bee-fast) var(--bee-ease);
}
.bee-link small,
.bee-link:not([data-item="我的"], [data-item="检测"]) svg {
  display: none;
}
.bee-link[data-item="检测"] svg {
  color: var(--bee-bronze);
}
.bee-link::after {
  content: "";
  position: absolute;
  bottom: 0;
  left: 20%;
  right: 20%;
  height: 2px;
  background: var(--bee-gold);
  scale: 0 1;
  transition: scale var(--bee-normal) var(--bee-ease);
}
.bee-link[aria-current]::after,
.bee-link:focus-visible::after {
  scale: 1;
}
.bee-link:is(:hover, [aria-current]) {
  color: var(--bee-bronze);
}
.bee-link:active {
  scale: 0.96;
}
@media (max-width: 1100px) {
  .bee-brand span {
    display: none;
  }
  .bee-nav {
    padding-inline: 4vw;
    gap: 2vw;
  }
  .bee-link {
    font-size: 14px;
  }
}
@media (min-width: 961px) {
  .app-frame:has(> .bee-home) .bee-nav {
    display: none;
  }
}
@media (max-width: 960px) {
  .bee-nav {
    inset: auto 0 0;
    height: var(--bee-dock);
    padding: 2px env(safe-area-inset-right) env(safe-area-inset-bottom)
      env(safe-area-inset-left);
    gap: 0;
    border-top: 1px solid var(--bee-rule);
    border-bottom: 0;
  }
  .bee-brand,
  .bee-link span,
  .bee-link[data-item="报告"] {
    display: none;
  }
  .bee-nav .bee-link svg,
  .bee-link small {
    display: block;
  }
  .bee-link {
    flex: 1;
    flex-direction: column;
    justify-content: center;
    gap: 3px;
    height: 100%;
    color: var(--bee-muted);
  }
  .bee-link small {
    font: 500 12px/16px var(--font-sans);
  }
  .bee-link::after {
    top: 0;
    left: 35%;
    right: 35%;
  }
  .bee-link[data-item="检测"] svg {
    background: var(--bee-sand);
    border-radius: 9px;
    width: 38px;
    height: 27px;
    padding: 3px;
    margin: -3px 0;
  }
  .bee-link[data-item="检测"][aria-current] svg {
    background: var(--bee-ink);
    color: var(--bee-light);
  }
}
</style>
