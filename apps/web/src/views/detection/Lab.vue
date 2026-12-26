<script setup lang="ts">
import BeeMark from "@/components/atelier/BeeMark.vue";
import { api } from "@/services";
defineProps<{ phase: number }>();
</script>
<template>
  <main class="atelier hair-lab">
    <header>
      <RouterLink to="/home" aria-label="发小蜜首页"
        ><BeeMark />HairBee</RouterLink
      >
      <span
        >{{ ["拍摄准备", "发质问卷", "分析报告"][phase - 1] }}　0{{ phase }} /
        03</span
      >
      <small>{{ api.mode === "mock" ? "本地演示" : "远端服务" }}</small>
    </header>
    <slot />
  </main>
</template>
<style scoped>
.hair-lab {
  min-height: 100svh;
  color: var(--bee-ink);
  background: var(--bee-paper);
  padding: 0 var(--bee-gutter) max(28px, env(safe-area-inset-bottom));
  font-size: var(--bee-body);
}
header,
header a {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
header {
  border-bottom: 1px solid var(--bee-rule);
  height: 84px;
  font-size: 14px;
  letter-spacing: 0.06em;
}
header a {
  gap: 8px;
  font: bold 26px Georgia;
}
svg {
  width: 40px;
  color: var(--bee-bronze);
}
small {
  color: var(--bee-bronze);
  font-size: 13px;
}
@media (max-width: 740px) {
  header {
    height: 62px;
    font-size: 12px;
    letter-spacing: 0;
  }
  header a {
    font-size: 19px;
    gap: 3px;
  }
  svg {
    width: 28px;
  }
  small {
    font-size: 12px;
  }
}
</style>
