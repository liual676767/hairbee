<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import {
  Camera,
  Check,
  Image as ImageIcon,
  Lock as LockIcon,
  ShieldCheck,
  Sparkles,
  Sun,
  UserRound,
  Wind,
} from "lucide-vue-next";
import PageHeader from "@/components/PageHeader.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api } from "@/services";
import { setPhoto, store } from "@/store";
import { toast } from "@/composables/useToast";

const router = useRouter();
const cameraInput = ref<HTMLInputElement | null>(null);
const galleryInput = ref<HTMLInputElement | null>(null);
const consent = ref(false);
const shake = ref(false);
const privacyOpen = ref(false);

const photo = computed(() => store.photo);
const hasPhoto = computed(() => Boolean(photo.value));

/**
 * 主 CTA 可点击条件：必须已勾选照片使用说明。
 * 未勾选时按钮 disabled，且必须显示原因（DESIGN_BASELINE §5.1：禁用必须带原因文案）。
 * 没有照片时不阻断 —— 与「跳过照片，仅做问卷」并列的语义一致，点击后给出明确提示。
 */
const nextDisabled = computed(() => !consent.value);
const nextBlockedReason = computed(() =>
  !consent.value ? "勾选上方「照片使用说明」后才能继续；也可以直接选择「跳过照片，仅做问卷」。" : "",
);

const triggerCamera = () => cameraInput.value?.click();
const triggerGallery = () => galleryInput.value?.click();

const acceptFile = (file: File) => {
  if (!file.type.startsWith("image/")) {
    toast("请选择 JPG / PNG 等图片文件", "warn");
    return;
  }
  if (file.size > 12 * 1024 * 1024) {
    toast("图片超过 12MB，请换一张更小的照片", "warn");
    return;
  }
  const reader = new FileReader();
  reader.onload = () => {
    const dataUrl = String(reader.result ?? "");
    const sizeKB = Math.round(file.size / 1024);
    setPhoto({
      name: file.name,
      dataUrl,
      isSample: false,
      quality: sizeKB > 120 ? "good" : "fair",
      qualityLabel: sizeKB > 120 ? "图像清晰 · 可用于辅助分析" : "图片偏小 · 将结合问卷综合判断",
      sizeKB,
    });
    toast("照片已载入，仅保存在本机内存", "success");
  };
  reader.readAsDataURL(file);
};

const onFileChange = (event: Event) => {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (file) acceptFile(file);
  input.value = "";
};

const useSample = () => {
  setPhoto({
    name: "sample-scalp.png",
    dataUrl: "",
    isSample: true,
    quality: "good",
    qualityLabel: "示例图 · 清晰度 86%",
    sizeKB: 842,
  });
  toast("已使用示例照片，可以继续下一步", "success");
};

const removePhoto = () => {
  setPhoto(null);
  toast("已移除照片，可重新拍摄或从相册选择");
};

const next = () => {
  if (nextDisabled.value) {
    shake.value = true;
    window.setTimeout(() => (shake.value = false), 500);
    toast("请先勾选照片使用说明", "warn");
    return;
  }
  if (!hasPhoto.value) {
    toast("还没有照片：可以先用示例照片，或选择「跳过照片，仅做问卷」", "warn");
    return;
  }
  router.push("/detect/quiz");
};

const skip = () => {
  setPhoto(null);
  router.push("/detect/quiz?from=skip");
};

const guideTips = [
  { icon: Sun, title: "光线", text: "自然光或明亮室内光，避免逆光与顶光阴影。" },
  { icon: UserRound, title: "角度", text: "低头 45°，露出头顶分缝与发根 3–5cm。" },
  { icon: Wind, title: "状态", text: "洗后 12 小时左右，不喷造型产品、不戴帽子。" },
];
</script>

