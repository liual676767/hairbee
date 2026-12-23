/**
 * 将 apps/web（Vue3 H5）源码转换为 apps/miniprogram（uni-app mp-weixin）源码。
 * 转换范围：模板标签、图标、路由、浏览器 API、WXSS 兼容规则。
 * 运行：node scripts/convert-web.mjs
 */
import fs from "node:fs";
import path from "node:path";

const WEB = path.resolve("../web/src");
const MP = path.resolve("src");

const pascalToKebab = (name) =>
  name.replace(/([a-z0-9])([A-Z])/g, "$1-$2").replace(/([A-Z])([A-Z][a-z])/g, "$1-$2").toLowerCase();

const BLOCK_TAGS = "div|section|header|footer|main|nav|article|aside|figure|p|h1|h2|h3|h4|h5|h6|ul|ol|li|form|button|figcaption|dl|dt|dd";
const INLINE_TAGS = "span|b|strong|em|i|small|code|abbr|mark|time|label";

const LUCIDE_COMPONENTS = new Set([
  "ArrowDownWideNarrow", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowUpRight",
  "Award", "BadgeCheck", "Bell", "BookOpen", "Bookmark", "CalendarCheck", "CalendarDays",
  "Camera", "Check", "CheckCircle2", "ChevronDown", "ChevronLeft", "ChevronRight",
  "Copy", "Crown", "Download", "FileText", "Flame", "FlaskConical", "Gift", "Heart",
  "Home", "ImageIcon", "Info", "LayoutGrid", "Leaf", "Lock", "LockIcon",
  "MessageCircle", "MessageSquareText", "RefreshCw", "RotateCcw", "ScanLine", "Search",
  "Settings", "Share2", "ShieldCheck", "ShoppingBag", "Smartphone", "Sparkles", "Star",
  "Ticket", "Trash2", "TrendingUp", "TriangleAlert", "UserRound", "X",
]);

const LOCAL_COMPONENTS = new Set([
  "BeeAvatar", "PageHeader", "ProductCard", "ProductVisual", "ScoreRing",
  "SectionHead", "SheetModal", "ToastHost", "HbIcon",
]);

function convertScript(code, file) {
  let s = code;
  // 路由导入
  s = s.replace(/import\s*\{([^}]*)\}\s*from\s*["']vue-router["'];?/g, (_, names) => {
    if (names.includes("useRoute") && names.includes("useRouter")) return 'import { useRoute, useRouter } from "@/router";';
    if (names.includes("useRoute")) return 'import { useRoute } from "@/router";';
    return 'import { useRouter } from "@/router";';
  });
  // lucide 图标导入 -> HbIcon
  s = s.replace(/import\s*\{[^}]*\}\s*from\s*["']lucide-vue-next["'];?/g, "");
  // 浏览器 API 替换
  s = s.replace(/\bwindow\.(setTimeout|clearTimeout|setInterval|clearInterval)\b/g, "$1");
  s = s.replace(/\bwindow\.scrollTo\([^)]*\)/g, "uni.pageScrollTo({ scrollTop: 0, duration: 0 })");
  s = s.replace(/\bwindow\.location\.href\b/g, '"发小蜜 HairBee 演示版"');
  s = s.replace(/\bwindow\.localStorage\.getItem\(([^)]+)\)/g, "uni.getStorageSync($1)");
  s = s.replace(/\bwindow\.localStorage\.setItem\(([^,]+),\s*([^)]+)\)/g, "uni.setStorageSync($1, $2)");
  s = s.replace(/\bnavigator\.clipboard\.writeText\(([^)]+)\)/g, "uni.setClipboardData({ data: $1 })");
  s = s.replace(/\bperformance\.now\(\)/g, "Date.now()");
  s = s.replace(/\brequestAnimationFrame\(([^)]+)\)/g, "setTimeout($1, 16)");
  s = s.replace(/\bcancelAnimationFrame\(/g, "clearTimeout(");
  s = s.replace(/\bHTMLInputElement\b|\bHTMLElement\b/g, "any");
  s = s.replace(/\bKeyboardEvent\b|\bMouseEvent\b/g, "Event");
  // 每个页面注入 ToastHost（小程序 App.vue 模板不渲染页面容器）
  if (file.endsWith("View.vue")) {
    s = 'import ToastHost from "@/components/ToastHost.vue";\n' + s;
  }
  return s;
}

