<script setup lang="ts">
import { Bell, BookOpen, ChevronRight, Crown, FlaskConical, Gift, Heart, Info, MessageSquareText, ShieldCheck, TrendingUp } from "lucide-vue-next";

withDefaults(
  defineProps<{
    couponCount: number;
    memberLevel: string;
    invitationText: string;
  }>(),
  { couponCount: 0, memberLevel: "普通用户", invitationText: "邀请奖励未启用" },
);

const emit = defineEmits<{
  (e: "coupons"): void;
  (e: "member"): void;
  (e: "invite"): void;
  (e: "tool", key: string): void;
  (e: "privacy"): void;
  (e: "feedback"): void;
  (e: "about"): void;
}>();

const tools = [
  { key: "ingredients", label: "成分百科", hint: "看懂配方", icon: FlaskConical, tone: "sage" },
  { key: "history", label: "趋势记录", hint: "状态变化", icon: TrendingUp, tone: "rose" },
  { key: "reminder", label: "订阅提醒", hint: "未启用", icon: Bell, tone: "honey" },
  { key: "compare", label: "商品对比", hint: "3 款并列", icon: Heart, tone: "peach" },
] as const;

const rows = [
  { key: "member", label: "会员权益", desc: "价格与支付由后台配置", icon: Crown, tone: "honey" },
  { key: "privacy", label: "隐私与授权", desc: "可随时查看并撤回授权", icon: ShieldCheck, tone: "sage" },
  { key: "feedback", label: "意见反馈", desc: "报告不准、功能建议都可以说", icon: MessageSquareText, tone: "rose" },
  { key: "about", label: "关于发小蜜", desc: "HairBee 2.0 · 品牌与声明", icon: Info, tone: "plain" },
] as const;

function onTool(key: string) {
  emit("tool", key);
}

function onRow(key: string) {
  if (key === "member") emit("member");
  else if (key === "privacy") emit("privacy");
  else if (key === "feedback") emit("feedback");
  else emit("about");
}
</script>

<template>
  <div>
    <!-- 优惠券 / 会员：权益数字已在主卡展示，这里只保留入口与档位提示，避免重复表达 -->
    <div class="duo">
      <button type="button" class="duo__card" @click="emit('coupons')">
        <span class="duo__icon duo__icon--rose"><Heart :size="18" :stroke-width="1.9" /></span>
        <span class="duo__body">
          <b>优惠券</b>
          <em>{{ couponCount > 0 ? `${couponCount} 张可用` : "当前无可用券" }}</em>
        </span>
        <ChevronRight :size="15" :stroke-width="2" class="duo__chev" />
      </button>
      <button type="button" class="duo__card" @click="emit('member')">
        <span class="duo__icon duo__icon--honey"><Crown :size="18" :stroke-width="1.9" /></span>
        <span class="duo__body">
          <b>会员权益</b>
          <em>{{ memberLevel }}</em>
        </span>
        <ChevronRight :size="15" :stroke-width="2" class="duo__chev" />
      </button>
    </div>

    <!-- 邀请 -->
    <div class="invite">
      <span class="invite__icon"><Gift :size="20" :stroke-width="1.9" /></span>
      <div class="invite__text">
        <b>邀请好友</b>
        <p>{{ invitationText }}</p>
      </div>
      <button type="button" class="btn btn--dark btn--sm invite__btn" @click="emit('invite')">查看邀请码</button>
    </div>

    <!-- 常用工具 -->
    <div class="profile-sechead">
      <h2 class="display">常用工具</h2>
      <span class="num">QUICK TOOLS</span>
    </div>
    <div class="tools">
      <button v-for="item in tools" :key="item.key" type="button" class="tool" @click="onTool(item.key)">
        <span class="tool__icon" :class="`tool__icon--${item.tone}`">
          <component :is="item.icon" :size="19" :stroke-width="1.9" />
        </span>
        <b>{{ item.label }}</b>
        <em>{{ item.hint }}</em>
      </button>
    </div>

    <!-- 会员与安全 -->
    <div class="profile-sechead">
      <h2 class="display">会员与安全</h2>
      <span class="num">ACCOUNT &amp; CARE</span>
    </div>
    <div class="rows">
      <button v-for="row in rows" :key="row.key" type="button" class="row" @click="onRow(row.key)">
        <span class="row__icon" :class="`row__icon--${row.tone}`">
          <component :is="row.icon" :size="17" :stroke-width="1.9" />
        </span>
        <span class="row__text"><b>{{ row.label }}</b><em>{{ row.desc }}</em></span>
        <ChevronRight :size="16" :stroke-width="2" class="row__chev" />
      </button>
    </div>

    <footer class="profile-foot">
      <span class="serif">发小蜜</span>
      <em class="num">FA XIAO MI · HAIR ATELIER</em>
      <p>日常护发参考，不替代医疗诊断</p>
    </footer>
  </div>