<template>
  <div class="page photo">
    <PageHeader title="拍照检测" eyebrow="Step 01 · Scalp Photo" fallback="/home" />

    <div class="steps page-pad" aria-label="检测流程">
      <div class="step is-active"><i>1</i><span>拍照</span></div>
      <b></b>
      <div class="step"><i>2</i><span>问卷</span></div>
      <b></b>
      <div class="step"><i>3</i><span>报告</span></div>
    </div>

    <header class="photo-intro page-pad">
      <span class="eyebrow">Let your scalp speak</span>
      <h1 class="display">让头皮，先说话。</h1>
      <p>一张清晰的头顶分缝照，能帮小蜜多读懂一部分头皮信号。不拍也没关系，问卷同样可以生成报告。</p>
    </header>

    <!-- 取景框 -->
    <section class="page-pad">
      <div class="frame" :class="{ 'frame--filled': hasPhoto, 'frame--sample': photo?.isSample }">
        <template v-if="photo && !photo.isSample">
          <img class="frame__img" :src="photo.dataUrl" :alt="photo.name" />
        </template>
        <template v-else>
          <!-- 头皮分缝示意插画（空状态 / 示例照片共用） -->
          <svg class="frame__art" viewBox="0 0 360 250" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <defs>
              <linearGradient id="ph-bg" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stop-color="#FFF5EC" />
                <stop offset="0.55" stop-color="#FBE2D5" />
                <stop offset="1" stop-color="#F4CEBD" />
              </linearGradient>
              <radialGradient id="ph-glow" cx="50%" cy="36%" r="52%">
                <stop offset="0" stop-color="#FFFFFF" stop-opacity="0.9" />
                <stop offset="1" stop-color="#FFFFFF" stop-opacity="0" />
              </radialGradient>
              <linearGradient id="ph-hair-l" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stop-color="#6B422E" />
                <stop offset="0.55" stop-color="#4A2A1C" />
                <stop offset="1" stop-color="#2F1A11" />
              </linearGradient>
              <linearGradient id="ph-hair-r" x1="1" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#7A4C34" />
                <stop offset="0.55" stop-color="#4E2D1E" />
                <stop offset="1" stop-color="#2C180F" />
              </linearGradient>
              <linearGradient id="ph-scalp" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0" stop-color="#D8937B" />
                <stop offset="0.22" stop-color="#F4C2AC" />
                <stop offset="0.5" stop-color="#FAD6C3" />
                <stop offset="0.78" stop-color="#F1B9A2" />
                <stop offset="1" stop-color="#D48E76" />
              </linearGradient>
              <filter id="ph-soft" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="1.1" />
              </filter>
            </defs>
            <rect width="360" height="250" fill="url(#ph-bg)" />
            <ellipse cx="180" cy="92" rx="168" ry="116" fill="url(#ph-glow)" />

            <!-- 左侧头发 -->
            <path d="M-12 -6 C 62 2 132 34 162 88 C 180 122 184 172 172 256 L-12 256 Z" fill="url(#ph-hair-l)" />
            <!-- 右侧头发 -->
            <path d="M372 -6 C 298 2 228 34 198 88 C 180 122 176 172 188 256 L372 256 Z" fill="url(#ph-hair-r)" />

            <!-- 发丝纹理 -->
            <g stroke-linecap="round" fill="none">
              <path d="M128 2 C 92 60 74 140 72 252" stroke="#C99068" stroke-opacity="0.3" stroke-width="1.6" />
              <path d="M112 0 C 68 66 48 150 44 252" stroke="#E0B48D" stroke-opacity="0.22" stroke-width="1.2" />
              <path d="M146 10 C 118 70 104 156 102 252" stroke="#D9A57E" stroke-opacity="0.24" stroke-width="1.3" />
              <path d="M164 34 C 146 90 138 162 140 252" stroke="#8A583C" stroke-opacity="0.5" stroke-width="1.2" />
              <path d="M86 0 C 38 70 20 148 18 252" stroke="#B27A54" stroke-opacity="0.2" stroke-width="1.4" />
              <path d="M232 2 C 268 60 286 140 288 252" stroke="#D2A078" stroke-opacity="0.26" stroke-width="1.5" />
              <path d="M248 0 C 292 66 312 150 316 252" stroke="#E4BC96" stroke-opacity="0.2" stroke-width="1.2" />
              <path d="M214 10 C 242 70 256 156 258 252" stroke="#DCA982" stroke-opacity="0.24" stroke-width="1.3" />
              <path d="M196 34 C 214 90 222 162 220 252" stroke="#8A583C" stroke-opacity="0.5" stroke-width="1.2" />
              <path d="M274 0 C 322 70 340 148 342 252" stroke="#B27A54" stroke-opacity="0.18" stroke-width="1.4" />
            </g>

            <!-- 分缝头皮 -->
            <path d="M176 30 C 186 84 190 150 176 250 L 206 250 C 194 164 190 92 184 30 Z" fill="url(#ph-scalp)" />
            <path d="M178 30 C 187 84 191 150 178 250" stroke="#B7745C" stroke-opacity="0.45" stroke-width="1.4" />
            <path d="M184 30 C 190 92 194 164 206 250" stroke="#B7745C" stroke-opacity="0.4" stroke-width="1.4" />

            <!-- 毛囊点 -->
            <g fill="#8E4B38" opacity="0.55">
              <circle cx="182" cy="82" r="1.6" />
              <circle cx="188" cy="96" r="1.5" />
              <circle cx="180" cy="108" r="1.7" />
              <circle cx="190" cy="120" r="1.5" />
              <circle cx="183" cy="134" r="1.7" />
              <circle cx="192" cy="146" r="1.5" />
              <circle cx="184" cy="160" r="1.6" />
              <circle cx="194" cy="174" r="1.6" />
              <circle cx="186" cy="190" r="1.5" />
              <circle cx="196" cy="202" r="1.5" />
            </g>

            <!-- 边缘碎发 -->
            <g stroke="#3B2115" stroke-linecap="round" fill="none" opacity="0.7">
              <path d="M178 44 C 168 40 160 46 156 54" stroke-width="1.6" />
              <path d="M186 38 C 198 32 208 36 214 44" stroke-width="1.6" />
              <path d="M174 246 C 162 238 152 244 146 252" stroke-width="1.4" />
            </g>
            <rect width="360" height="250" fill="none" stroke="#7A4B33" stroke-opacity="0.08" stroke-width="2" />
          </svg>

          <div class="frame__overlay">
            <span class="corner corner--tl"></span>
            <span class="corner corner--tr"></span>
            <span class="corner corner--bl"></span>
            <span class="corner corner--br"></span>
            <span v-if="!hasPhoto" class="frame__hint">
              <Sparkles :size="13" :stroke-width="2" />
              将分缝对准取景框中央
            </span>
            <span v-else class="frame__hint frame__hint--ok">示例照片 · 仅供演示流程</span>
          </div>
        </template>

        <div v-if="hasPhoto" class="frame__scan" aria-hidden="true"></div>

        <div v-if="hasPhoto && photo" class="frame__meta">
          <span class="frame__quality"><Check :size="11" :stroke-width="2.6" /> {{ photo.qualityLabel }}</span>
          <button type="button" class="frame__remove" aria-label="移除照片" @click="removePhoto">重选</button>
        </div>
      </div>

      <input ref="cameraInput" class="sr-only" type="file" accept="image/*" capture="environment" @change="onFileChange" />
      <input ref="galleryInput" class="sr-only" type="file" accept="image/*" @change="onFileChange" />
    </section>

    <!-- 同意授权 -->
    <section class="page-pad">
      <div class="consent" :class="{ 'is-shake': shake }" role="checkbox" :aria-checked="consent" tabindex="0" @click="consent = !consent" @keydown.space.prevent="consent = !consent">
        <span class="consent__box" :class="{ 'is-on': consent }">
          <Check v-if="consent" :size="13" :stroke-width="3" />
        </span>
        <p v-if="api.mode === 'mock'">
          我已知悉：当前为演示模式，照片仅保存在本机内存、不会上传，报告由规则演示生成，不进行真实 AI 分析。
          <button type="button" class="consent__link" @click.stop="privacyOpen = true">查看说明</button>
        </p>
        <p v-else>
          我同意将照片仅用于本次 AI 发质分析，原图 <b>30 天内自动删除</b>，可随时撤回授权。
          <button type="button" class="consent__link" @click.stop="privacyOpen = true">查看说明</button>
        </p>
      </div>
    </section>

    <!-- 操作 -->
    <section class="photo-actions page-pad">
      <button type="button" class="btn btn--dark photo-actions__main" @click="triggerCamera">
        <Camera :size="18" :stroke-width="2" />
        {{ hasPhoto ? "重新拍照" : "拍照" }}
      </button>
      <button type="button" class="btn btn--ghost" @click="triggerGallery">
        <ImageIcon :size="17" :stroke-width="1.9" />
        从相册选
      </button>
    </section>

    <div class="photo-secondary page-pad">
      <button type="button" class="photo-textbtn" @click="useSample">
        <Sparkles :size="13" :stroke-width="2" />
        使用示例照片体验
      </button>
      <span></span>
      <button type="button" class="photo-textbtn photo-textbtn--skip" @click="skip">跳过照片，仅做问卷</button>
    </div>

    <!-- 下一步 -->
    <div class="photo-next page-pad">
      <button
        type="button"
        class="btn btn--primary btn--block btn--lg"
        :disabled="nextDisabled"
        :aria-disabled="nextDisabled"
        :aria-describedby="nextDisabled ? 'photo-next-reason' : undefined"
        @click="next"
      >
        下一步 · 回答 8 道小题
        <span class="photo-next__arrow">→</span>
      </button>
      <p v-if="nextDisabled" id="photo-next-reason" class="photo-next__reason">
        <LockIcon :size="12" :stroke-width="2" />
        {{ nextBlockedReason }}
      </p>
      <p class="photo-next__note"><ShieldCheck :size="12" :stroke-width="2" /> 照片分析为辅助参考，不用于疾病诊断</p>
    </div>

    <!-- 拍摄提示 -->
    <section class="page-pad tips">
      <div class="tips__head">
        <span class="eyebrow">Shooting guide</span>
        <span class="tips__secure"><LockIcon :size="12" :stroke-width="2" /> 照片仅用于本次分析</span>
      </div>
      <div class="tips__grid">
        <div v-for="tip in guideTips" :key="tip.title" class="tip">
          <span class="tip__icon"><component :is="tip.icon" :size="16" :stroke-width="1.9" /></span>
          <b>{{ tip.title }}</b>
          <p>{{ tip.text }}</p>
        </div>
      </div>
    </section>

    <SheetModal v-model="privacyOpen" title="照片与隐私说明" sub="你的照片，只为你这一次分析服务">
      <div class="privacy">
        <div class="privacy__item">
          <b>01 · 用途</b>
          <p>照片仅用于评估头皮可见状态（出油、可见头屑、发根密度等），与八题问卷一起生成护理建议，不用于疾病诊断。</p>
        </div>
        <div class="privacy__item">
          <b>02 · 存储与删除</b>
          <p v-if="api.mode === 'mock'">当前为演示模式：照片不会上传，只保存在本机内存，随页面关闭清除，不涉及服务器存储与删除期限；报告仅依据问卷答案由内置规则演示生成，不读取照片内容。</p>
          <p v-else>原始照片默认在 30 天内自动删除；报告只保留结构化结论，不包含原始照片。分析完成后，本地预览也会随页面关闭清除。</p>
        </div>
        <div class="privacy__item">
          <b>03 · 你的权利</b>
          <p>你可以随时跳过照片，仅用问卷生成报告；也可以在「个人中心 → 隐私与授权」中撤回同意或申请删除全部数据。</p>
        </div>
        <div class="privacy__item">
          <b>04 · 安全提示</b>
          <p>若头皮出现明显红斑、破损、渗液、疼痛或突然大量脱发，请直接前往医院皮肤科，不要依赖洗护建议。</p>
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn btn--dark btn--block" @click="privacyOpen = false; consent = true">我已了解并同意</button>
      </template>
    </SheetModal>
  </div>