function convertTemplate(tpl, file) {
  let s = tpl;
  // 移除 Transition / TransitionGroup / Teleport 包裹
  s = s.replace(/<(?:Transition|TransitionGroup|Teleport)\b[^>]*>/g, "");
  s = s.replace(/<\/(?:Transition|TransitionGroup|Teleport)>/g, "");
  // 无障碍与 HTML 专有属性
  s = s.replace(/\s*:?aria-[a-zA-Z-]+(?:="[^"]*"|:="[^"]*")?/g, "");
  s = s.replace(/\s*role="[^"]*"/g, "");
  s = s.replace(/\s*draggable="[^"]*"/g, "");
  s = s.replace(/\s*type="button"/g, "");
  // 图标组件 -> HbIcon
  s = s.replace(/<([A-Z][A-Za-z0-9]*)\b([^>]*?)\/?>/g, (full, tag, attrs) => {
    if (!LUCIDE_COMPONENTS.has(tag)) return full;
    const selfClose = full.endsWith("/>");
    let a = attrs;
    a = a.replace(/:stroke-width="[^"]*"/g, "").replace(/stroke-width="[^"]*"/g, "");
    a = a.replace(/\s*:fill="([^"]+)\?\s*'currentColor'\s*:\s*'none'"/g, ' :filled="$1"');
    a = a.replace(/\s*:fill="'currentColor'\s*\?\s*'none'\s*:\s*'currentColor'"/g, "");
    a = a.replace(/\s*fill="currentColor"/g, ' :filled="true"');
    a = a.replace(/\s*:fill="[^"]*"/g, "");
    return `<HbIcon name="${pascalToKebab(tag)}"${a}${selfClose ? " /" : ""}>`;
  });
  // 标签转换
  s = s.replace(new RegExp(`<(/?)(${BLOCK_TAGS})\\b([^>]*)>`, "g"), (_, slash, tag, attrs) => {
    let a = attrs.replace(/\s*type="(?:button|submit)"/g, "");
    return `<${slash}view${a}>`;
  });
  s = s.replace(new RegExp(`<(/?)(${INLINE_TAGS})\\b([^>]*)>`, "g"), (_, slash, tag, attrs) => `<${slash}text${attrs}>`);
  // img -> image
  s = s.replace(/<img\b([^>]*?)\/?>/g, (_, attrs) => `<image${attrs} mode="aspectFit" />`);
  // 事件
  s = s.replace(/@click\.self/g, "@tap").replace(/@click/g, "@tap");
  s = s.replace(/@keyup\.enter/g, "@confirm");
  return s;
}

function stripAtRules(css) {
  // 移除 @media / @supports 块
  let out = "";
  let i = 0;
  while (i < css.length) {
    const at = css.indexOf("@media", i);
    if (at < 0) { out += css.slice(i); break; }
    out += css.slice(i, at);
    let j = css.indexOf("{", at);
    if (j < 0) break;
    let depth = 1;
    j++;
    while (j < css.length && depth > 0) {
      if (css[j] === "{") depth++;
      else if (css[j] === "}") depth--;
      j++;
    }
    i = j;
  }
  return out;
}

