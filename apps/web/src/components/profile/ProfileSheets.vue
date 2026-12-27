<script setup lang="ts">
import { computed, reactive, ref } from "vue";
import { ChevronRight, Copy, Crown, Gift, ShieldCheck, Sparkles, BookOpen, Info, Trash2 } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SheetModal from "@/components/SheetModal.vue";
import { maskPhone } from "@/store";
import { toast } from "@/composables/useToast";
import type { ProfileOverview } from "@/services/types";
import type { ProductDetailResult } from "@/services/types";

const props = withDefaults(
  defineProps<{
    overview: ProfileOverview | null;
    beans: number;
    favoriteCount: number;
    favoriteItems: ProductDetailResult[];
    favoritesLoading: boolean;
    isRemote: boolean;
    inviteCode: string;
    checking: boolean;
  }>(),
  { checking: false },
);

/* 各弹层开关由 v-model 控制 */
const openCoupons = defineModel<boolean>("openCoupons", { default: false });
const openBeans = defineModel<boolean>("openBeans", { default: false });
const openFavorites = defineModel<boolean>("openFavorites", { default: false });
const openInvite = defineModel<boolean>("openInvite", { default: false });
const openMember = defineModel<boolean>("openMember", { default: false });
const openReminder = defineModel<boolean>("openReminder", { default: false });
const openPrivacy = defineModel<boolean>("openPrivacy", { default: false });
const openFeedback = defineModel<boolean>("openFeedback", { default: false });
const openAbout = defineModel<boolean>("openAbout", { default: false });

const emit = defineEmits<{
  (e: "go-products"): void;
  (e: "open-product", id: string): void;
  (e: "copy-invite"): void;
  (e: "share-invite"): void;
  (e: "logout"): void;
  (e: "reset-demo"): void;
  (e: "export-data"): void;
  (e: "delete-data"): void;
  (e: "submit-feedback", text: string): void;
}>();

const reminders = reactive({ retest: true, checkin: true, notes: false });
const reminderKey = "hairbee:reminders";
if (!props.isRemote) {
  try { Object.assign(reminders, JSON.parse(localStorage.getItem(reminderKey) || "{}")); } catch { /* defaults */ }
}
const feedbackText = ref("");

const member = computed(() => props.overview?.member ?? null);
const memberPercent = computed(() => {
  if (!member.value) return 0;
  return Math.round((member.value.current / member.value.target) * 100);
});

const feedbackTags = ["报告不够准", "希望加功能", "产品推荐问题", "体验很顺畅"];

const addTag = (tag: string) => {
  feedbackText.value = feedbackText.value.includes(tag)
    ? feedbackText.value.replace(`${tag}：`, "").replace(tag, "")
    : `${tag}：${feedbackText.value}`;
};

const submitFeedback = () => {
  if (feedbackText.value.trim().length < 4) {
    toast("再多写几个字，方便小蜜理解你的问题", "warn");
    return;
  }
  emit("submit-feedback", feedbackText.value.trim());
  openFeedback.value = false;
  feedbackText.value = "";
};

const saveReminders = () => {
  if (!props.isRemote) {
    try { localStorage.setItem(reminderKey,JSON.stringify(reminders)); }
    catch { toast("未能保存提醒偏好","warn"); return; }
  }
  openReminder.value = false;
  toast(props.isRemote ? "仅本次页面保留设置，未发送通知" : "提醒设置已保存（本机演示）", "success");
};
</script>

