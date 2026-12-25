<script setup lang="ts">
import { ChevronRight, Crown } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import { maskPhone } from "@/store";
import type { UserProfile } from "@/types";

withDefaults(
  defineProps<{
    user: UserProfile;
    beans: number;
    couponCount: number;
    favoriteCount: number;
    reportCount: number;
    memberLevel: string;
    memberLevelCount: number;
    memberLevelTarget: number;
  }>(),
  { memberLevel: "普通用户", memberLevelCount: 0, memberLevelTarget: 3 },
);

const emit = defineEmits<{
  (e: "bind"): void;
  (e: "member"): void;
  (e: "coupons"): void;
  (e: "beans"): void;
  (e: "favorites"): void;
  (e: "reports"): void;
}>();
</script>

<template>
  <div class="mcard">
    <svg class="mcard__comb" viewBox="0 0 200 200" fill="none" aria-hidden="true">
      <path d="M100 14 L140 37 V83 L100 106 L60 83 V37 Z" stroke="currentColor" stroke-width="1" />
      <path d="M158 52 L198 75 V121 L158 144 L118 121 V75 Z" stroke="currentColor" stroke-width="1" />
      <path d="M52 108 L92 131 V177 L52 200 L12 177 V131 Z" stroke="currentColor" stroke-width="1" />
    </svg>

    <div class="mcard__head">
      <BeeAvatar :size="60" ring />
      <div class="mcard__id">
        <h2 class="mcard__name">{{ user.handle }}</h2>
        <span class="mcard__uid num">ID {{ user.uid }}</span>
        <span class="mcard__sub">
          <template v-if="user.phone">
            <i class="mcard__dot mcard__dot--on"></i>已绑定 {{ maskPhone(user.phone) }}
          </template>
          <template v-else>
            <i class="mcard__dot"></i>登录后同步检测记录
          </template>
        </span>
      </div>
      <button type="button" class="mcard__bind" @click="emit('bind')">
        {{ user.phone ? "更换" : "绑定手机号" }}
      </button>
    </div>

    <!-- 会员徽标 + 进度：会员等级只在卡片顶部出现一次 -->
    <button type="button" class="mcard__tier" @click="emit('member')">
      <Crown :size="13" :stroke-width="2" />
      <span>{{ memberLevel }}</span>
      <em class="num">{{ memberLevelCount }} / {{ memberLevelTarget }} 次检测</em>
      <ChevronRight :size="12" :stroke-width="2.2" />
    </button>

    <div class="mcard__assets">
      <div class="mcard__assets-head">
        <span>我的权益</span>
        <button type="button" @click="emit('member')">更多 <ChevronRight :size="12" :stroke-width="2.2" /></button>
      </div>
      <div class="mcard__stats">
        <button type="button" @click="emit('coupons')">
          <b class="num">{{ couponCount }}</b>
          <span>优惠券</span>
        </button>
        <button type="button" @click="emit('beans')">
          <b class="num">{{ beans }}</b>
          <span>蜜豆</span>
        </button>
        <button type="button" @click="emit('favorites')">
          <b class="num">{{ favoriteCount }}</b>
          <span>收藏</span>
        </button>
        <button type="button" @click="emit('reports')">
          <b class="num">{{ reportCount }}</b>
          <span>报告</span>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.mcard {
  position: relative;
  padding: 18px 15px 14px;
  border-radius: 28px;
  overflow: hidden;
  color: var(--hb-accent-soft);
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(255, 208, 140, 0.42) 0%, rgba(255, 208, 140, 0) 62%),
    linear-gradient(148deg, var(--hb-primary-dark) 0%, var(--hb-primary) 62%, var(--hb-secondary) 118%);
  box-shadow: 0 28px 50px -28px rgba(170, 74, 62, 0.6);
}

.mcard__comb {
  position: absolute;
  top: -38px;
  right: -36px;
  width: 204px;
  height: 204px;
  color: rgba(255, 255, 255, 0.16);
  pointer-events: none;
}

.mcard__head {
  position: relative;
  display: flex;
  align-items: center;
  gap: 11px;
}

.mcard__id {
  flex: 1;
  min-width: 0;
}

.mcard__name {
  font-family: var(--font-serif);
  font-size: 21px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--hb-accent-soft);
  letter-spacing: 0.02em;
}

.mcard__uid {
  display: block;
  margin-top: 2px;
  font-size: 9px;
  letter-spacing: 0.1em;
  color: rgba(253, 238, 204, 0.72);
  white-space: nowrap;
}

.mcard__sub {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 5px;
  font-size: 10px;
  color: rgba(253, 238, 204, 0.88);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.mcard__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: rgba(253, 238, 204, 0.55);
  flex-shrink: 0;
}

.mcard__dot--on {
  background: var(--hb-success);
}

.mcard__bind {
  flex-shrink: 0;
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(255, 250, 242, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.34);
  color: var(--hb-accent-soft);
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  transition: transform 0.16s var(--ease), background 0.2s ease;
}

.mcard__bind:active {
  transform: scale(0.95);
  background: rgba(255, 250, 242, 0.26);
}

.mcard__tier {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 12px;
  padding: 5px 11px;
  border-radius: 999px;
  background: rgba(255, 250, 242, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.22);
  color: var(--hb-accent-soft);
  font-size: 10.5px;
  font-weight: 600;
}

.mcard__tier em {
  font-style: normal;
  font-size: 9.5px;
  opacity: 0.76;
  margin-left: 2px;
}

.mcard__assets {
  position: relative;
  margin-top: 12px;
  padding: 10px 6px 9px;
  border-radius: 18px;
  background: rgba(44, 20, 14, 0.17);
  border: 1px solid rgba(255, 255, 255, 0.16);
}

.mcard__assets-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 7px 6px;
}

.mcard__assets-head span {
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: rgba(253, 238, 204, 0.94);
}

.mcard__assets-head button {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  font-size: 10px;
  color: rgba(253, 238, 204, 0.72);
  white-space: nowrap;
  background: none;
  border: none;
}

.mcard__stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.mcard__stats button {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 6px 0 4px;
  border-radius: 12px;
  background: none;
  border: none;
  transition: background 0.2s ease;
}

.mcard__stats button:active {
  background: rgba(255, 255, 255, 0.1);
}

.mcard__stats button + button::before {
  content: "";
  position: absolute;
  left: 0;
  top: 20%;
  bottom: 20%;
  width: 1px;
  background: rgba(255, 255, 255, 0.16);
}

.mcard__stats b {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--hb-accent-soft);
}

.mcard__stats span {
  font-size: 10px;
  color: rgba(253, 238, 204, 0.82);
  line-height: 1.4;
}

@media (max-width: 359px) {
  .mcard__stats b {
    font-size: 21px;
  }

  .mcard__name {
    font-size: 19px;
  }
}
</style>
