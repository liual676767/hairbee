<script setup lang="ts">
import type { AnalysisReport } from "@/types";
import { source, lead, known, date } from "./report";
import BeeAction from "../atelier/BeeAction.vue";
import silk from "@/assets/silk.webp";
defineProps<{ report: AnalysisReport; sample: boolean }>();
</script>
<template>
  <div class="pair cover">
    <div>
      <div class="cap">HAIR PROFILE　/　私人洗护报告</div>
      <h1 class="rise">
        {{ known(report) ? report.profile.shortName : "我的洗护报告" }}
      </h1>
      <p class="rise" style="--delay: 80ms">
        {{
          known(report)
            ? report.profile.name + (report.source === "mock" ? " · 兼顾" + report.secondaryProfile.shortName : "")
            : "发质类型暂无法判断"
        }}
      </p>
      <p class="finding rise" style="--delay: 140ms">
        {{ report.summary || "暂无综合评估" }}
      </p>
      <small
        >{{ sample ? "示例报告 · 预设问卷" : source(report) }}<br />{{
          report.source === "cloud" ? "报告时间（接口映射）" : "生成于"
        }}
        {{ date(report.createdAt) }}</small
      >
      <div class="links">
        <BeeAction to="/detect/photo">{{
          sample ? "开始检测" : "重新检测"
        }}</BeeAction
        ><RouterLink class="link" to="/history">历史对比 ↗</RouterLink>
      </div>
    </div>
    <figure>
      <img :src="silk" alt="金棕色发丝微距概念图" />
      <figcaption><span>HairBee　/　01</span> 发丝示意</figcaption>
    </figure>
  </div>
  <div class="line row rise" style="--delay: 200ms">
    <small>主要发现 · 规则分级</small
    ><strong>{{
      known(report)
        ? lead(report).name + "　" + lead(report).level
        : "暂无法判断"
    }}</strong
    ><small>{{ source(report) }}</small>
  </div>
</template>
<style scoped>
.journal .cover {
  align-items: center;
  gap: clamp(20px, 3vw, 48px);
  margin-bottom: 20px;
}
figure {
  margin: 0;
  position: relative;
}
img {
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
  border-radius: var(--bee-radius);
}
figcaption {
  display: flex;
  justify-content: space-between;
  font: italic 14px Georgia;
  color: var(--bee-muted);
  padding-top: 9px;
}
.finding {
  margin: 14px 0;
  color: var(--bee-muted);
}
.links {
  margin-top: 22px;
}
strong {
  font: normal 21px var(--bee-display);
}
@media (max-width: 740px) {
  img {
    aspect-ratio: 2.45;
  }
  figcaption {
    font-size: 12px;
  }
  .journal .cover {
    margin-bottom: 0;
  }
  .line small:last-child {
    width: 100%;
  }
}
</style>