</template>

<style scoped>
.duo {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.duo__card {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  min-height: 70px;
  padding: 11px 9px 11px 11px;
  text-align: left;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 22px;
  box-shadow: var(--shadow-1);
  transition: transform 0.18s var(--ease);
}

.duo__card:active {
  transform: scale(0.98);
}

.duo__icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 12px;
  flex-shrink: 0;
}

.duo__icon--rose {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.duo__icon--honey {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.duo__body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.duo__body b {
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.duo__body em {
  font-style: normal;
  font-size: 10px;
  color: var(--muted);
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.duo__chev {
  flex-shrink: 0;
  color: var(--faint);
}

.invite {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 10px;
  padding: 12px 12px 12px 13px;
  border-radius: 24px;
  background: var(--hb-gradient-honey);
  border: 1px solid var(--hb-accent-soft);
}

.invite__icon {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 13px;
  background: rgba(255, 252, 244, 0.72);
  color: var(--honey-deep);
  flex-shrink: 0;
}

.invite__text {
  flex: 1;
  min-width: 0;
}

.invite__text b {
  display: block;
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  color: var(--honey-deep);
  line-height: 1.3;
}

.invite__text p {
  margin-top: 2px;
  font-size: 10px;
  line-height: 1.5;
  color: var(--honey-deep);
  opacity: 0.82;
  text-wrap: pretty;
}

.invite__btn {
  flex-shrink: 0;
  min-height: 38px;
  padding: 0 14px;
  font-size: 12px;
}

.profile-sechead {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin: 20px 0 11px;
  padding: 0 2px;
}

.profile-sechead h2 {
  font-size: 20px;
  line-height: 1.3;
}

.profile-sechead span {
  font-size: 8px;
  letter-spacing: 0.22em;
  color: var(--faint);
  white-space: nowrap;
}

.tools {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.tool {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 0;
  padding: 12px 2px 11px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 20px;
  box-shadow: var(--shadow-1);
  transition: transform 0.18s var(--ease), box-shadow 0.2s ease;
}

.tool:active {
  transform: scale(0.96);
}

.tool__icon {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 13px;
  margin-bottom: 7px;
}

.tool__icon--sage {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.tool__icon--rose {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.tool__icon--honey {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.tool__icon--peach {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.tool b {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.35;
  white-space: nowrap;
  letter-spacing: 0.01em;
}

.tool em {
  margin-top: 2px;
  font-style: normal;
  font-size: 9px;
  color: var(--faint);
  line-height: 1.3;
  white-space: nowrap;
}

.rows {
  padding: 3px 14px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 24px;
  box-shadow: var(--shadow-1);
}

.row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 11px 0;
  text-align: left;
  background: none;
  border: none;
}

.row + .row {
  border-top: 1px solid var(--line);
}

.row__icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  flex-shrink: 0;
}

.row__icon--honey {
  background: var(--honey-soft);
  color: var(--honey-deep);
}

.row__icon--sage {
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.row__icon--rose {
  background: var(--rose-soft);
  color: var(--rose-deep);
}

.row__icon--plain {
  background: var(--surface-3);
  color: var(--ink-3);
}

.row__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.row__text b {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.row__text em {
  font-style: normal;
  font-size: 10.2px;
  color: var(--muted);
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row__chev {
  flex-shrink: 0;
  color: var(--faint);
}

.profile-foot {
  margin-top: 24px;
  text-align: center;
  padding-bottom: 4px;
}

.profile-foot .serif {
  display: block;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--ink-2);
}

.profile-foot em {
  display: block;
  margin-top: 3px;
  font-style: normal;
  font-size: 7.5px;
  letter-spacing: 0.22em;
  color: var(--faint);
}

.profile-foot p {
  margin-top: 5px;
  font-size: 9px;
  color: var(--faint);
}

@media (max-width: 359px) {
  .tool em {
    display: none;
  }

  .tool {
    padding: 10px 2px;
  }
}
</style>