<template>
  <!-- 优惠券 -->
  <SheetModal v-model="openCoupons" title="我的优惠券" sub="演示券不可真实核销，也不会生成订单">
    <div class="coupons">
      <article v-for="coupon in overview?.coupons ?? []" :key="coupon.id" class="coupon" :class="{ 'is-used': coupon.used }">
        <div class="coupon__amount">
          <b class="num">{{ coupon.amount }}</b>
          <span>{{ coupon.source }}</span>
        </div>
        <div class="coupon__main">
          <h4>{{ coupon.title }}</h4>
          <p>{{ coupon.condition }}</p>
          <em>有效期至 {{ coupon.expireAt }}</em>
        </div>
        <button type="button" class="coupon__use" :disabled="coupon.used" @click="emit('go-products')">
          {{ coupon.used ? "已使用" : "去看看" }}
        </button>
      </article>
      <p v-if="!overview?.coupons?.length" class="sheet-empty">暂时没有可用优惠券；优惠券能力尚未接入真实账户。</p>
    </div>
  </SheetModal>

  <!-- 蜜豆 -->
  <SheetModal v-model="openBeans" title="我的蜜豆" :sub="`当前余额 ${beans} 蜜豆（演示）`">
    <div class="beans">
      <div class="beans__hero">
        <span>蜜豆余额</span>
        <b class="num">{{ beans }}</b>
        <em>积分账户尚未接入后端，以下为演示口径</em>
      </div>
      <p>演示规则 · 每次检测 +30，打卡奖励按周期天数计算。</p>
      <p class="beans__note">蜜豆可通过打卡、检测、邀请获得；抵扣与兑换规则需后台配置，当前不可提现。</p>
    </div>
  </SheetModal>

  <!-- 收藏 -->
  <SheetModal v-model="openFavorites" title="我的收藏" :sub="`共 ${favoriteCount} 款 · 按匹配度排序`">
    <div v-if="favoritesLoading" class="sheet-loading">正在整理你的收藏…</div>
    <div v-else-if="favoriteItems.length" class="favs">
      <button v-for="item in favoriteItems" :key="item.product.id" type="button" class="fav" @click="emit('open-product', item.product.id)">
        <span class="fav__visual"><ProductVisual :product="item.product" variant="mini" /></span>
        <span class="fav__main">
          <em>{{ item.product.brand }}</em>
          <b>{{ item.product.name }}</b>
          <span><i class="num">{{ item.product.price > 0 ? "¥" + item.product.price : "价格待确认" }}</i><small>{{ item.fitScore > 0 ? (isRemote ? "匿名推荐 " : "匹配 ") + item.fitScore + "%" : "暂无匹配分" }}</small></span>
        </span>
        <ChevronRight :size="16" :stroke-width="2" class="fav__chev" />
      </button>
    </div>
    <div v-else class="sheet-empty sheet-empty--center">
      <BeeAvatar :size="60" ring />
      <p>还没有收藏的产品。<br />在精选货架点亮小爱心，就会出现在这里。</p>
      <button type="button" class="btn btn--primary btn--sm" @click="openFavorites = false; emit('go-products')">去逛逛</button>
    </div>
  </SheetModal>

  <!-- 邀请 -->
  <SheetModal v-model="openInvite" title="邀请好友" sub="奖励与分享机制默认关闭，当前仅展示邀请码">
    <div class="invite-sheet">
      <div class="invite-sheet__card">
        <BeeAvatar :size="58" ring />
        <span class="eyebrow eyebrow--light">Invite Code</span>
        <b class="num">{{ inviteCode }}</b>
        <button type="button" class="invite-sheet__copy" @click="emit('copy-invite')">
          <Copy :size="13" :stroke-width="2.2" /> 复制邀请码
        </button>
      </div>
      <ul class="invite-sheet__steps">
        <li><i class="num">01</i><p>把邀请码发给好友，好友在检测前填写。</p></li>
        <li><i class="num">02</i><p>邀请关系与奖励发放需功能启用后由服务端记录，当前不发放蜜豆或优惠券。</p></li>
        <li><i class="num">03</i><p>不会以强制分享作为获取报告或检测结果的条件。</p></li>
      </ul>
    </div>
    <template #footer>
      <button type="button" class="btn btn--ghost btn--block" @click="emit('share-invite')">
        <Gift :size="16" :stroke-width="2" />
        分享邀请文案
      </button>
    </template>
  </SheetModal>

  <!-- 会员权益 -->
  <SheetModal v-model="openMember" title="会员权益" :sub="member?.hint">
    <div class="member">
      <div class="member__card">
        <div>
          <span class="eyebrow eyebrow--light">Current Tier</span>
          <b>{{ member?.level }}</b>
          <em>升级 {{ member?.nextLevel }}</em>
        </div>
        <Crown :size="36" :stroke-width="1.4" />
      </div>
      <div class="member__progress">
        <div class="member__progress-row">
          <span>检测进度</span>
          <span class="num">{{ member?.current }} / {{ member?.target }}</span>
        </div>
        <div class="member__bar"><i :style="{ width: `${memberPercent}%` }"></i></div>
        <p>每完成 1 次发质检测计 1 次进度。会员价格、权益与有效期需后台配置，支付未接入时不可开通。</p>
      </div>
      <ul class="member__perks">
        <li><Sparkles :size="15" :stroke-width="1.9" /><span><b>趋势对比报告</b><em>可在历史报告中选择两次检测对比</em></span></li>
        <li><Gift :size="15" :stroke-width="1.9" /><span><b>生日月权益</b><em>当月精选货架专属优惠（规划中）</em></span></li>
        <li><BookOpen :size="15" :stroke-width="1.9" /><span><b>成分手帖优先读</b><em>新成分解读提前开放（规划中）</em></span></li>
      </ul>
    </div>
    <template #footer>
      <button type="button" class="btn btn--ghost btn--block" disabled>会员开通 · 支付未接入</button>
    </template>
  </SheetModal>

  <!-- 订阅提醒 -->
  <SheetModal v-model="openReminder" title="订阅提醒" sub="订阅通道未配置，当前只保存本机偏好">
    <div class="toggles">
      <label class="toggle">
        <span><b>复测提醒</b><em>距离上次检测 21 天后提醒</em></span>
        <input v-model="reminders.retest" type="checkbox" />
        <i></i>
      </label>
      <label class="toggle">
        <span><b>每日打卡提醒</b><em>每天 20:00 提醒完成养护打卡</em></span>
        <input v-model="reminders.checkin" type="checkbox" />
        <i></i>
      </label>
      <label class="toggle">
        <span><b>成分手帖更新</b><em>每周 1 次，新成分解读上线时通知</em></span>
        <input v-model="reminders.notes" type="checkbox" />
        <i></i>
      </label>
    </div>
    <p class="privacy-row__note">微信订阅消息与短信通道尚未配置，开启开关不会真实推送。</p>
    <template #footer>
      <button type="button" class="btn btn--dark btn--block" @click="saveReminders">保存提醒设置</button>
    </template>
  </SheetModal>

  <!-- 隐私与授权 -->
  <SheetModal v-model="openPrivacy" title="隐私与授权" sub="你的照片与数据，始终由你决定去留">
    <div class="privacy-list">
      <div class="privacy-row">
        <span class="privacy-row__icon"><ShieldCheck :size="17" :stroke-width="1.9" /></span>
        <div><b>照片使用授权</b><p>{{ isRemote ? "确认后会上传照片，服务端保留期限待确认。" : "本机检查画质，离开检测流程后释放原图，不上传。" }}</p></div>
      </div>
      <div class="privacy-row">
        <span class="privacy-row__icon"><BookOpen :size="17" :stroke-width="1.9" /></span>
        <div><b>个性化推荐</b><p>{{ isRemote ? "推荐依据以接口实际返回为准。" : "按问卷规则排序，未检测时使用示例问卷。" }}</p></div>
      </div>
      <div class="privacy-row">
        <span class="privacy-row__icon"><Info :size="17" :stroke-width="1.9" /></span>
        <div><b>数据留存</b><p>{{ isRemote ? "远端数据由服务端管理，暂不支持在线导出或删除。" : "报告、问卷草稿、打卡日期和收藏保存在本机。导出包含养护笔记和当前标签页手记，不含原图或临时对话。" }}</p></div>
      </div>
    </div>
    <template #footer>
      <div v-if="!isRemote" class="privacy-actions">
        <button type="button" class="btn btn--ghost btn--block" @click="emit('export-data')">导出本机演示数据</button>
        <button type="button" class="btn btn--soft btn--block" @click="emit('delete-data')">
          <Trash2 :size="15" :stroke-width="2" /> 清除本机演示数据
        </button>
      </div>
    </template>
  </SheetModal>

  <!-- 意见反馈 -->
  <SheetModal v-model="openFeedback" title="意见反馈" sub="下载反馈草稿，仅保存到本机，不会发送">
    <div class="feedback">
      <div class="feedback__chips">
        <button
          v-for="tag in feedbackTags"
          :key="tag"
          type="button"
          class="chip"
          :class="{ 'is-active': feedbackText.includes(tag) }"
          @click="addTag(tag)"
        >
          {{ tag }}
        </button>
      </div>
      <textarea v-model="feedbackText" rows="4" maxlength="300" placeholder="具体说说发生了什么，或你希望小蜜怎么改进…" aria-label="反馈内容"></textarea>
      <span class="feedback__count num">{{ feedbackText.length }} / 300</span>
    </div>
    <template #footer>
      <button type="button" class="btn btn--dark btn--block" @click="submitFeedback">下载反馈草稿</button>
    </template>
  </SheetModal>

  <!-- 关于 -->
  <SheetModal v-model="openAbout" title="关于发小蜜" sub="懂你的发质，选对每一次洗护">
    <div class="about">
      <div class="about__brand">
        <img src="/assets/logo-full.png" alt="发小蜜品牌标识" />
      </div>
      <p class="about__desc">
        发小蜜是一个 AI 驱动的个人发质检测与精准洗护助手。通过「头皮照片 + 八道问卷」，帮你看懂自己的发质倾向，找到更合适的成分与产品，并看见推荐背后的依据。
      </p>
      <ul class="about__meta">
        <li><span>产品版本</span><b class="num">HairBee 2.0</b></li>
        <li><span>当前状态</span><b>{{ isRemote ? "远端接口模式" : "演示数据模式" }}</b></li>
        <li><span>手机号</span><b class="num">{{ overview?.user.phone ? maskPhone(overview.user.phone) : "未绑定" }}</b></li>
        <li><span>定位</span><b>日常护发参考，不构成医疗诊断</b></li>
      </ul>
      <button v-if="isRemote" type="button" class="about__reset about__logout" @click="emit('logout')">退出登录</button>
      <button v-else type="button" class="about__reset" @click="emit('reset-demo')">重置演示数据</button>
    </div>
  </SheetModal>
