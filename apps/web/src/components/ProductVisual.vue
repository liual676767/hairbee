<script setup lang="ts">
import { computed } from "vue";
import { productPalettes } from "@/theme/palettes";
import type { Product } from "@/types";

const props = withDefaults(
  defineProps<{
    product: Product;
    variant?: "card" | "hero" | "mini";
  }>(),
  { variant: "card" },
);

const uid = `pv-${Math.random().toString(36).slice(2, 8)}`;
const p = computed(() => productPalettes[props.product.visual.palette]);
const shape = computed(() => props.product.visual.shape);
const nameTop = computed(() => props.product.shortName.slice(0, 2));
const nameBottom = computed(() => props.product.shortName.slice(2));
const wrapperStyle = computed(() => ({
  "--pv-bg1": p.value.bg1,
  "--pv-bg2": p.value.bg2,
  "--pv-halo": p.value.halo,
}));
const serifFont = "'Noto Serif SC', 'Songti SC', 'STSong', 'SimSun', serif";
const latinFont = "Georgia, 'Times New Roman', serif";
</script>

<template>
  <div class="pv" :class="`pv--${variant}`" :style="wrapperStyle" aria-hidden="true">
    <span class="pv__halo"></span>
    <span v-if="variant === 'hero'" class="pv__ring"></span>
    <svg class="pv__bottle" viewBox="0 0 240 300" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient :id="`${uid}-body`" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" :stop-color="p.body1" />
          <stop offset="0.52" :stop-color="p.body1" />
          <stop offset="1" :stop-color="p.body2" />
        </linearGradient>
        <linearGradient :id="`${uid}-cap`" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" :stop-color="p.cap1" />
          <stop offset="1" :stop-color="p.cap2" />
        </linearGradient>
        <linearGradient :id="`${uid}-label`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#ffffff" stop-opacity="0.96" />
          <stop offset="1" :stop-color="p.label" />
        </linearGradient>
        <linearGradient :id="`${uid}-glass`" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" :stop-color="p.body1" />
          <stop offset="0.5" :stop-color="p.body1" stop-opacity="0.9" />
          <stop offset="1" :stop-color="p.body2" />
        </linearGradient>
        <filter :id="`${uid}-blur`" x="-40%" y="-80%" width="180%" height="260%">
          <feGaussianBlur stdDeviation="7" />
        </filter>
      </defs>

      <!-- 落地阴影 -->
      <ellipse cx="120" cy="262" rx="62" ry="10" :fill="p.cap2" opacity="0.2" :filter="`url(#${uid}-blur)`" />
      <ellipse cx="120" cy="260" rx="36" ry="5" :fill="p.cap2" opacity="0.16" />

      <!-- 01 · 泵头瓶 -->
      <g v-if="shape === 'pump'">
        <rect x="115" y="62" width="10" height="26" rx="3" :fill="p.cap2" />
        <path d="M104 54 H146 A6 6 0 0 1 152 60 V64 H98 V60 A6 6 0 0 1 104 54 Z" :fill="`url(#${uid}-cap)`" />
        <rect x="148" y="55" width="19" height="9" rx="4.5" :fill="p.cap2" />
        <rect x="102" y="82" width="36" height="11" rx="4" :fill="`url(#${uid}-cap)`" />
        <rect x="109" y="92" width="22" height="20" rx="4" :fill="p.cap2" opacity="0.88" />
        <rect x="76" y="108" width="88" height="148" rx="24" :fill="`url(#${uid}-body)`" />
        <rect x="76" y="108" width="88" height="148" rx="24" :stroke="p.cap2" stroke-opacity="0.1" />
        <rect x="84" y="120" width="9" height="116" rx="4.5" fill="#ffffff" opacity="0.55" />
        <rect x="150" y="122" width="6" height="112" rx="3" :fill="p.cap2" opacity="0.1" />
        <rect x="90" y="146" width="60" height="86" rx="7" :fill="`url(#${uid}-label)`" :stroke="p.ink" stroke-opacity="0.08" />
        <text x="120" y="162" text-anchor="middle" :fill="p.accent" :font-family="latinFont" font-size="4.6" letter-spacing="0.9" font-weight="700">
          {{ product.brandEn }}
        </text>
        <line x1="109" y1="167" x2="131" y2="167" :stroke="p.accent" stroke-opacity="0.55" stroke-width="0.7" />
        <text x="120" y="186" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="13.5" font-weight="700" letter-spacing="1">
          {{ nameTop }}
        </text>
        <text x="120" y="202" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="13.5" font-weight="700" letter-spacing="1">
          {{ nameBottom }}
        </text>
        <text x="120" y="214" text-anchor="middle" :fill="p.ink" opacity="0.55" :font-family="latinFont" font-size="3.6" letter-spacing="1.3">
          SHAMPOO
        </text>
        <text x="120" y="225" text-anchor="middle" :fill="p.ink" opacity="0.72" :font-family="latinFont" font-size="4.6" letter-spacing="0.4">
          {{ product.capacity }}
        </text>
        <path d="M102 54 H112" :stroke="p.body1" stroke-opacity="0.35" stroke-width="1.4" stroke-linecap="round" />
      </g>

      <!-- 02 · 药剂瓶（木盖） -->
      <g v-else-if="shape === 'apothecary'">
        <rect x="103" y="98" width="34" height="26" rx="4" :fill="p.cap2" opacity="0.2" />
        <rect x="95" y="70" width="50" height="34" rx="8" :fill="`url(#${uid}-cap)`" />
        <line x1="104" y1="78" x2="136" y2="78" :stroke="p.cap2" stroke-opacity="0.5" stroke-width="0.8" />
        <line x1="104" y1="84" x2="136" y2="84" :stroke="p.cap2" stroke-opacity="0.5" stroke-width="0.8" />
        <line x1="104" y1="90" x2="136" y2="90" :stroke="p.cap2" stroke-opacity="0.5" stroke-width="0.8" />
        <line x1="104" y1="96" x2="136" y2="96" :stroke="p.cap2" stroke-opacity="0.5" stroke-width="0.8" />
        <path d="M100 102 H140 V112 Q140 120 132 122 H108 Q100 120 100 112 Z" :fill="p.body2" />
        <rect x="62" y="118" width="116" height="136" rx="28" :fill="`url(#${uid}-body)`" />
        <rect x="62" y="118" width="116" height="136" rx="28" :stroke="p.cap2" stroke-opacity="0.12" />
        <rect x="73" y="132" width="10" height="104" rx="5" fill="#ffffff" opacity="0.55" />
        <rect x="158" y="134" width="7" height="100" rx="3.5" :fill="p.accent" opacity="0.1" />
        <rect x="84" y="148" width="72" height="76" rx="7" :fill="`url(#${uid}-label)`" :stroke="p.ink" stroke-opacity="0.08" />
        <text x="120" y="163" text-anchor="middle" :fill="p.accent" :font-family="latinFont" font-size="5" letter-spacing="1.1" font-weight="700">
          {{ product.brandEn }}
        </text>
        <line x1="106" y1="168" x2="134" y2="168" :stroke="p.accent" stroke-opacity="0.55" stroke-width="0.7" />
        <text x="120" y="188" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="13.5" font-weight="700" letter-spacing="0.6">
          {{ product.shortName }}
        </text>
        <text x="120" y="201" text-anchor="middle" :fill="p.ink" opacity="0.55" :font-family="latinFont" font-size="3.6" letter-spacing="1.3">
          SCALP SHAMPOO
        </text>
        <text x="120" y="214" text-anchor="middle" :fill="p.ink" opacity="0.72" :font-family="latinFont" font-size="4.6" letter-spacing="0.4">
          {{ product.capacity }}
        </text>
      </g>

      <!-- 03 · 琥珀细瓶 -->
      <g v-else-if="shape === 'amber'">
        <rect x="98" y="50" width="44" height="44" rx="9" :fill="`url(#${uid}-cap)`" />
        <line x1="102" y1="60" x2="138" y2="60" stroke="#ffffff" stroke-opacity="0.16" stroke-width="0.8" />
        <line x1="102" y1="74" x2="138" y2="74" stroke="#ffffff" stroke-opacity="0.12" stroke-width="0.8" />
        <line x1="102" y1="86" x2="138" y2="86" stroke="#ffffff" stroke-opacity="0.12" stroke-width="0.8" />
        <rect x="105" y="90" width="30" height="12" rx="3" :fill="p.cap1" />
        <path d="M96 100 H144 L154 122 H86 Z" :fill="`url(#${uid}-body)`" />
        <rect x="84" y="116" width="72" height="140" rx="16" :fill="`url(#${uid}-glass)`" />
        <rect x="84" y="116" width="72" height="140" rx="16" :stroke="p.cap2" stroke-opacity="0.25" />
        <ellipse cx="120" cy="226" rx="25" ry="20" :fill="p.body1" opacity="0.28" />
        <rect x="92" y="126" width="7" height="112" rx="3.5" fill="#ffe9b8" opacity="0.5" />
        <rect x="146" y="128" width="5" height="106" rx="2.5" :fill="p.cap2" opacity="0.25" />
        <rect x="95" y="140" width="50" height="86" rx="4" :fill="`url(#${uid}-label)`" :stroke="p.ink" stroke-opacity="0.1" />
        <text x="120" y="154" text-anchor="middle" :fill="p.accent" :font-family="latinFont" font-size="4.4" letter-spacing="0.8" font-weight="700">
          {{ product.brandEn.split(" ")[0] }}
        </text>
        <line x1="111" y1="159" x2="129" y2="159" :stroke="p.accent" stroke-opacity="0.55" stroke-width="0.7" />
        <text x="120" y="176" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="12" font-weight="700" letter-spacing="0.6">
          {{ nameTop }}
        </text>
        <text x="120" y="191" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="12" font-weight="700" letter-spacing="0.6">
          {{ nameBottom }}
        </text>
        <text x="120" y="203" text-anchor="middle" :fill="p.ink" opacity="0.55" :font-family="latinFont" font-size="3.2" letter-spacing="0.8">
          PERIODIC CARE
        </text>
        <text x="120" y="217" text-anchor="middle" :fill="p.ink" opacity="0.72" :font-family="latinFont" font-size="4.4" letter-spacing="0.4">
          {{ product.capacity }}
        </text>
      </g>

      <!-- 04 · 软管 -->
      <g v-else-if="shape === 'tube'">
        <path d="M86 82 Q120 68 154 82 L150 236 H90 Z" :fill="`url(#${uid}-body)`" />
        <rect x="84" y="76" width="72" height="10" rx="4" :fill="p.body2" />
        <line x1="92" y1="79" x2="92" y2="84" :stroke="p.ink" stroke-opacity="0.16" stroke-width="0.8" />
        <line x1="102" y1="78" x2="102" y2="84" :stroke="p.ink" stroke-opacity="0.16" stroke-width="0.8" />
        <line x1="112" y1="77" x2="112" y2="84" :stroke="p.ink" stroke-opacity="0.16" stroke-width="0.8" />
        <line x1="122" y1="77" x2="122" y2="84" :stroke="p.ink" stroke-opacity="0.16" stroke-width="0.8" />
        <line x1="132" y1="77" x2="132" y2="84" :stroke="p.ink" stroke-opacity="0.16" stroke-width="0.8" />
        <line x1="142" y1="78" x2="142" y2="84" :stroke="p.ink" stroke-opacity="0.16" stroke-width="0.8" />
        <rect x="96" y="100" width="8" height="112" rx="4" fill="#ffffff" opacity="0.6" />
        <rect x="143" y="100" width="6" height="112" rx="3" :fill="p.accent" opacity="0.12" />
        <rect x="96" y="114" width="48" height="96" rx="5" :fill="`url(#${uid}-label)`" :stroke="p.ink" stroke-opacity="0.08" />
        <text x="120" y="130" text-anchor="middle" :fill="p.accent" :font-family="latinFont" font-size="4.6" letter-spacing="1" font-weight="700">
          {{ product.brandEn }}
        </text>
        <line x1="110" y1="136" x2="130" y2="136" :stroke="p.accent" stroke-opacity="0.55" stroke-width="0.7" />
        <text x="120" y="155" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="12.5" font-weight="700" letter-spacing="0.8">
          {{ nameTop }}
        </text>
        <text x="120" y="171" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="12.5" font-weight="700" letter-spacing="0.8">
          {{ nameBottom }}
        </text>
        <text x="120" y="184" text-anchor="middle" :fill="p.ink" opacity="0.55" :font-family="latinFont" font-size="3.4" letter-spacing="1.1">
          TREATMENT
        </text>
        <text x="120" y="200" text-anchor="middle" :fill="p.ink" opacity="0.72" :font-family="latinFont" font-size="4.6" letter-spacing="0.4">
          {{ product.capacity }}
        </text>
        <rect x="94" y="230" width="52" height="34" rx="9" :fill="`url(#${uid}-cap)`" />
        <line x1="100" y1="240" x2="140" y2="240" stroke="#ffffff" stroke-opacity="0.2" stroke-width="0.9" />
        <line x1="100" y1="250" x2="140" y2="250" stroke="#ffffff" stroke-opacity="0.14" stroke-width="0.9" />
      </g>

      <!-- 05 · 矮胖药瓶 -->
      <g v-else>
        <rect x="100" y="104" width="40" height="20" rx="5" :fill="p.body2" />
        <rect x="92" y="80" width="56" height="30" rx="11" :fill="`url(#${uid}-cap)`" />
        <path d="M100 86 H112" stroke="#ffffff" stroke-opacity="0.32" stroke-width="2" stroke-linecap="round" />
        <rect x="70" y="120" width="100" height="132" rx="28" :fill="`url(#${uid}-body)`" />
        <rect x="70" y="120" width="100" height="132" rx="28" :stroke="p.cap2" stroke-opacity="0.1" />
        <rect x="80" y="134" width="9" height="102" rx="4.5" fill="#ffffff" opacity="0.6" />
        <rect x="154" y="136" width="6" height="98" rx="3" :fill="p.accent" opacity="0.1" />
        <rect x="86" y="146" width="68" height="78" rx="6" :fill="`url(#${uid}-label)`" :stroke="p.ink" stroke-opacity="0.08" />
        <path d="M86 152 A6 6 0 0 1 92 146 H148 A6 6 0 0 1 154 152 V158 H86 Z" :fill="p.accent" />
        <text x="120" y="172" text-anchor="middle" :fill="p.ink" :font-family="latinFont" font-size="4.6" letter-spacing="0.9" font-weight="700">
          {{ product.brandEn }}
        </text>
        <text x="120" y="190" text-anchor="middle" :fill="p.ink" :font-family="serifFont" font-size="13.5" font-weight="700" letter-spacing="0.8">
          {{ product.shortName }}
        </text>
        <text x="120" y="202" text-anchor="middle" :fill="p.ink" opacity="0.55" :font-family="latinFont" font-size="3.4" letter-spacing="0.9">
          ANTI-FLAKE CARE
        </text>
        <text x="120" y="215" text-anchor="middle" :fill="p.ink" opacity="0.72" :font-family="latinFont" font-size="4.6" letter-spacing="0.4">
          {{ product.capacity }}
        </text>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.pv {
  position: relative;
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  overflow: hidden;
  border-radius: inherit;
  background: linear-gradient(152deg, var(--pv-bg1) 0%, var(--pv-bg2) 100%);
  isolation: isolate;
}

.pv__halo {
  position: absolute;
  top: 9%;
  left: 12%;
  width: 76%;
  aspect-ratio: 1;
  border-radius: 50%;
  background: radial-gradient(circle at 50% 46%, var(--pv-halo) 0%, rgba(255, 255, 255, 0) 68%);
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

.pv::after {
  content: "";
  position: absolute;
  inset: 0;
  z-index: 2;
  pointer-events: none;
  border-radius: inherit;
  box-shadow: inset 0 -26px 34px -28px rgba(70, 38, 18, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.4);
}

.pv__bottle {
  position: relative;
  z-index: 1;
  width: 86%;
  height: 92%;
  filter: drop-shadow(0 8px 10px rgba(80, 44, 22, 0.12));
}

.pv--card .pv__bottle {
  width: 90%;
  height: 94%;
}

.pv--hero .pv__bottle {
  width: 76%;
  height: 88%;
  filter: drop-shadow(0 16px 18px rgba(80, 44, 22, 0.16));
}

.pv--mini .pv__bottle {
  width: 88%;
  height: 94%;
}
</style>
