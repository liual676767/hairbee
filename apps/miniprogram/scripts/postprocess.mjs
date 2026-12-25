/**
 * 对 convert-web.mjs 的输出做小程序专项适配（SVG 资源化、原生媒体选择、图标着色、分享/滚动等）。
 * 运行顺序：node scripts/convert-web.mjs && node scripts/postprocess.mjs && node scripts/gen-assets.mjs
 */
import fs from "node:fs";
import path from "node:path";

const SRC = path.resolve("src");
const ROUTE_FILE = {
  "views/HomeView.vue": "pages/home/index.vue",
  "views/ProductsView.vue": "pages/products/index.vue",
  "views/ReportView.vue": "pages/report/index.vue",
  "views/ProfileView.vue": "pages/profile/index.vue",
  "views/PhotoView.vue": "pages/detect/photo.vue",
  "views/QuizView.vue": "pages/detect/quiz.vue",
  "views/AnalyzingView.vue": "pages/detect/analyzing.vue",
  "views/ProductDetailView.vue": "pages/product-detail/index.vue",
  "views/IngredientsView.vue": "pages/ingredients/index.vue",
  "views/AdvisorView.vue": "pages/advisor/index.vue",
  "views/CheckinView.vue": "pages/checkin/index.vue",
  "views/HistoryView.vue": "pages/history/index.vue",
};
const resolve = (p) => path.join(SRC, ROUTE_FILE[p] ?? p);
const read = (p) => fs.readFileSync(resolve(p), "utf8");
const write = (p, s) => fs.writeFileSync(resolve(p), s, "utf8");
const replaceExact = (p, from, to) => {
  let s = read(p);
  if (!s.includes(from)) throw new Error(`Patch target not found in ${p}: ${from.slice(0, 80)}`);
  s = s.replace(from, to);
  write(p, s);
};
const replaceRegex = (p, re, to) => {
  let s = read(p);
  if (!re.test(s)) throw new Error(`Patch regex not found in ${p}: ${re}`);
  s = s.replace(re, to);
  write(p, s);
};
const colorIcon = (p, name, size, color) => {
  replaceRegex(
    p,
    new RegExp(`(<HbIcon name="${name}"[^>]*?:size="${size}"[^>]*?)(/?>)`),
    (_, head, tail) => `${head.replace(/\s+$/, "")} color="${color}" ${tail}`,
  );
};

/* ---------- components ---------- */
// BeeAvatar：本地图片路径与裁切模式
replaceExact("components/BeeAvatar.vue", 'src="/assets/bee.png"', 'src="/static/assets/bee.png"');
replaceExact("components/BeeAvatar.vue", 'mode="aspectFit"', 'mode="aspectFill"');

// ProductVisual：动态 SVG 已预渲染为 6 张本地 PNG
write("components/ProductVisual.vue", `<script setup lang="ts">
import type { Product } from "@/types";

withDefaults(
  defineProps<{
    product: Product;
    variant?: "card" | "hero" | "mini";
  }>(),
  { variant: "card" },
);
</script>

<template>
  <view class="pv" :class="\`pv--\${variant}\`">
    <view class="pv__halo"></view>
    <view v-if="variant === 'hero'" class="pv__ring"></view>
    <image class="pv__bottle" :src="\`/static/products/\${product.id}.png\`" mode="aspectFit" />
  </view>
</template>

<style scoped>
.pv {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  overflow: hidden;
  border-radius: inherit;
  background: linear-gradient(152deg, #F7ECE4 0%, #EBD8CC 100%);
}
.pv__halo {
  position: absolute;
  top: 9%;
  left: 12%;
  width: 76%;
  aspect-ratio: 1;
  border-radius: 50%;
  background: radial-gradient(circle at 50% 46%, rgba(255, 250, 240, 0.9) 0%, rgba(255, 255, 255, 0) 68%);
  z-index: 0;
}
.pv__ring {
  position: absolute;
  top: 4%;
  left: 5%;
  width: 90%;
  aspect-ratio: 1;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.55);
  z-index: 0;
}
.pv__bottle {
  position: relative;
  z-index: 1;
  width: 86%;
  height: 92%;
}
.pv--card .pv__bottle { width: 90%; height: 94%; }
.pv--hero .pv__bottle { width: 76%; height: 88%; }
.pv--mini .pv__bottle { width: 88%; height: 94%; }
</style>
`);