</template>

<style scoped>
.photo {
  padding-bottom: 36px;
}

.steps {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-top: 4px;
  margin-bottom: 18px;
}

.step {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
  font-size: 11px;
  color: var(--muted);
  font-weight: 500;
  white-space: nowrap;
}

.step i {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--surface-3);
  border: 1px solid var(--line);
  font-style: normal;
  font-family: var(--font-num);
  font-size: 10px;
  color: var(--muted);
}

.step.is-active {
  color: var(--ink);
  font-weight: 700;
}

.step.is-active i {
  background: var(--espresso);
  border-color: var(--espresso);
  color: var(--hb-accent-soft);
}

.steps b {
  flex: 1;
  height: 1px;
  background: var(--line-strong);
}

.photo-intro {
  margin-bottom: 16px;
}

.photo-intro h1 {
  margin-top: 8px;
  font-size: clamp(28px, 7.8vw, 33px);
  line-height: 1.26;
}

.photo-intro p {
  margin-top: 9px;
  max-width: 318px;
  font-size: 12.3px;
  line-height: 1.72;
  color: var(--ink-3);
  text-wrap: pretty;
}

/* 取景框 */
.frame {
  position: relative;
  height: 228px;
  border-radius: 28px;
  overflow: hidden;
  background: var(--hb-gradient-warm);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 26px 46px -30px rgba(130, 74, 42, 0.5);
  isolation: isolate;
}

