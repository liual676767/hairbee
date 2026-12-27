<script setup lang="ts">
import { ref, onBeforeUnmount } from "vue";
import type { AnalysisReport } from "@/types";
import { date } from "./report";
const props = defineProps<{
  report: AnalysisReport;
  account?: string;
  side: string;
}>();
const key = JSON.stringify([
  "hairbee-note",
  props.account,
  props.report.id,
  props.report.createdAt,
]);
const photo = ref(""),
  note = ref(""),
  message = ref("");
try {
  if (props.account) note.value = sessionStorage.getItem(key) || "";
} catch {}
function clear() {
  if (photo.value) URL.revokeObjectURL(photo.value);
  photo.value = "";
}
onBeforeUnmount(clear);
function choose(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  if (
    !/^image\/(png|jpeg|webp)$/.test(file.type) ||
    file.size > 12 * 1024 * 1024
  ) {
    message.value = "请选择 12 MB 内的 JPG、PNG 或 WebP";
    return;
  }
  clear();
  message.value = "";
  photo.value = URL.createObjectURL(file);
}
function save() {
  try {
    if (!props.account) throw Error();
    if (note.value.trim()) sessionStorage.setItem(key, note.value);
    else sessionStorage.removeItem(key);
    message.value = note.value.trim() ? "已在当前标签页保存" : "已清除记录";
  } catch {
    message.value = "无法保存，请检查登录或存储权限";
  }
}
</script>
<template>
  <div>
    <b>{{ side }}</b> <small>{{ date(report.createdAt) }}</small>
    <label
      ><img
        v-if="photo"
        :src="photo"
        :alt="side + ' 对照照片'"
        @error="
          clear();
          message = '无法读取图片';
        " /><span v-else>＋ 选择照片</span>
      <input
        type="file"
        :aria-label="side + ' 选择照片'"
        accept="image/png,image/jpeg,image/webp"
        @change="choose"
    /></label>
    <button v-if="photo" class="link" @click="clear">移除照片</button>
    <textarea
      v-model="note"
      rows="4"
      maxlength="400"
      :aria-label="side + ' 洗护体验'"
      placeholder="记录洗后感受…"
      @input="message = ''"
    />
    <button class="link" @click="save">保存体验</button>
    <p role="status">{{ message }}</p>
  </div>
</template>
<style scoped>
label {
  position: relative;
  display: grid;
  place-items: center;
  background: var(--bee-sand);
  aspect-ratio: 1;
  margin: 12px 0;
}
img,
input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
}
input {
  opacity: 0;
  cursor: pointer;
}
label:focus-within {
  outline: 2px solid var(--bee-bronze);
}
textarea {
  display: block;
  width: 100%;
}
</style>