</template>

<style scoped>
/* ---------- 优惠券 ---------- */
.coupons {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.coupon {
  display: flex;
  align-items: stretch;
  border-radius: 18px;
  overflow: hidden;
  border: 1px solid var(--line);
  background: var(--surface);
}

.coupon.is-used {
  opacity: 0.55;
}

.coupon__amount {
  flex-shrink: 0;
  width: 84px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 12px 6px;
  background: var(--hb-gradient-warm);
}

.coupon__amount b {
  font-size: 22px;
  font-weight: 700;
  color: var(--rose-deep);
  line-height: 1.1;
}

.coupon__amount span {
  margin-top: 3px;
  font-size: 9.5px;
  color: var(--muted);
}

.coupon__main {
  flex: 1;
  min-width: 0;
  padding: 11px 12px;
}

.coupon__main h4 {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}

.coupon__main p {
  margin-top: 3px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
}

.coupon__main em {
  display: block;
  margin-top: 3px;
  font-style: normal;
  font-size: 10px;
  color: var(--faint);
}

.coupon__use {
  flex-shrink: 0;
  align-self: center;
  margin-right: 12px;
  height: 30px;
  padding: 0 12px;
  border-radius: 999px;
  background: var(--rose-soft);
  color: var(--rose-deep);
  font-size: 11px;
  font-weight: 600;
}

.coupon__use:disabled {
  background: var(--surface-3);
  color: var(--muted);
}

/* ---------- 蜜豆 ---------- */
.beans__hero {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px;
  border-radius: 18px;
  background: var(--hb-gradient-honey);
}

.beans__hero span {
  font-size: 11px;
  color: var(--honey-deep);
}

.beans__hero b {
  font-size: 32px;
  font-weight: 700;
  line-height: 1.1;
  color: var(--honey-deep);
}

.beans__hero em {
  font-style: normal;
  font-size: 10px;
  color: var(--honey-deep);
  opacity: 0.8;
}

.ledger {
  margin-top: 12px;
  padding: 0 4px;
}

.ledger li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 0;
  font-size: 12px;
  color: var(--ink-2);
}