.frame__art,
.frame__img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.frame__art {
  opacity: 0.94;
}

.frame--filled .frame__art {
  filter: saturate(1.04) brightness(1.02);
}

.frame--sample .frame__art {
  transform: scale(1.04);
}

.frame__overlay {
  position: absolute;
  inset: 14px;
  z-index: 2;
  pointer-events: none;
}

.corner {
  position: absolute;
  width: 22px;
  height: 22px;
  border-color: rgba(255, 253, 247, 0.92);
  border-style: solid;
  border-width: 0;
  filter: drop-shadow(0 1px 3px rgba(60, 30, 15, 0.25));
}

.corner--tl {
  top: 0;
  left: 0;
  border-top-width: 2.5px;
  border-left-width: 2.5px;
  border-top-left-radius: 10px;
}

.corner--tr {
  top: 0;
  right: 0;
  border-top-width: 2.5px;
  border-right-width: 2.5px;
  border-top-right-radius: 10px;
}

.corner--bl {
  bottom: 0;
  left: 0;
  border-bottom-width: 2.5px;
  border-left-width: 2.5px;
  border-bottom-left-radius: 10px;
}

.corner--br {
  bottom: 0;
  right: 0;
  border-bottom-width: 2.5px;
  border-right-width: 2.5px;
  border-bottom-right-radius: 10px;
}

