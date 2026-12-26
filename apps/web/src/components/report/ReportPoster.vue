<script setup lang="ts">
import { ref, shallowRef, watch, onBeforeUnmount } from "vue";
import type { AnalysisReport } from "@/types";
import { source, known } from "./report";
import { paint, encode, pdf } from "./poster";
const props = defineProps<{ report: AnalysisReport; sample: boolean }>();
const hidden = ref(true),
  url = ref(""),
  message = ref("");
const sheet = shallowRef<HTMLCanvasElement>(),
  file = shallowRef<File>();
const supported = typeof navigator.share === "function";
let version = 0;
function clear() {
  version++;
  if (url.value) URL.revokeObjectURL(url.value);
  url.value = "";
  file.value = undefined;
  sheet.value = undefined;
}
onBeforeUnmount(clear);
async function generate() {
  clear();
  const current = version;
  message.value = "正在排版…";
  try {
    const canvas = await paint(props.report, props.sample, hidden.value);
    const blob = await encode(canvas);
    if (current !== version) return;
    sheet.value = canvas;
    file.value = new File([blob], "HairBee.png", { type: "image/png" });
    url.value = URL.createObjectURL(blob);
    message.value = "长图已生成，可预览后保存。";
  } catch {
    if (current === version) message.value = "长图生成失败，请重试。";
  }
}
watch(hidden, generate, { immediate: true, flush: "sync" });
async function download() {
  if (!sheet.value) return;
  const current = version;
  try {
    const data = await pdf(sheet.value);
    if (current !== version) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(data);
    a.download = "HairBee.pdf";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    message.value = "已请求下载 PDF。";
  } catch {
    message.value = "导出失败，可尝试打印。";
  }
}
async function share() {
  if (!file.value) return;
  try {
    const files = [file.value];
    if (navigator.canShare?.({ files })) await navigator.share({ files });
    else
      await navigator.share({
        text:
          "HairBee 私人洗护 · " +
          (props.sample ? "预设示例" : source(props.report)) +
          " · " +
          (known(props.report) ? props.report.profile.shortName : "日常洗护") +
          "，建议保持相似洗后间隔复测。",
      });
    message.value = "已调用系统分享。";
  } catch {
    message.value = "分享已取消或不可用，可下载长图。";
  }
}
const frame = ref<HTMLIFrameElement>();
async function print() {
  const win = frame.value?.contentWindow;
  if (!win) return;
  try {
    const img = win.document.createElement("img");
    img.src = url.value;
    img.style.cssText =
      "display:block;width:100%;height:95vh;object-fit:contain";
    win.document.body.replaceChildren(img);
    await img.decode();
    win.print();
    message.value = "已请求打印。";
  } catch {
    message.value = "无法打印，请使用 PDF。";
  }
}
</script>
<template>
  <div class="poster">
    <label
      ><input type="checkbox" v-model="hidden" /> 隐藏生成时间及五项状态</label
    >
    <p>保留护理方向。照片、身份、备注和问卷原答始终不导出。</p>
    <div v-if="url" class="tools">
      <a
        :href="url"
        download="HairBee.png"
        @click="message = '已请求下载 PNG。'"
        >下载 PNG</a
      ><button @click="download">导出 PDF</button
      ><button @click="print">打印</button
      ><button v-if="supported" @click="share">系统分享</button>
    </div>
    <button v-else @click="generate">重新生成</button>
    <p role="status">{{ message }}</p>
    <img v-if="url" :src="url" alt="洗护长图预览" />
    <iframe ref="frame" title="打印版报告" aria-hidden="true" tabindex="-1" />
  </div>
</template>
<style scoped>
.poster {
  font: 15px/1.8 sans-serif;
  color: var(--bee-ink);
}
p {
  font-size: 13px;
  color: var(--bee-muted);
  margin: 6px 0;
}
.tools {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
button,
a {
  padding: 9px 12px;
  background: var(--bee-sand);
  border-radius: 5px;
}
a {
  background: var(--bee-ink);
  color: white;
}
img {
  width: 100%;
}
iframe {
  position: absolute;
  left: -9999px;
  width: 1px;
  height: 1px;
  border: 0;
}
</style>