.ledger li + li {
  border-top: 1px solid var(--line);
}

.ledger li span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.ledger li i {
  font-style: normal;
  width: 16px;
  height: 16px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  font-size: 10px;
  background: var(--hl-1, var(--rose-soft));
  color: var(--rose-deep);
}

.ledger li b {
  font-size: 13px;
  color: var(--rose-deep);
}

.beans__note {
  margin-top: 8px;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
}

/* ---------- 收藏 ---------- */
.sheet-loading {
  padding: 20px 0;
  text-align: center;
  font-size: 12px;
  color: var(--muted);
}

.favs {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.fav {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 8px;
  border-radius: 18px;
  border: 1px solid var(--line);
  background: var(--surface);
  text-align: left;
}

.fav__visual {
  width: 54px;
  height: 62px;
  border-radius: 12px;
  overflow: hidden;
  flex-shrink: 0;
}

.fav__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.fav__main em {
  font-style: normal;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: var(--honey-deep);
}

.fav__main b {
  font-family: var(--font-serif);
  font-size: 13px;
  color: var(--ink);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fav__main span {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.fav__main i {
  font-style: normal;
  font-size: 12px;
  font-weight: 700;
  color: var(--rose-deep);
}

.fav__main small {
  font-size: 10px;
  color: var(--muted);
}

.fav__chev {
  color: var(--faint);
  flex-shrink: 0;
}

.sheet-empty {
  padding: 18px 4px;
  font-size: 12px;
  line-height: 1.65;
  color: var(--muted);
}

.sheet-empty--center {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10px;
}

.sheet-empty--center p {
  font-size: 12px;
  line-height: 1.7;
  color: var(--muted);
}

/* ---------- 邀请 ---------- */
.invite-sheet__card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 16px;
  border-radius: 22px;
  background: var(--hb-gradient-honey);
  text-align: center;
}

.invite-sheet__card .eyebrow {
  margin-top: 4px;
  color: var(--honey-deep);
  opacity: 0.7;
}

.invite-sheet__card > b {
  font-size: 26px;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--honey-deep);
}

.invite-sheet__copy {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
  height: 30px;
  padding: 0 13px;
  border-radius: 999px;
  background: var(--surface);
  font-size: 11px;
  font-weight: 600;
  color: var(--honey-deep);
}

.invite-sheet__steps {
  margin-top: 14px;
  padding: 0 4px;
}

.invite-sheet__steps li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 9px 0;
}