// ScoreRing：以 CSS conic-gradient 替代 SVG，保留渐变与动画
write("components/ScoreRing.vue", `<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = withDefaults(
  defineProps<{
    score: number;
    size?: number;
    stroke?: number;
    tone?: "rose" | "honey" | "cream" | "sage";
    duration?: number;
    track?: string;
  }>(),
  { size: 112, stroke: 8, tone: "rose", duration: 950, track: "rgba(70, 42, 24, 0.08)" },
);

const display = ref(0);
let timer: ReturnType<typeof setInterval> | null = null;

const gradient = computed(() => {
  switch (props.tone) {
    case "honey": return ["#F7D488", "#E09A2F"];
    case "cream": return ["#FFF3DC", "#F3BE6B"];
    case "sage": return ["#9CC3A5", "#4E7E62"];
    default: return ["#F29A6A", "#D9556A"];
  }
});

const ringStyle = computed(() => ({
  width: \`\${props.size}px\`,
  height: \`\${props.size}px\`,
  background: \`conic-gradient(from -90deg, \${gradient.value[0]} 0%, \${gradient.value[1]} \${display.value}%, \${props.track} \${display.value}% 100%)\`,
}));
const innerStyle = computed(() => ({
  inset: \`\${props.stroke}px\`,
  backgroundColor: props.tone === "cream" ? "#3A2B2C" : "#FFFDFB",
}));

const animate = () => {
  if (timer) clearInterval(timer);
  const target = Math.max(0, Math.min(100, props.score));
  const start = Date.now();
  timer = setInterval(() => {
    const progress = Math.min(1, (Date.now() - start) / Math.max(1, props.duration));
    const eased = 1 - Math.pow(1 - progress, 3);
    display.value = Math.round(target * eased);
    if (progress >= 1 && timer) { clearInterval(timer); timer = null; }
  }, 24);
};

onMounted(animate);
watch(() => props.score, animate);
onBeforeUnmount(() => { if (timer) clearInterval(timer); });
</script>

<template>
  <view class="ring" :style="ringStyle">
    <view class="ring__inner" :style="innerStyle">
      <slot :display="display">
        <text class="ring__value num">{{ display }}</text>
      </slot>
    </view>
  </view>
</template>

<style scoped>
.ring {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  border-radius: 50%;
}
.ring__inner {
  position: absolute;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  border-radius: 50%;
  text-align: center;
}
.ring__value {
  font-size: 30px;
  font-weight: 700;
  line-height: 1;
  color: var(--ink);
}
</style>
`);

// PageHeader：返回判定改用页面栈
replaceExact(
  "components/PageHeader.vue",
  `  if (window.history.state && window.history.state.back) {
    router.back();
  } else {
    router.replace(props.fallback);
  }`,
  `  if (getCurrentPages().length > 1) {
    router.back();
  } else {
    router.replace(props.fallback);
  }`,
);

// SheetModal：去除键盘监听与滚动锁
replaceExact(
  "components/SheetModal.vue",
  `import { onBeforeUnmount, watch } from "vue";


const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title?: string;
    sub?: string;
    tall?: boolean;
  }>(),
  { title: "", sub: "", tall: false },
);

const emit = defineEmits<{ (e: "update:modelValue", value: boolean): void }>();

const close = () => emit("update:modelValue", false);

const onKeydown = (event: Event) => {
  if (event.key === "Escape") close();
};

watch(
  () => props.modelValue,
  (open) => {
    if (typeof document === "undefined") return;
    document.documentElement.style.overflow = open ? "hidden" : "";
    if (open) window.addEventListener("keydown", onKeydown);
    else window.removeEventListener("keydown", onKeydown);
  },
);

onBeforeUnmount(() => {
  if (typeof document !== "undefined") document.documentElement.style.overflow = "";
  window.removeEventListener("keydown", onKeydown);
});`,
  `const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title?: string;
    sub?: string;
    tall?: boolean;
  }>(),
  { title: "", sub: "", tall: false },
);

const emit = defineEmits<{ (e: "update:modelValue", value: boolean): void }>();
const close = () => emit("update:modelValue", false);`,
);
replaceExact("components/SheetModal.vue", '<view class="sheet" :class="{ \'sheet--tall\': tall }">', '<view class="sheet" :class="{ \'sheet--tall\': tall }" @tap.stop>');
replaceRegex("components/SheetModal.vue", /<HbIcon name="x" :size="18"[^>]*\/>/, '<HbIcon name="x" :size="18" color="ink2" />');
replaceRegex("components/SheetModal.vue", /\.sheet-enter-active[\s\S]*?(?=<\/style>)/, "");

// ToastHost：图标着色（本地 PNG 无法继承 CSS color）
replaceRegex("components/ToastHost.vue", /<HbIcon name="check"([^>]*)>/, '<HbIcon name="check"$1 color="honeylight" />');
replaceRegex("components/ToastHost.vue", /<HbIcon name="triangle-alert"([^>]*)>/, '<HbIcon name="triangle-alert"$1 color="warn" />');
replaceRegex("components/ToastHost.vue", /<HbIcon name="info"([^>]*)>/, '<HbIcon name="info"$1 color="honeylight" />');
replaceRegex("components/ToastHost.vue", /\.toast svg\s*\{[^}]*\}\s*\.toast--warn svg\s*\{[^}]*\}/, "");

