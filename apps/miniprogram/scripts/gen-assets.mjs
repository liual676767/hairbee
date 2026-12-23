/**
 * 生成本地静态资源：lucide 图标 PNG、装饰性 SVG 转 PNG、6 张商品瓶身插画 PNG、示例头皮照片 PNG。
 * 全部资源本地化，不依赖任何网络请求。
 * 运行：node scripts/gen-assets.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { Resvg } from "@resvg/resvg-js";

const ROOT = path.resolve("src");
const WEB = path.resolve("../web/src");
const ICON_DIR = path.join(ROOT, "static/icons");
const ASSET_DIR = path.join(ROOT, "static/assets");
const PRODUCT_DIR = path.join(ROOT, "static/products");
for (const d of [ICON_DIR, ASSET_DIR, PRODUCT_DIR]) fs.mkdirSync(d, { recursive: true });

const COLORS = {
  ink: "#292421",
  ink2: "#4D4340",
  rose: "#C84262",
  rosebright: "#EF627D",
  cream: "#FFF9F5",
  white: "#FFFFFF",
  honey: "#9A681C",
  honeylight: "#F6C96D",
  sage: "#4B6750",
  muted: "#8E7F7A",
  warn: "#FF9A86",
  dark: "#2C1A11",
};

const render = (svg, outPath, width) => {
  const normalized = svg.includes('xmlns="http://www.w3.org/2000/svg"')
    ? svg
    : svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"');
  const resvg = new Resvg(normalized, { fitTo: { mode: "width", value: width } });
  fs.writeFileSync(outPath, resvg.render().asPng());
};

const ICON_ALIAS = {
  "image-icon": "image",
  "lock-icon": "lock",
  "check-circle2": "check-circle-2",
  "share2": "share-2",
  "trash2": "trash-2",
};

function collectIcons() {
  const pairs = new Set();
  const scan = (dir) => {
    if (!fs.existsSync(dir)) return;
    for (const f of fs.readdirSync(dir)) {
      const p = path.join(dir, f);
      if (fs.statSync(p).isDirectory()) { scan(p); continue; }
      if (!f.endsWith(".vue")) continue;
      const s = fs.readFileSync(p, "utf8");
      for (const m of s.matchAll(/<HbIcon\b([^>]*)>/g)) {
        const name = (m[1].match(/\bname="([^"]+)"/) || [])[1];
        const color = (m[1].match(/\bcolor="([^"]+)"/) || [])[1] || "ink";
        const filled = /:filled="true"|:filled="[^"]+"|\bfilled\b/.test(m[1]);
        if (name) pairs.add(`${name}:${color}:${filled ? "1" : "0"}`);
      }
    }
  };
  scan(path.join(ROOT, "pages"));
  scan(path.join(ROOT, "components"));
  scan(path.resolve("custom-tab-bar"));
  return pairs;
}

function generateIcons() {
  let count = 0;
  for (const pair of collectIcons()) {
    const [name, color, filled] = pair.split(":");
    const file = ICON_ALIAS[name] || name;
    const src = path.resolve(`node_modules/lucide-static/icons/${file}.svg`);
    if (!fs.existsSync(src)) { console.warn("MISSING ICON:", name); continue; }
    const hex = COLORS[color] || COLORS.ink;
    let svg = fs.readFileSync(src, "utf8").replace(/currentColor/g, hex);
    if (filled === "1") svg = svg.replace(/fill="none"/, `fill="${hex}"`);
    if (!svg.includes('stroke="')) svg = svg.replace("<svg", '<svg stroke="' + hex + '"');
    render(svg, path.join(ICON_DIR, `${name}${filled === "1" ? "-filled" : ""}-${color}.png`), 72);
    count++;
  }
  // 通用 tab 图标与动态绑定图标（用于自定义 tabBar / 动态列表）
  const extras = [
    ["home", ["ink", "rose", "cream"]],
    ["layout-grid", ["ink", "rose", "cream"]],
    ["file-text", ["ink", "rose", "cream", "honey"]],
    ["user-round", ["ink", "rose", "cream"]],
    ["scan-line", ["ink", "rose", "cream"]],
    ["flask-conical", ["sage", "honey"]],
    ["calendar-days", ["rose", "honey"]],
    ["sun", ["ink"]],
    ["wind", ["ink"]],
  ];
  for (const [name, colors] of extras) {
    for (const color of colors) {
      const src = path.resolve(`node_modules/lucide-static/icons/${name}.svg`);
      const hex = COLORS[color];
      const svg = fs.readFileSync(src, "utf8").replace(/currentColor/g, hex);
      render(svg, path.join(ICON_DIR, `${name}-${color}.png`), 72);
    }
  }
  console.log("icons generated:", count);
}

function extractSvg(file, classMarker) {
  const s = fs.readFileSync(path.join(WEB, file), "utf8");
  const start = s.indexOf(`<svg class="${classMarker}"`);
  if (start < 0) throw new Error(`SVG not found: ${file} ${classMarker}`);
  const end = s.indexOf("</svg>", start);
  return s.slice(start, end + 6);
}

function generateDecor() {
  // 梳齿装饰（家用白色 & 分析页玫瑰色）
  const homeComb = extractSvg("views/HomeView.vue", "hero__comb").replace(/aria-hidden="true"/g, "").replace(/currentColor/g, "#FFFFFF");
  render(homeComb, path.join(ICON_DIR, "decor-comb-white.png"), 400);
  const analyzingComb = extractSvg("views/AnalyzingView.vue", "analyzing__comb").replace(/aria-hidden="true"/g, "").replace(/currentColor/g, "#EF627D");
  render(analyzingComb, path.join(ICON_DIR, "decor-comb-rose.png"), 600);
  // 标题下划线
  const underline = extractSvg("views/HomeView.vue", "hero__underline").replace(/aria-hidden="true"/g, "").replace(/currentColor/g, "#F59B82");
  render(underline, path.join(ICON_DIR, "decor-underline.png"), 236);
  // 示例头皮照片插画
  const sample = extractSvg("views/PhotoView.vue", "frame__art").replace(/aria-hidden="true"/g, "");
  render(sample, path.join(ASSET_DIR, "sample-scalp.png"), 720);
  console.log("decor generated");
}

// 与 apps/web/src/components/ProductVisual.vue 完全一致的瓶身插画
const PALETTES = {
  blush: { bg1: "#FFE9E1", bg2: "#F5C7BA", halo: "#FFF6EF", body1: "#FFFAF5", body2: "#EAD1C4", cap1: "#E06A7A", cap2: "#C04A60", label: "#FFFDF9", ink: "#4B2A20", accent: "#D9576B" },
  sage: { bg1: "#ECF2E6", bg2: "#CFDFC9", halo: "#F8FAF2", body1: "#FCFBF4", body2: "#DAE6D3", cap1: "#CDA97E", cap2: "#9C7850", label: "#FFFDF6", ink: "#3B4636", accent: "#5F8A6B" },
  amber: { bg1: "#F8E9D2", bg2: "#EBCFA7", halo: "#FFF6E6", body1: "#F1B65C", body2: "#B9721E", cap1: "#3F2B1F", cap2: "#22150F", label: "#FDF6E7", ink: "#40271A", accent: "#B9721E" },
  oat: { bg1: "#F5ECDF", bg2: "#E4D0B7", halo: "#FFF9EF", body1: "#FFFBF3", body2: "#E8D9C4", cap1: "#C48B58", cap2: "#9C6537", label: "#FFFDF8", ink: "#4A3323", accent: "#B97845" },
  honey: { bg1: "#FBEDC9", bg2: "#F0D186", halo: "#FFF7DD", body1: "#F8D472", body2: "#D9992F", cap1: "#3D2A1E", cap2: "#23150E", label: "#FFF9E9", ink: "#3E2917", accent: "#C98B2C" },
  ivory: { bg1: "#F5EFEA", bg2: "#E6D8CE", halo: "#FFFAF5", body1: "#FFFDF9", body2: "#E9DDD4", cap1: "#EE9078", cap2: "#CE6A52", label: "#FFF8F1", ink: "#4A2B22", accent: "#DD775F" },
};

const PRODUCTS = [
  { id: "prod-001", brandEn: "QINGXU LAB", shortName: "净澈平衡", capacity: "400ml", palette: "blush", shape: "pump" },
  { id: "prod-002", brandEn: "MUYU ATELIER", shortName: "舒缓屏障", capacity: "360ml", palette: "sage", shape: "apothecary" },
  { id: "prod-003", brandEn: "BENZHEN SCALP LAB", shortName: "净屑周期", capacity: "300ml", palette: "amber", shape: "amber" },
  { id: "prod-004", brandEn: "MORI HAIR", shortName: "蛋白修护", capacity: "450ml", palette: "oat", shape: "tube" },
  { id: "prod-005", brandEn: "MELLOW FORMULA", shortName: "轻盈蓬松", capacity: "400ml", palette: "honey", shape: "pump" },
  { id: "prod-006", brandEn: "ANFU DERM", shortName: "温和净屑", capacity: "120ml", palette: "ivory", shape: "squat" },
];

const serifFont = "'Noto Serif SC', 'Songti SC', 'STSong', 'SimSun', serif";
const latinFont = "Georgia, 'Times New Roman', serif";

function bottleSvg(product) {
  const p = PALETTES[product.palette];
  const nameTop = product.shortName.slice(0, 2);
  const nameBottom = product.shortName.slice(2);
  const uid = "pv";
  const defs = `<defs>
    <linearGradient id="${uid}-body" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${p.body1}"/><stop offset="0.52" stop-color="${p.body1}"/><stop offset="1" stop-color="${p.body2}"/></linearGradient>
    <linearGradient id="${uid}-cap" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${p.cap1}"/><stop offset="1" stop-color="${p.cap2}"/></linearGradient>
    <linearGradient id="${uid}-label" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.96"/><stop offset="1" stop-color="${p.label}"/></linearGradient>
    <linearGradient id="${uid}-glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${p.body1}"/><stop offset="0.5" stop-color="${p.body1}" stop-opacity="0.9"/><stop offset="1" stop-color="${p.body2}"/></linearGradient>
    <filter id="${uid}-blur" x="-40%" y="-80%" width="180%" height="260%"><feGaussianBlur stdDeviation="7"/></filter>
  </defs>
  <ellipse cx="120" cy="262" rx="62" ry="10" fill="${p.cap2}" opacity="0.2" filter="url(#${uid}-blur)"/>
  <ellipse cx="120" cy="260" rx="36" ry="5" fill="${p.cap2}" opacity="0.16"/>`;

  let body = "";
  if (product.shape === "pump") {
    body = `<g>
      <rect x="115" y="62" width="10" height="26" rx="3" fill="${p.cap2}"/>
      <path d="M104 54 H146 A6 6 0 0 1 152 60 V64 H98 V60 A6 6 0 0 1 104 54 Z" fill="url(#${uid}-cap)"/>
      <rect x="148" y="55" width="19" height="9" rx="4.5" fill="${p.cap2}"/>
      <rect x="102" y="82" width="36" height="11" rx="4" fill="url(#${uid}-cap)"/>
      <rect x="109" y="92" width="22" height="20" rx="4" fill="${p.cap2}" opacity="0.88"/>
      <rect x="76" y="108" width="88" height="148" rx="24" fill="url(#${uid}-body)"/>
      <rect x="76" y="108" width="88" height="148" rx="24" stroke="${p.cap2}" stroke-opacity="0.1"/>
      <rect x="84" y="120" width="9" height="116" rx="4.5" fill="#ffffff" opacity="0.55"/>
      <rect x="150" y="122" width="6" height="112" rx="3" fill="${p.cap2}" opacity="0.1"/>
      <rect x="90" y="146" width="60" height="86" rx="7" fill="url(#${uid}-label)" stroke="${p.ink}" stroke-opacity="0.08"/>
      <text x="120" y="162" text-anchor="middle" fill="${p.accent}" font-family="${latinFont}" font-size="4.6" letter-spacing="0.9" font-weight="700">${product.brandEn}</text>
      <line x1="109" y1="167" x2="131" y2="167" stroke="${p.accent}" stroke-opacity="0.55" stroke-width="0.7"/>
      <text x="120" y="186" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="13.5" font-weight="700" letter-spacing="1">${nameTop}</text>
      <text x="120" y="202" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="13.5" font-weight="700" letter-spacing="1">${nameBottom}</text>
      <text x="120" y="214" text-anchor="middle" fill="${p.ink}" opacity="0.55" font-family="${latinFont}" font-size="3.6" letter-spacing="1.3">SHAMPOO</text>
      <text x="120" y="225" text-anchor="middle" fill="${p.ink}" opacity="0.72" font-family="${latinFont}" font-size="4.6" letter-spacing="0.4">${product.capacity}</text>
      <path d="M102 54 H112" stroke="${p.body1}" stroke-opacity="0.35" stroke-width="1.4" stroke-linecap="round"/>
    </g>`;
  } else if (product.shape === "apothecary") {
    body = `<g>
      <rect x="103" y="98" width="34" height="26" rx="4" fill="${p.cap2}" opacity="0.2"/>
      <rect x="95" y="70" width="50" height="34" rx="8" fill="url(#${uid}-cap)"/>
      <line x1="104" y1="78" x2="136" y2="78" stroke="${p.cap2}" stroke-opacity="0.5" stroke-width="0.8"/>
      <line x1="104" y1="84" x2="136" y2="84" stroke="${p.cap2}" stroke-opacity="0.5" stroke-width="0.8"/>
      <line x1="104" y1="90" x2="136" y2="90" stroke="${p.cap2}" stroke-opacity="0.5" stroke-width="0.8"/>
      <line x1="104" y1="96" x2="136" y2="96" stroke="${p.cap2}" stroke-opacity="0.5" stroke-width="0.8"/>
      <path d="M100 102 H140 V112 Q140 120 132 122 H108 Q100 120 100 112 Z" fill="${p.body2}"/>
      <rect x="62" y="118" width="116" height="136" rx="28" fill="url(#${uid}-body)"/>
      <rect x="62" y="118" width="116" height="136" rx="28" stroke="${p.cap2}" stroke-opacity="0.12"/>
      <rect x="73" y="132" width="10" height="104" rx="5" fill="#ffffff" opacity="0.55"/>
      <rect x="158" y="134" width="7" height="100" rx="3.5" fill="${p.accent}" opacity="0.1"/>
      <rect x="84" y="148" width="72" height="76" rx="7" fill="url(#${uid}-label)" stroke="${p.ink}" stroke-opacity="0.08"/>
      <text x="120" y="163" text-anchor="middle" fill="${p.accent}" font-family="${latinFont}" font-size="5" letter-spacing="1.1" font-weight="700">${product.brandEn}</text>
      <line x1="106" y1="168" x2="134" y2="168" stroke="${p.accent}" stroke-opacity="0.55" stroke-width="0.7"/>
      <text x="120" y="188" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="13.5" font-weight="700" letter-spacing="0.6">${product.shortName}</text>
      <text x="120" y="201" text-anchor="middle" fill="${p.ink}" opacity="0.55" font-family="${latinFont}" font-size="3.6" letter-spacing="1.3">SCALP SHAMPOO</text>
      <text x="120" y="214" text-anchor="middle" fill="${p.ink}" opacity="0.72" font-family="${latinFont}" font-size="4.6" letter-spacing="0.4">${product.capacity}</text>
    </g>`;
  } else if (product.shape === "amber") {
    body = `<g>
      <rect x="98" y="50" width="44" height="44" rx="9" fill="url(#${uid}-cap)"/>
      <line x1="102" y1="60" x2="138" y2="60" stroke="#ffffff" stroke-opacity="0.16" stroke-width="0.8"/>
      <line x1="102" y1="74" x2="138" y2="74" stroke="#ffffff" stroke-opacity="0.12" stroke-width="0.8"/>
      <line x1="102" y1="86" x2="138" y2="86" stroke="#ffffff" stroke-opacity="0.12" stroke-width="0.8"/>
      <rect x="105" y="90" width="30" height="12" rx="3" fill="${p.cap1}"/>
      <path d="M96 100 H144 L154 122 H86 Z" fill="url(#${uid}-body)"/>
      <rect x="84" y="116" width="72" height="140" rx="16" fill="url(#${uid}-glass)"/>
      <rect x="84" y="116" width="72" height="140" rx="16" stroke="${p.cap2}" stroke-opacity="0.25"/>
      <ellipse cx="120" cy="226" rx="25" ry="20" fill="${p.body1}" opacity="0.28"/>
      <rect x="92" y="126" width="7" height="112" rx="3.5" fill="#ffe9b8" opacity="0.5"/>
      <rect x="146" y="128" width="5" height="106" rx="2.5" fill="${p.cap2}" opacity="0.25"/>
      <rect x="95" y="140" width="50" height="86" rx="4" fill="url(#${uid}-label)" stroke="${p.ink}" stroke-opacity="0.1"/>
      <text x="120" y="154" text-anchor="middle" fill="${p.accent}" font-family="${latinFont}" font-size="4.4" letter-spacing="0.8" font-weight="700">${product.brandEn.split(" ")[0]}</text>
      <line x1="111" y1="159" x2="129" y2="159" stroke="${p.accent}" stroke-opacity="0.55" stroke-width="0.7"/>
      <text x="120" y="176" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="12" font-weight="700" letter-spacing="0.6">${nameTop}</text>
      <text x="120" y="191" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="12" font-weight="700" letter-spacing="0.6">${nameBottom}</text>
      <text x="120" y="203" text-anchor="middle" fill="${p.ink}" opacity="0.55" font-family="${latinFont}" font-size="3.2" letter-spacing="0.8">PERIODIC CARE</text>
      <text x="120" y="217" text-anchor="middle" fill="${p.ink}" opacity="0.72" font-family="${latinFont}" font-size="4.4" letter-spacing="0.4">${product.capacity}</text>
    </g>`;
  } else if (product.shape === "tube") {
    body = `<g>
      <path d="M86 82 Q120 68 154 82 L150 236 H90 Z" fill="url(#${uid}-body)"/>
      <rect x="84" y="76" width="72" height="10" rx="4" fill="${p.body2}"/>
      <line x1="92" y1="79" x2="92" y2="84" stroke="${p.ink}" stroke-opacity="0.16" stroke-width="0.8"/>
      <line x1="102" y1="78" x2="102" y2="84" stroke="${p.ink}" stroke-opacity="0.16" stroke-width="0.8"/>
      <line x1="112" y1="77" x2="112" y2="84" stroke="${p.ink}" stroke-opacity="0.16" stroke-width="0.8"/>
      <line x1="122" y1="77" x2="122" y2="84" stroke="${p.ink}" stroke-opacity="0.16" stroke-width="0.8"/>
      <line x1="132" y1="77" x2="132" y2="84" stroke="${p.ink}" stroke-opacity="0.16" stroke-width="0.8"/>
      <line x1="142" y1="78" x2="142" y2="84" stroke="${p.ink}" stroke-opacity="0.16" stroke-width="0.8"/>
      <rect x="96" y="100" width="8" height="112" rx="4" fill="#ffffff" opacity="0.6"/>
      <rect x="143" y="100" width="6" height="112" rx="3" fill="${p.accent}" opacity="0.12"/>
      <rect x="96" y="114" width="48" height="96" rx="5" fill="url(#${uid}-label)" stroke="${p.ink}" stroke-opacity="0.08"/>
      <text x="120" y="130" text-anchor="middle" fill="${p.accent}" font-family="${latinFont}" font-size="4.6" letter-spacing="1" font-weight="700">${product.brandEn}</text>
      <line x1="110" y1="136" x2="130" y2="136" stroke="${p.accent}" stroke-opacity="0.55" stroke-width="0.7"/>
      <text x="120" y="155" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="12.5" font-weight="700" letter-spacing="0.8">${nameTop}</text>
      <text x="120" y="171" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="12.5" font-weight="700" letter-spacing="0.8">${nameBottom}</text>
      <text x="120" y="184" text-anchor="middle" fill="${p.ink}" opacity="0.55" font-family="${latinFont}" font-size="3.4" letter-spacing="1.1">TREATMENT</text>
      <text x="120" y="200" text-anchor="middle" fill="${p.ink}" opacity="0.72" font-family="${latinFont}" font-size="4.6" letter-spacing="0.4">${product.capacity}</text>
      <rect x="94" y="230" width="52" height="34" rx="9" fill="url(#${uid}-cap)"/>
      <line x1="100" y1="240" x2="140" y2="240" stroke="#ffffff" stroke-opacity="0.2" stroke-width="0.9"/>
      <line x1="100" y1="250" x2="140" y2="250" stroke="#ffffff" stroke-opacity="0.14" stroke-width="0.9"/>
    </g>`;
  } else {
    body = `<g>
      <rect x="100" y="104" width="40" height="20" rx="5" fill="${p.body2}"/>
      <rect x="92" y="80" width="56" height="30" rx="11" fill="url(#${uid}-cap)"/>
      <path d="M100 86 H112" stroke="#ffffff" stroke-opacity="0.32" stroke-width="2" stroke-linecap="round"/>
      <rect x="70" y="120" width="100" height="132" rx="28" fill="url(#${uid}-body)"/>
      <rect x="70" y="120" width="100" height="132" rx="28" stroke="${p.cap2}" stroke-opacity="0.1"/>
      <rect x="80" y="134" width="9" height="102" rx="4.5" fill="#ffffff" opacity="0.6"/>
      <rect x="154" y="136" width="6" height="98" rx="3" fill="${p.accent}" opacity="0.1"/>
      <rect x="86" y="146" width="68" height="78" rx="6" fill="url(#${uid}-label)" stroke="${p.ink}" stroke-opacity="0.08"/>
      <path d="M86 152 A6 6 0 0 1 92 146 H148 A6 6 0 0 1 154 152 V158 H86 Z" fill="${p.accent}"/>
      <text x="120" y="172" text-anchor="middle" fill="${p.ink}" font-family="${latinFont}" font-size="4.6" letter-spacing="0.9" font-weight="700">${product.brandEn}</text>
      <text x="120" y="190" text-anchor="middle" fill="${p.ink}" font-family="${serifFont}" font-size="13.5" font-weight="700" letter-spacing="0.8">${product.shortName}</text>
      <text x="120" y="202" text-anchor="middle" fill="${p.ink}" opacity="0.55" font-family="${latinFont}" font-size="3.4" letter-spacing="0.9">ANTI-FLAKE CARE</text>
      <text x="120" y="215" text-anchor="middle" fill="${p.ink}" opacity="0.72" font-family="${latinFont}" font-size="4.6" letter-spacing="0.4">${product.capacity}</text>
    </g>`;
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 300" width="240" height="300" fill="none">${defs}${body}</svg>`;
}

function generateProducts() {
  for (const product of PRODUCTS) {
    render(bottleSvg(product), path.join(PRODUCT_DIR, `${product.id}.png`), 480);
  }
  console.log("products generated:", PRODUCTS.length);
}

generateIcons();
generateDecor();
generateProducts();