.invite-sheet__steps li + li {
  border-top: 1px solid var(--line);
}

.invite-sheet__steps i {
  flex-shrink: 0;
  font-style: italic;
  font-size: 10.5px;
  font-weight: 700;
  color: var(--honey-deep);
  padding-top: 1px;
}

.invite-sheet__steps p {
  font-size: 12px;
  line-height: 1.65;
  color: var(--ink-2);
}

.invite-sheet__steps b {
  color: var(--rose-deep);
}

/* ---------- 会员 ---------- */
.member__card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 15px;
  border-radius: 20px;
  background: var(--hb-ink-deep);
  color: var(--hb-accent-soft);
}

.member__card .eyebrow {
  color: var(--hb-accent);
  opacity: 0.8;
}

.member__card b {
  display: block;
  margin-top: 2px;
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 700;
}

.member__card em {
  font-style: normal;
  font-size: 10px;
  opacity: 0.72;
}

.member__progress {
  margin-top: 14px;
}

.member__progress-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--muted);
}

.member__progress-row span:last-child {
  color: var(--ink);
  font-weight: 600;
}

.member__bar {
  height: 6px;
  margin-top: 7px;
  border-radius: 999px;
  background: var(--surface-3);
  overflow: hidden;
}

.member__bar i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--hb-primary);
}

