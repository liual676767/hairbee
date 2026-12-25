<script setup lang="ts">
/**
 * 分享海报（报告页弹层内版式）
 *
 * 从 ReportView.vue 抽出（原单文件 1300 行，超出 1200 行拆分线）。
 * 只负责版式渲染与两个动作，不持有报告状态 —— 数据由父级传入。
 */
import { Download, Share2 } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import type { AnalysisReport } from "@/types";

defineProps<{
  report: AnalysisReport;
  /** 保存动作：演示环境，父级负责 toast 说明 */
  saving?: boolean;
}>();

const emit = defineEmits<{ (e: "save"): void; (e: "share"): void }>();

/** 二维码占位点阵：固定图案，非真实二维码 */
const QR_ON = [1, 2, 4, 5, 7, 8, 9, 11, 13, 15, 17, 18, 19, 21, 22, 24, 25];
</script>

<template>
  <div class="poster-wrap">
    <div class="poster" aria-label="发质报告分享海报（演示版式）">
      <div class="poster__head">
        <div class="poster__brand">
          <BeeAvatar :size="34" ring />
          <div><b>发小蜜</b><em>FA XIAO MI · HAIR ATELIER</em></div>
        </div>
        <span class="poster__tag">发质报告</span>
      </div>

      <div class="poster__hero">
        <div class="poster__score">
          <span class="poster__score-num num">{{ report.score }}</span>
          <em>/ {{ 100 }} 综合状态 · 规则推导</em>
        </div>
        <div class="poster__profile">
          <b>{{ report.profile.shortName }}</b>
          <em>兼顾{{ report.secondaryProfile.shortName }}</em>
        </div>
      </div>

      <div class="poster__signals">
        <div v-for="issue in report.issues.slice(0, 3)" :key="issue.key" class="poster__signal">
          <span>{{ issue.label }} <em>{{ issue.level }}</em></span>
          <i><b :style="{ width: `${issue.score}%` }"></b></i>
        </div>
      </div>

      <p class="poster__quote">“{{ report.summary.split("。")[0] }}。”</p>

      <div v-if="report.recommendations[0]" class="poster__pick">
        <span>小蜜首选</span>
        <b>{{ report.recommendations[0].product.name }}</b>
        <em>匹配度 {{ report.recommendations[0].fitScore }}% · ¥{{ report.recommendations[0].product.price }}</em>
      </div>

      <div class="poster__foot">
        <div>
          <b>长按识别，测测你的发质</b>
          <em>演示版式 · 报告与评分为规则推导，仅供日常护理参考，不构成医疗诊断</em>
        </div>
        <div class="poster__qr" aria-hidden="true">
          <span v-for="n in 25" :key="n" :class="{ 'is-on': QR_ON.includes(n) }"></span>
        </div>
      </div>
    </div>

    <div class="share-actions">
      <button type="button" class="btn btn--primary btn--block" :disabled="saving" @click="emit('save')">
        <Download :size="16" :stroke-width="2.1" />
        保存海报
      </button>
      <button type="button" class="btn btn--ghost btn--block" @click="emit('share')">
        <Share2 :size="16" :stroke-width="1.9" />
        分享给好友
      </button>
      <p class="share-note">保存与分享均在浏览器本地完成，不会上传照片或报告内容。</p>
    </div>
  </div>
</template>

<style scoped>
.poster-wrap {
  padding: 4px 2px 6px;
}

.poster {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 16px 16px 14px;
  border-radius: var(--hb-radius-lg);
  overflow: hidden;
  background:
    radial-gradient(70% 46% at 100% 0%, var(--hb-primary-soft) 0%, rgba(253, 236, 239, 0) 64%),
    var(--hb-gradient-warm);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--hb-shadow-card);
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
  border: 1px solid var(--line-strong);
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
  border-bottom: 1px solid var(--line-strong);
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
  background: var(--line-strong);
  overflow: hidden;
}

.poster__signal b {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--hb-primary-dark), var(--hb-accent));
}

.poster__quote {
  margin-top: 12px;
  font-family: var(--font-serif);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.65;
  color: var(--ink-2);
  text-wrap: pretty;
}

.poster__pick {
  margin-top: 10px;
  padding: 9px 11px;
  border-radius: 14px;
  background: rgba(255, 253, 248, 0.78);
  border: 1px solid var(--line);
}

.poster__pick span {
  display: inline-block;
  margin-right: 6px;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--espresso);
  color: var(--hb-bg);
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
  background: var(--hb-bg);
  border: 1px solid var(--line-strong);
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

.share-note {
  margin-top: 2px;
  font-size: 9.5px;
  line-height: 1.55;
  color: var(--faint);
  text-align: center;
}
</style>