/* ---------- views：装饰 SVG 转本地 PNG ---------- */
const replaceSvgWithImage = (file, classMarker, src) => {
  let s = read(file);
  const start = s.indexOf(`<svg class="${classMarker}"`);
  if (start < 0) throw new Error(`SVG marker not found in ${file}: ${classMarker}`);
  const end = s.indexOf("</svg>", start);
  if (end < 0) throw new Error(`SVG close not found in ${file}: ${classMarker}`);
  s = s.slice(0, start) + `<image class="${classMarker}" src="${src}" mode="aspectFit" />` + s.slice(end + 6);
  write(file, s);
};
replaceSvgWithImage("views/HomeView.vue", "hero__comb", "/static/icons/decor-comb-white.png");
replaceSvgWithImage("views/HomeView.vue", "hero__underline", "/static/icons/decor-underline.png");
replaceSvgWithImage("views/HomeView.vue", "plan__comb", "/static/icons/decor-comb-white.png");
replaceSvgWithImage("views/AnalyzingView.vue", "analyzing__comb", "/static/icons/decor-comb-rose.png");
replaceSvgWithImage("views/CheckinView.vue", "hero__comb", "/static/icons/decor-comb-white.png");
replaceSvgWithImage("views/ProfileView.vue", "mcard__comb", "/static/icons/decor-comb-white.png");
replaceSvgWithImage("views/ReportView.vue", "hero-card__comb", "/static/icons/decor-comb-white.png");

// HomeView：图标着色
replaceExact("views/ProfileView.vue", 'src="/assets/logo-full.png"', 'src="/static/assets/logo-full.png"');
colorIcon("views/HomeView.vue", "arrow-right", 15, "cream");
colorIcon("views/HomeView.vue", "arrow-up-right", 15, "cream");

// ProfileView：分享改为剪贴板
replaceRegex(
  "views/ProfileView.vue",
  /  if \(navigator\.share\) \{[\s\S]*?\n  \}\n  copyText\(text,/,
  `  copyText(text,`,
);

// ReportView：分享改为剪贴板
replaceRegex(
  "views/ReportView.vue",
  /  const data = \{ title: "发小蜜 · 我的发质报告"[^}]*\};\n  if \(navigator\.share\) \{[\s\S]*?\n  \}\n/,
  "",
);

// HistoryView：趋势 SVG 改为 CSS 柱状趋势图
replaceRegex(
  "views/HistoryView.vue",
  /            <svg viewBox="0 0 320 150">[\s\S]*?<\/svg>/,
  `            <view class="trend__bars">
              <view v-for="(point, index) in chart.points" :key="point.id" class="trend__bar-col">
                <text v-if="index === chart.points.length - 1" class="trend__score">{{ point.score }}</text>
                <view class="trend__bar-track">
                  <view
                    class="trend__bar"
                    :class="{ 'is-last': index === chart.points.length - 1 }"
                    :style="{ height: Math.max(8, Math.min(100, (point.score - 40) * 1.5 + 12)) + '%' }"
                  ></view>
                </view>
                <text class="trend__x">{{ point.label }}</text>
              </view>
            </view>`,
);
replaceRegex("views/HistoryView.vue", /\.trend__chart svg\s*\{[^}]*\}/, `.trend__bars { display: flex; align-items: flex-end; justify-content: space-around; height: 130px; padding: 12px 4px 0; }
.trend__bar-col { display: flex; flex: 1; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; gap: 4px; }
.trend__bar-track { display: flex; flex: 1; align-items: flex-end; width: 18px; border-radius: 9px; background: rgba(70, 42, 24, 0.06); overflow: hidden; }
.trend__bar { width: 100%; border-radius: 9px; background: linear-gradient(180deg, #e8b05c 0%, #e26f68 60%, #d9556a 100%); }
.trend__bar.is-last { box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.16); }`);

