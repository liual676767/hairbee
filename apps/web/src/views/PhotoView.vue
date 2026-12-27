<script setup lang="ts">
import { onBeforeUnmount, ref, nextTick } from "vue";
import { useRouter } from "vue-router";
import { Camera, SwitchCamera, Check, X } from "lucide-vue-next";
import BeeAction from "@/components/atelier/BeeAction.vue";
import Lab from "./detection/Lab.vue";
import { inspect } from "./detection/quality";
import { api } from "@/services";
import { setPhoto, store } from "@/store";
import type { PhotoMeta } from "@/types";

const router = useRouter();
const gallery = ref<HTMLInputElement>();
const video = ref<HTMLVideoElement>();
const preview = ref<PhotoMeta | null>(store.photo);
const error = ref(""),
  busy = ref(false),
  ready = ref(false),
  camera = ref(false),
  consent = ref(false);
let stream: MediaStream | undefined,
  ticket = 0;
let facing = "environment";
function close() {
  ticket++;
  stream?.getTracks().forEach((t) => t.stop());
  stream = undefined;
  camera.value = ready.value = busy.value = false;
}
function reset() {
  close();
  preview.value = null;
  consent.value = false;
  setPhoto(null);
  error.value = "";
}
function interrupted() {
  close();
  error.value = "摄像头已中断。请重新拍摄、从相册上传或跳过照片。";
}
async function openCamera(switching = false) {
  reset();
  if (switching) facing = facing === "environment" ? "user" : "environment";
  camera.value = true;
  const id = ticket;
  try {
    const media = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: {
        facingMode: switching ? { exact: facing } : { ideal: facing },
        width: { ideal: 1920 },
        height: { ideal: 1080 },
      },
    });
    if (ticket !== id) {
      media.getTracks().forEach((t) => t.stop());
      return;
    }
    stream = media;
    const track = media.getVideoTracks()[0];
    facing = track.getSettings().facingMode || facing;
    track.onended = () => {
      if (ticket === id) interrupted();
    };
    await nextTick();
    if (ticket !== id) return;
    const el = video.value!;
    el.srcObject = media;
    await el.play();
    if (ticket === id) ready.value = true;
  } catch (e) {
    if (ticket !== id) return;
    close();
    error.value =
      (e instanceof DOMException && e.name === "NotAllowedError"
        ? "未获得相机权限，请检查浏览器设置。"
        : switching
          ? "无法切换镜头，请检查设备。"
          : "摄像头不可用，请检查设备和安全连接。") +
      "也可从相册上传或跳过照片。";
  }
}
async function load(file: File, others: File[] = []) {
  reset();
  const id = ticket;
  busy.value = true;
  try {
    const photo = await inspect(file);
    if (others.length > 2) throw Error("一次最多选择三张照片");
    photo.extra = [];
    for (const other of others) photo.extra.push(await inspect(other));
    if (ticket === id) preview.value = photo;
  } catch (e) {
    if (ticket === id)
      error.value = e instanceof Error ? e.message : "无法读取图片。";
  } finally {
    if (ticket === id) busy.value = false;
  }
}
function choose(e: Event) {
  const input = e.target as HTMLInputElement;
  const [file,...others] = Array.from(input.files ?? []);
  input.value = "";
  if (file) void load(file,others);
}
function capture() {
  const el = video.value;
  if (!el?.videoWidth) {
    interrupted();
    return;
  }
  const id = ticket;
  busy.value = true;
  try {
    const c = document.createElement("canvas");
    c.width = el.videoWidth;
    c.height = el.videoHeight;
    c.getContext("2d")!.drawImage(el, 0, 0);
    c.toBlob(
      (blob) => {
        if (id !== ticket) return;
        if (!blob) {
          interrupted();
          return;
        }
        void load(new File([blob], "crown.jpg", { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.92,
    );
  } catch {
    interrupted();
  }
}
function proceed(skip: boolean) {
  if (!skip && (!preview.value || !consent.value)) return;
  close();
  setPhoto(skip ? null : preview.value);
  router.push(skip ? "/detect/quiz?from=skip" : "/detect/quiz");
}
function hide() {
  if (document.hidden && camera.value) interrupted();
}
document.addEventListener("visibilitychange", hide);
onBeforeUnmount(() => {
  close();
  document.removeEventListener("visibilitychange", hide);
});
</script>
<template>
  <Lab :phase="1">
    <div class="lab-grid">
      <div v-if="camera || preview" class="viewer">
        <video v-if="camera" ref="video" muted playsinline autoplay></video>
        <img v-else :src="preview?.dataUrl" alt="待确认的照片" />
        <div v-if="camera" class="target"><i /></div>
      </div>
      <div v-else class="cover" role="img" aria-label="棕色发丝微距创意图">
        <span>HairBee<br />Hair Lab</span>
      </div>
      <section>
        <div class="kicker">HAIR STUDY　/　01</div>
        <template v-if="camera">
          <h1>让发缝对准中线</h1>
          <p role="status">
            {{
              ready
                ? "低头，镜头朝下，发根放在框内。请检查完整画面，避免拍到脸。"
                : "正在打开相机，请允许使用摄像头…"
            }}
          </p>
          <div class="actions">
            <BeeAction :disabled="!ready || busy" @click="capture"
              >拍照</BeeAction
            >
            <BeeAction
              secondary
              :disabled="!ready || busy"
              @click="openCamera(true)"
              ><SwitchCamera :size="18" />切换镜头</BeeAction
            >
          </div>
          <button class="link" @click="reset">关闭相机</button>　
        </template>
        <template v-else-if="preview">
          <h1>确认照片</h1>
          <div v-if="preview.extra?.length"><img v-for="(p,i) in preview.extra" :key="i" :src="p.dataUrl" width="72" alt="附加照片"/></div><p>{{ preview.qualityLabel }}</p>
          <p class="note">
            亮度和清晰度由本机估算，仅供拍摄参考。{{
              preview.quality === "fair" ? "建议在自然光下对焦后重拍。" : ""
            }}
          </p>
          <label
            ><input type="checkbox" v-model="consent" />
            {{
              api.mode === "mock"
                ? "同意在本次演示中使用照片质量信息，原图仅留在本页会话内存。"
                : "同意上传所选照片并交外部视觉模型分析可见外观。新照片上传 24 小时后自动清理，可提前删除。可跳过。"
            }}</label
          >
          <div class="actions">
            <BeeAction :disabled="!consent" @click="proceed(false)"
              >确认并进入问卷</BeeAction
            >
            <BeeAction secondary @click="openCamera()">重新拍摄</BeeAction>
          </div>
          <p v-if="!consent" class="note">
            勾选照片使用说明后可继续，也可直接跳过。
          </p>
          <button class="link" @click="reset">移除照片</button>　
        </template>
        <template v-else>
          <h1>从一张发根照开始</h1>
          <p>
            在窗边柔和的自然光下，拨开发缝。低头约
            45°，从头顶正上方拍摄，保留两侧发根，避开面部。
          </p>
          <div class="examples">
            <figure>
              <i class="example" />
              <figcaption><Check :size="17" /> 推荐 · 发缝清晰居中</figcaption>
            </figure>
            <figure>
              <i class="example" style="background-position: 100% 0" />
              <figcaption><X :size="17" /> 避免 · 逆光失焦</figcaption>
            </figure>
          </div>
          <p class="note">AI 拍摄示意 · JPEG / PNG / WebP，最大 12 MB</p>
          <p class="note">
            {{
              api.mode === "mock"
                ? "照片仅在本机内存中处理，刷新即清除。演示仅结合问卷和画质，不识别头皮健康。"
                : "相册可选 1–3 张，首张为头顶。先在本机检查画质，完成问卷并确认后才会上传照片。请勿拍入个人身份信息。"
            }}
          </p>
        </template>
        <p v-if="error" role="alert">{{ error }}</p>
        <p v-if="busy" role="status">正在检查照片…</p>
        <div :class="preview || camera ? 'alternate' : 'actions'">
          <BeeAction
            v-if="!preview && !camera"
            :disabled="busy"
            @click="openCamera()"
            ><Camera :size="18" />开始拍摄</BeeAction
          >
          <BeeAction
            v-if="!preview && !camera"
            secondary
            :disabled="busy"
            @click="gallery?.click()"
            >从相册上传</BeeAction
          >
          <button
            v-else
            class="link"
            :disabled="busy"
            @click="gallery?.click()"
          >
            从相册上传</button
          >　
          <input
            ref="gallery"
            hidden
            type="file" :multiple="api.mode === 'remote'"
            accept="image/jpeg,image/png,image/webp"
            @change="choose"
          />
        </div>
        <button class="link" @click="proceed(true)">跳过照片，仅做问卷</button>
      </section>
    </div>
  </Lab>
</template>
<style scoped src="./detection/page.css"></style>
<style scoped>
.alternate {
  display: inline-block;
}
.cover,
.viewer {
  height: clamp(500px, 73svh, 860px);
  position: relative;
  overflow: hidden;
  border-radius: 6px;
  background: #22150e;
}
.cover {
  background: url("@/assets/silk.webp") center/cover;
}
.cover span {
  position: absolute;
  top: 6%;
  left: 6%;
  font: italic clamp(35px, 4vw, 70px) / 0.98 Georgia;
  color: var(--bee-bronze);
}
.viewer img,
video {
  width: 100%;
  height: 100%;
  object-fit: contain;
}
.target {
  position: absolute;
  inset: 34% 25%;
  border: 1px solid #fff9;
  border-radius: 38%;
  overflow: hidden;
  box-shadow: 0 0 0 100vmax #14070045;
}
.target:after {
  content: "";
  position: absolute;
  left: 50%;
  height: 100%;
  border-left: 1px dashed white;
}
.target i {
  position: absolute;
  inset: 0 0 auto;
  height: 2px;
  background: #ffdc91;
  animation: focus 2.8s ease-in-out infinite alternate;
}
@keyframes focus {
  to {
    top: 98%;
  }
}
.examples {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin: 22px 0 10px;
}
figcaption,
label {
  display: flex;
  gap: 6px;
  align-items: center;
  margin-top: 9px;
  font-size: 14px;
}
figcaption svg {
  color: var(--bee-bronze);
}
label {
  margin: 22px 0;
  line-height: 1.65;
}
input {
  width: 18px;
  height: 18px;
  flex: none;
  accent-color: var(--bee-bronze);
}
.note + .note {
  margin-top: 12px;
}
@media (max-width: 960px) {
  .cover {
    height: clamp(110px, 19svh, 225px);
  }
  .viewer {
    height: 31svh;
  }
  .cover span {
    font-size: 27px;
  }
  .examples {
    margin-top: 14px;
    gap: 9px;
  }
  figcaption {
    font-size: 12px;
    gap: 2px;
  }
}
</style>