.frame__hint {
  position: absolute;
  left: 50%;
  bottom: 2px;
  transform: translateX(-50%);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 12px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.7);
  color: var(--hb-bg);
  font-size: 10.5px;
  font-weight: 500;
  white-space: nowrap;
  backdrop-filter: blur(8px);
}

.frame__hint--ok {
  color: var(--hb-accent-soft);
}

.frame__scan {
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 42%;
  z-index: 1;
  background: linear-gradient(180deg, rgba(255, 250, 240, 0) 0%, rgba(255, 248, 235, 0.24) 72%, rgba(255, 248, 235, 0.85) 99%, rgba(255, 248, 235, 0) 100%);
  animation: scan 2.8s ease-in-out infinite;
  pointer-events: none;
}

@keyframes scan {
  0% {
    transform: translateY(-40%);
    opacity: 0;
  }
  15% {
    opacity: 0.9;
  }
  85% {
    opacity: 0.9;
  }
  100% {
    transform: translateY(250%);
    opacity: 0;
  }
}

.frame__meta {
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: 12px;
  z-index: 3;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.frame__quality {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 10px;
  border-radius: 999px;
  background: rgba(255, 251, 244, 0.9);
  color: var(--sage-deep);
  font-size: 10px;
  font-weight: 600;
  white-space: nowrap;
  backdrop-filter: blur(8px);
  box-shadow: 0 6px 14px -10px rgba(60, 30, 15, 0.4);
}

.frame__remove {
  padding: 6px 11px;
  border-radius: 999px;
  background: rgba(44, 26, 17, 0.72);
  color: var(--hb-bg);
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
  backdrop-filter: blur(8px);
}

/* 同意授权 */
.consent {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 13px;
  padding: 11px 13px;
  border-radius: 16px;
  background: rgba(255, 253, 249, 0.75);
  border: 1px solid var(--line);
  cursor: pointer;
  user-select: none;
}

.consent.is-shake {
  animation: shake 0.4s ease;
}

@keyframes shake {
  0%,
  100% {
    transform: translateX(0);
  }
  25% {
    transform: translateX(-4px);
  }
  50% {
    transform: translateX(4px);
  }
  75% {
    transform: translateX(-2px);
  }
}

.consent__box {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  margin-top: 1px;
  border-radius: 6px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: var(--hb-bg);
  flex-shrink: 0;
  transition: all 0.18s ease;
}

.consent__box.is-on {
  background: var(--rose);
  border-color: var(--rose);
}

.consent p {
  flex: 1;
  font-size: 11px;
  line-height: 1.65;
  color: var(--ink-3);
}

.consent b {
  color: var(--ink);
  font-weight: 600;
}

.consent__link {
  display: inline;
  color: var(--rose-deep);
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 2px;
  white-space: nowrap;
}

/* 操作按钮 */
.photo-actions {
  display: grid;
  grid-template-columns: minmax(0, 1.14fr) minmax(0, 0.86fr);
  gap: 10px;
  margin-top: 14px;
}

.photo-actions__main {
  min-height: 50px;
}

.photo-actions .btn {
  min-height: 50px;
  padding: 0 12px;
  gap: 6px;
  font-size: 14px;
}

.photo-secondary {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin-top: 12px;
}

.photo-secondary > span {
  width: 1px;
  height: 10px;
  background: var(--line-strong);
}

.photo-textbtn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 2px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--honey-deep);
  white-space: nowrap;
}