// AdvisorView：动态图标 -> HbIcon；滚动 -> pageScrollTo
replaceRegex(
  "views/AdvisorView.vue",
  /const starters = \[[\s\S]*?\n\];/,
  `const starters = [
  { title: "读懂我的报告", q: "我的得分是怎么来的？", icon: "file-text", tone: "honey" },
  { title: "搞懂一个成分", q: "水杨酸适合我吗？", icon: "flask-conical", tone: "sage" },
  { title: "排好一周洗护", q: "帮我安排这周的洗护", icon: "calendar-days", tone: "rose" },
];`,
);
replaceExact("views/AdvisorView.vue", '<component :is="item.icon" :size="17" :stroke-width="1.9" />', '<HbIcon :name="item.icon" :size="17" :color="item.tone === \'honey\' ? \'honey\' : item.tone === \'sage\' ? \'sage\' : \'rose\'" />');
replaceExact(
  "views/AdvisorView.vue",
  `  anchor.value?.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block: "end" });`,
  `  uni.pageScrollTo({ scrollTop: 999999, duration: smooth ? 220 : 0 });`,
);
replaceExact("views/AdvisorView.vue", `    inputRef.value?.focus();\n`, "");
replaceExact("views/AdvisorView.vue", '<view class="composer__bar" @submit.prevent="send()">', '<view class="composer__bar">');
replaceExact(
  "views/AdvisorView.vue",
  `          placeholder="问小蜜：头皮出油快怎么办？"
        />`,
  `          placeholder="问小蜜：头皮出油快怎么办？"
          @confirm="send()"
        />`,
);
replaceExact("views/AdvisorView.vue", '<view class="composer__send" :disabled="!draft.trim() || typing">', '<view class="composer__send" :class="{ \'is-disabled\': !draft.trim() || typing }" @tap="send()">');

// PhotoView：原生拍照/相册 + 示例插画本地化
replaceRegex(
  "views/PhotoView.vue",
  /const cameraInput = ref<any \| null>\(null\);\nconst galleryInput = ref<any \| null>\(null\);/,
  "",
);
replaceRegex(
  "views/PhotoView.vue",
  /const triggerCamera = \(\) => cameraInput\.value\?\.click\(\);\nconst triggerGallery = \(\) => galleryInput\.value\?\.click\(\);[\s\S]*?const onFileChange = \(event: Event\) => \{[\s\S]*?\n\};/,
  `const triggerCamera = () => choosePhoto(["camera"]);
const triggerGallery = () => choosePhoto(["album"]);

const choosePhoto = (sourceType: string[]) => {
  uni.chooseMedia({
    count: 1,
    mediaType: ["image"],
    sourceType: sourceType as any,
    success: (res) => {
      const file = res.tempFiles[0];
      if (!file) return;
      const sizeKB = Math.round(file.size / 1024);
      const ext = file.tempFilePath.split(".").pop()?.toLowerCase() || "jpg";
      try {
        const data = uni.getFileSystemManager().readFileSync(file.tempFilePath, "base64");
        setPhoto({
          name: \`photo.\${ext}\`,
          dataUrl: \`data:image/\${ext === "png" ? "png" : "jpeg"};base64,\${data}\`,
          isSample: false,
          quality: sizeKB > 120 ? "good" : "fair",
          qualityLabel: sizeKB > 120 ? "图像清晰 · 可用于辅助分析" : "图片偏小 · 将结合问卷综合判断",
          sizeKB,
        });
        toast("照片已载入，仅保存在本机内存", "success");
      } catch {
        setPhoto({
          name: "photo.jpg",
          dataUrl: file.tempFilePath,
          isSample: false,
          quality: "good",
          qualityLabel: "图像清晰 · 可用于辅助分析",
          sizeKB,
        });
        toast("照片已载入，仅保存在本机内存", "success");
      }
    },
    fail: () => {},
  });
};`,
);
replaceSvgWithImage("views/PhotoView.vue", "frame__art", "/static/assets/sample-scalp.png");
replaceRegex("views/PhotoView.vue", /<image class="frame__img"[^>]*\/>/, '<image class="frame__img" :src="photo.dataUrl" mode="aspectFill" />');
replaceRegex("views/PhotoView.vue", /\s*<input ref="cameraInput"[\s\S]*?@change="onFileChange" \/>/g, "");
replaceExact("views/PhotoView.vue", '<view class="consent" :class="{ \'is-shake\': shake }" tabindex="0" @tap="consent = !consent" @keydown.space.prevent="consent = !consent">', '<view class="consent" :class="{ \'is-shake\': shake }" @tap="consent = !consent">');
replaceRegex(
  "views/PhotoView.vue",
  /const guideTips = \[[\s\S]*?\n\];/,
  `const guideTips = [
  { icon: "sun", title: "光线", text: "自然光或明亮室内光，避免逆光与顶光阴影。" },
  { icon: "user-round", title: "角度", text: "低头 45°，露出头顶分缝与发根 3–5cm。" },
  { icon: "wind", title: "状态", text: "洗后 12 小时左右，不喷造型产品、不戴帽子。" },
];`,
);
replaceExact("views/PhotoView.vue", '<component :is="tip.icon" :size="16" :stroke-width="1.9" />', '<HbIcon :name="tip.icon" :size="16" color="ink" />');
colorIcon("views/PhotoView.vue", "camera", 18, "cream");
colorIcon("views/PhotoView.vue", "check", 13, "cream");
colorIcon("views/PhotoView.vue", "check", 11, "sage");

console.log("postprocess done");