.member__progress p {
  margin-top: 7px;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted);
}

.member__perks {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.member__perks li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  color: var(--honey-deep);
}

.member__perks svg {
  flex-shrink: 0;
  margin-top: 2px;
}

.member__perks b {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
}

.member__perks em {
  font-style: normal;
  font-size: 10.5px;
  color: var(--muted);
  line-height: 1.5;
}

/* ---------- 提醒开关 ---------- */
.toggles {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 0;
  cursor: pointer;
}

.toggle + .toggle {
  border-top: 1px solid var(--line);
}

.toggle b {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
}

.toggle em {
  display: block;
  margin-top: 2px;
  font-style: normal;
  font-size: 10.5px;
  color: var(--muted);
}

.toggle input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}

.toggle > i {
  position: relative;
  flex-shrink: 0;
  width: 42px;
  height: 25px;
  border-radius: 999px;
  background: var(--surface-3);
  transition: background 0.2s ease;
}

.toggle > i::after {
  content: "";
  position: absolute;
  top: 3px;
  left: 3px;
  width: 19px;
  height: 19px;
  border-radius: 50%;
  background: var(--surface);
  box-shadow: 0 1px 3px rgba(41, 36, 33, 0.18);
  transition: transform 0.2s var(--ease);
}

.toggle input:checked + i {
  background: var(--rose);
}

.toggle input:checked + i::after {
  transform: translateX(17px);
}

/* ---------- 隐私 ---------- */
.privacy-list {
  display: flex;
  flex-direction: column;
  gap: 13px;
}

.privacy-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.privacy-row__icon {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.privacy-row b {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
}

.privacy-row p {
  margin-top: 2px;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted);
}

.privacy-row__note {
  margin-top: 10px;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
}

.privacy-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

/* ---------- 反馈 ---------- */
.feedback__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.feedback textarea {
  width: 100%;
  margin-top: 11px;
  padding: 11px 12px;
  border-radius: 14px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  font-size: 12px;
  line-height: 1.65;
  color: var(--ink);
  resize: none;
}

.feedback textarea:focus {
  outline: none;
  border-color: var(--rose);
  box-shadow: 0 0 0 3px rgba(239, 98, 125, 0.12);
}

.feedback__count {
  display: block;
  margin-top: 5px;
  text-align: right;
  font-size: 10px;
  color: var(--faint);
}

/* ---------- 关于 ---------- */
.about {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.about__brand {
  display: flex;
  justify-content: center;
  padding: 6px 0;
}

.about__brand img {
  width: 132px;
  height: auto;
}

.about__desc {
  font-size: 11.5px;
  line-height: 1.75;
  color: var(--ink-3);
}

.about__meta {
  padding: 2px 0;
}

.about__meta li {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 0;
}

.about__meta li + li {
  border-top: 1px solid var(--line);
}

.about__meta span {
  flex-shrink: 0;
  font-size: 10.5px;
  color: var(--muted);
}

.about__meta b {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink);
  text-align: right;
}

.about__reset {
  align-self: center;
  height: 34px;
  padding: 0 16px;
  border-radius: 999px;
  border: 1px solid var(--line);
  font-size: 11.5px;
  color: var(--muted);
  background: var(--surface);
}

.about__logout {
  color: var(--rose-deep);
  border-color: rgba(223, 91, 108, 0.28);
  background: var(--rose-soft);
}
</style>