.photo-textbtn--skip {
  color: var(--ink-3);
  font-weight: 500;
}

/* 拍摄提示 */
.tips {
  margin-top: 22px;
}

.tips__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.tips__secure {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10px;
  color: var(--muted);
  white-space: nowrap;
}

.tips__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.tip {
  padding: 11px 10px 12px;
  border-radius: 18px;
  background: rgba(255, 253, 249, 0.82);
  border: 1px solid var(--line);
}

.tip__icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 10px;
  background: var(--honey-soft);
  color: var(--honey-deep);
  margin-bottom: 8px;
}

.tip b {
  display: block;
  font-family: var(--font-serif);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

.tip p {
  margin-top: 4px;
  font-size: 10px;
  line-height: 1.6;
  color: var(--muted);
  text-wrap: pretty;
}

/* 下一步 */
.photo-next {
  margin-top: 20px;
}

.photo-next .btn {
  gap: 8px;
}

.photo-next__arrow {
  display: inline-block;
  transform: translateY(-0.5px);
  font-family: var(--font-num);
  font-size: 17px;
}

/* 禁用原因：必须可见，不允许只有灰按钮 */
.photo-next__reason {
  display: flex;
  align-items: flex-start;
  justify-content: center;
  gap: 5px;
  margin-top: 9px;
  padding: 8px 11px;
  border-radius: var(--hb-radius-md);
  background: var(--hb-warning-soft);
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--hb-warning-ink);
  text-align: left;
  white-space: normal;
}

.photo-next__reason svg {
  flex-shrink: 0;
  margin-top: 2px;
}

.photo-next__note {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  margin-top: 9px;
  font-size: 10px;
  color: var(--faint);
  white-space: nowrap;
}

/* 隐私弹层 */
.privacy {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.privacy__item {
  padding: 12px 13px;
  border-radius: 16px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.privacy__item b {
  display: block;
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  margin-bottom: 4px;
}

.privacy__item p {
  font-size: 11.8px;
  line-height: 1.72;
  color: var(--ink-3);
}
</style>