function convertCss(css) {
  let s = stripAtRules(css);
  s = s.replace(/:root\b/g, "page");
  s = s.replace(/\bhtml,\s*body\b/g, "page");
  s = s.replace(/\bbody\b(?=\s*\{)/g, "page");
  s = s.replace(/\*\s*\{[^}]*\}/g, "");
  s = s.replace(/100dvh|86dvh/g, (m) => m.replace("dvh", "vh"));
  s = s.replace(/clamp\([^)]+\)/g, "30px");
  // 移除不支持的声明
  s = s.replace(/^\s*(?:-webkit-)?backdrop-filter\s*:[^;]*;\s*$/gm, "");
  s = s.replace(/^\s*(?:text-wrap|text-size-adjust|-webkit-text-size-adjust|-webkit-font-smoothing|-moz-osx-font-smoothing|overscroll-behavior|scrollbar-width|scroll-snap-type|user-select|cursor|isolation|filter)\s*:[^;]*;\s*$/gm, "");
  s = s.replace(/^\s*::selection\s*\{[^}]*\}\s*/gm, "");
  s = s.replace(/^\s*:focus-visible\s*\{[^}]*\}\s*/gm, "");
  s = s.replace(/\/\*[\s\S]*?\*\//g, (m) => (m.includes("===") ? m : ""));
  s = s.replace(/:deep\(([^)]+)\)/g, "$1");
  return s;
}

function convertSfc(source, file) {
  source = source.replace(/\r\n/g, "\n");
  const scriptMatch = source.match(/(<script setup[^>]*>)([\s\S]*?)(<\/script>)/);
  const templateMatch = source.match(/<template>([\s\S]*)<\/template>/);
  const styleMatches = [...source.matchAll(/<style([^>]*)>([\s\S]*?)<\/style>/g)];
  let out = "";
  if (scriptMatch) {
    out += scriptMatch[1] + convertScript(scriptMatch[2], file) + scriptMatch[3] + "\n\n";
  }
  if (templateMatch) {
    let tpl = convertTemplate(templateMatch[1], file);
    if (file.endsWith("View.vue")) tpl = tpl.replace(/<\/template>\s*$/, "\n  <ToastHost />\n</template>");
    out += "<template>" + tpl + "</template>\n\n";
  }
  for (const m of styleMatches) {
    out += `<style${m[1]}>${convertCss(m[2])}</style>\n\n`;
  }
  return out;
}

function ensureDir(p) { fs.mkdirSync(p, { recursive: true }); }

const PAGE_FILES = {
  "HomeView.vue": "pages/home/index.vue",
  "ProductsView.vue": "pages/products/index.vue",
  "ReportView.vue": "pages/report/index.vue",
  "ProfileView.vue": "pages/profile/index.vue",
  "PhotoView.vue": "pages/detect/photo.vue",
  "QuizView.vue": "pages/detect/quiz.vue",
  "AnalyzingView.vue": "pages/detect/analyzing.vue",
  "ProductDetailView.vue": "pages/product-detail/index.vue",
  "IngredientsView.vue": "pages/ingredients/index.vue",
  "AdvisorView.vue": "pages/advisor/index.vue",
  "CheckinView.vue": "pages/checkin/index.vue",
  "HistoryView.vue": "pages/history/index.vue",
};

function main() {
  const jobs = [
    ...fs.readdirSync(path.join(WEB, "views")).map((f) => ({ src: path.join(WEB, "views", f), dst: path.join(MP, PAGE_FILES[f]) })),
    ...fs.readdirSync(path.join(WEB, "components")).filter((f) => f !== "TabBar.vue").map((f) => ({ src: path.join(WEB, "components", f), dst: path.join(MP, "components", f) })),
  ];
  for (const { src, dst } of jobs) {
    ensureDir(path.dirname(dst));
    const text = fs.readFileSync(src, "utf8");
    fs.writeFileSync(dst, convertSfc(text, path.basename(src)), "utf8");
    console.log("converted", path.relative(MP, dst));
  }
  // 公共样式
  for (const name of ["global.css", "editorial.css"]) {
    const text = fs.readFileSync(path.join(WEB, "styles", name), "utf8");
    fs.writeFileSync(path.join(MP, "styles", name), convertCss(text), "utf8");
    console.log("converted styles/" + name);
  }
  // toast composable
  const toast = fs.readFileSync(path.join(WEB, "composables", "useToast.ts"), "utf8");
  fs.writeFileSync(path.join(MP, "composables", "useToast.ts"), convertScript(toast, "useToast.ts"), "utf8");
}

main();
