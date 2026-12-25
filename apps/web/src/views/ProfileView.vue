<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowUpRight,
  Bell,
  BookOpen,
  Check,
  ChevronRight,
  Copy,
  Crown,
  FlaskConical,
  Gift,
  Heart,
  Info,
  MessageSquareText,
  Settings,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Ticket,
  Trash2,
  TrendingUp,
} from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api } from "@/services";
import { request } from "@/services/http";
import { clearSession } from "@/services/session";
import { logoutRemote } from "@/services/httpAdapter";
import { maskPhone, resetDemoData, store } from "@/store";
import { toast } from "@/composables/useToast";
import type { ProfileOverview } from "@/services/types";
import type { ProductDetailResult } from "@/services/types";

const router = useRouter();
/** remote 模式下手机号绑定是「发验证码 → 校验绑定」两步，mock 模式保持原单步演示 */
const isRemote = api.mode === "remote";
const overview = ref<ProfileOverview | null>(null);
const loading = ref(true);
const checking = ref(false);

const load = async () => {
  overview.value = await api.getProfileOverview();
  loading.value = false;
};
onMounted(load);

/* ---------- 弹层状态 ---------- */
const bindOpen = ref(false);
const phoneDraft = ref("");
const codeDraft = ref("");
const sendingCode = ref(false);
const codeSent = ref(false);
const codeHint = ref("");
const resendAfter = ref(0);
const binding = ref(false);
const couponsOpen = ref(false);
const beansOpen = ref(false);
const favoritesOpen = ref(false);
const inviteOpen = ref(false);
const memberOpen = ref(false);
const reminderOpen = ref(false);
const privacyOpen = ref(false);
const feedbackOpen = ref(false);
const aboutOpen = ref(false);
const favoritesLoading = ref(false);
const favoriteItems = ref<ProductDetailResult[]>([]);

const reminders = reactive({
  retest: true,
  checkin: true,
  notes: false,
});
const feedbackText = ref("");

const checkin = computed(() => overview.value?.checkin ?? null);
const user = computed(() => overview.value?.user ?? null);
const beans = computed(() => overview.value?.beans ?? 0);
const couponCount = computed(() => overview.value?.couponCount ?? 0);
const favoriteCount = computed(() => overview.value?.favoriteCount ?? 0);
const reportCount = computed(() => overview.value?.reportCount ?? 0);
const member = computed(() => overview.value?.member ?? null);
const nextMilestone = computed(() => {
  const list = checkin.value?.milestones ?? [];
  return list.find((item) => !item.unlocked) ?? list[list.length - 1] ?? null;
});
const checkinStageText = computed(() => {
  if (!checkin.value) return "";
  if (checkin.value.todayChecked) {
    const next = nextMilestone.value;
    return next ? `已打卡 · 第 ${next.day} 天解锁${next.title}` : "本轮 21 天已完成，继续保持";
  }
  const today = checkin.value.milestones.find((item) => item.day === checkin.value?.displayDay);
  return today ? `今天打卡解锁：${today.title}` : "每天 1 分钟，记录头皮变化";
});
const memberPercent = computed(() => {
  if (!member.value) return 0;
  return Math.round((member.value.current / member.value.target) * 100);
});

/* ---------- 打卡 ---------- */
const handleCheckin = async () => {
  if (checking.value || checkin.value?.todayChecked) return;
  checking.value = true;
  try {
    const result = await api.checkIn();
    if (overview.value) {
      overview.value.checkin = result.status;
      overview.value.beans = result.beans;
    }
    if (result.awarded) {
      const unlocked = result.status.milestones.find((item) => item.day === result.day && item.unlocked);
      if (unlocked) {
        toast(`打卡成功 +${result.rewardPoints} 蜜豆，解锁「${unlocked.title}」`, "success", 2800);
      } else {
        toast(`打卡成功，+${result.rewardPoints} 蜜豆`, "success");
      }
    }
  } catch (err) {
    toast(err instanceof Error ? err.message : "打卡失败，请稍后再试", "warn");
  } finally {
    checking.value = false;
  }
};

/* ---------- 绑定手机号 ---------- */
const openBind = () => {
  phoneDraft.value = "";
  codeDraft.value = "";
  codeSent.value = false;
  codeHint.value = "";
  resendAfter.value = 0;
  bindOpen.value = true;
};

/** remote：第一步发送验证码（后端本地适配器会在非生产环境回传 dev_code） */
const sendCode = async () => {
  const phone = phoneDraft.value.replace(/\s+/g, "");
  if (!/^1[3-9]\d{9}$/.test(phone)) {
    toast("请输入正确的 11 位手机号", "warn");
    return;
  }
  if (sendingCode.value || resendAfter.value > 0) return;
  sendingCode.value = true;
  try {
    const res = await request<Record<string, unknown>>("POST", "/user-center/phone/send-code", { body: { phone } });
    codeSent.value = true;
    const devCode = typeof res.dev_code === "string" ? res.dev_code : "";
    codeHint.value = devCode
      ? `本地开发环境验证码：${devCode}（仅非生产环境返回）`
      : "验证码已发送，5 分钟内有效。";
    if (devCode) codeDraft.value = devCode;
    const wait = Number(res.resend_after);
    resendAfter.value = Number.isFinite(wait) && wait > 0 ? Math.ceil(wait) : 60;
    const timer = window.setInterval(() => {
      resendAfter.value = Math.max(0, resendAfter.value - 1);
      if (resendAfter.value === 0) window.clearInterval(timer);
    }, 1000);
    toast("验证码已发送", "success");
  } catch (err) {
    toast(err instanceof Error ? err.message : "验证码发送失败，请稍后再试", "warn");
  } finally {
    sendingCode.value = false;
  }
};

const submitBind = async () => {
  const phone = phoneDraft.value.replace(/\s+/g, "");
  if (!/^1[3-9]\d{9}$/.test(phone)) {
    toast("请输入正确的 11 位手机号", "warn");
    return;
  }
  if (isRemote) {
    if (!/^\d{6}$/.test(codeDraft.value.trim())) {
      toast("请填写 6 位短信验证码", "warn");
      return;
    }
    // adapter.updatePhone 会读取本机暂存的验证码完成 /phone/bind
    window.sessionStorage.setItem("fxm:remote:phoneCode", codeDraft.value.trim());
  }
  binding.value = true;
  try {
    const result = await api.updatePhone(phone);
    if (overview.value) overview.value.user.phone = phone;
    bindOpen.value = false;
    toast(`绑定成功：${result.phoneMasked}`, "success");
  } catch (err) {
    toast(err instanceof Error ? err.message : "绑定失败，请稍后再试", "warn");
  } finally {
    binding.value = false;
  }
};

/* ---------- 退出登录 ---------- */
const logout = async () => {
  aboutOpen.value = false;
  if (isRemote) await logoutRemote();
  clearSession();
  store.favorites = [];
  toast("已退出登录", "success");
  router.replace("/home");
};

/* ---------- 收藏 ---------- */
const openFavorites = async () => {
  favoritesOpen.value = true;
  favoritesLoading.value = true;
  try {
    const ids = [...store.favorites];
    const fetched = await Promise.all(ids.map((id) => api.getProduct(id).catch(() => null)));
    favoriteItems.value = fetched.filter(Boolean) as ProductDetailResult[];
  } finally {
    favoritesLoading.value = false;
  }
};

const openProduct = (id: string) => {
  favoritesOpen.value = false;
  router.push(`/product/${id}`);
};

/* ---------- 复制 ---------- */
const copyText = async (text: string, successMsg: string) => {
  try {
    await navigator.clipboard.writeText(text);
    toast(successMsg, "success");
  } catch {
    toast(`请长按复制：${text}`);
  }
};

const inviteCode = "FXM8827";
const copyInvite = () => copyText(inviteCode, "邀请码已复制，发给好友吧");
const shareInvite = async () => {
  const text = `我在用发小蜜测发质，挺准的。用我的邀请码 ${inviteCode}，我们各得 200 蜜豆和 1 张 8 折券。`;
  if (navigator.share) {
    try {
      await navigator.share({ title: "发小蜜 · 邀请有礼", text });
      return;
    } catch {
      return;
    }
  }
  copyText(text, "邀请文案已复制，去粘贴给好友吧");
};

const saveReminders = () => {
  reminderOpen.value = false;
  toast("提醒设置已保存", "success");
};

const submitFeedback = () => {
  if (feedbackText.value.trim().length < 4) {
    toast("再多写几个字，方便小蜜理解你的问题", "warn");
    return;
  }
  feedbackOpen.value = false;
  feedbackText.value = "";
  toast("收到你的反馈，我们会认真读完", "success");
};

const resetAll = () => {
  resetDemoData();
  aboutOpen.value = false;
  load();
  toast("演示数据已重置", "success");
};

const openTool = (key: string) => {
  if (key === "ingredients") router.push("/ingredients");
  else if (key === "history") router.push("/history");
  else if (key === "reminder") reminderOpen.value = true;
  else if (key === "invite") inviteOpen.value = true;
};

const goCoupons = () => {
  couponsOpen.value = false;
  router.push("/products");
};
</script>

<template>
  <div class="page page--tab profile">
    <!-- 顶栏 -->
    <header class="profile-top">
      <div class="profile-top__title">
        <span class="eyebrow eyebrow--plain">My Honey Lab</span>
        <h1 class="display">我的发小蜜</h1>
      </div>
      <div class="profile-top__actions">
        <button type="button" class="icon-btn" aria-label="设置" @click="aboutOpen = true">
          <Settings :size="18" :stroke-width="1.9" />
        </button>
      </div>
    </header>

    <div v-if="loading" class="profile-skeleton page-pad">
      <div class="profile-skeleton__hero"></div>
      <div class="profile-skeleton__card"></div>
    </div>

    <template v-else-if="overview && user && checkin && member">
      <!-- 会员主卡 -->
      <section class="page-pad">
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
            <button type="button" class="mcard__bind" @click="openBind">
              {{ user.phone ? "更换" : "绑定手机号" }}
            </button>
          </div>

          <div class="mcard__assets">
            <div class="mcard__assets-head">
              <span>我的权益</span>
              <button type="button" @click="memberOpen = true">更多 <ChevronRight :size="12" :stroke-width="2.2" /></button>
            </div>
            <div class="mcard__stats">
              <button type="button" @click="couponsOpen = true">
                <b class="num">{{ couponCount }}</b>
                <span>优惠券</span>
              </button>
              <button type="button" @click="beansOpen = true">
                <b class="num">{{ beans }}</b>
                <span>蜜豆</span>
              </button>
              <button type="button" @click="openFavorites">
                <b class="num">{{ favoriteCount }}</b>
                <span>收藏</span>
              </button>
              <button type="button" @click="router.push('/history')">
                <b class="num">{{ reportCount }}</b>
                <span>报告</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      <!-- 21 天养护打卡 -->
      <section class="page-pad profile-sec">
        <div class="checkin" :class="{ 'is-done': checkin.todayChecked }">
          <div class="checkin__head">
            <div class="checkin__titles">
              <h3 class="checkin__title">21 天养护打卡</h3>
              <p class="checkin__sub">
                {{ checkin.todayChecked ? "今日已完成" : `已连续 ${checkin.streak} 天` }} · 当前第
                <b class="num">{{ checkin.displayDay }}</b> / 21 天
              </p>
            </div>
            <div class="checkin__reward">
              <b class="num">+{{ checkin.nextReward }}</b>
              <span>{{ checkin.todayChecked ? "明日蜜豆" : "下次蜜豆" }}</span>
            </div>
          </div>

          <div class="checkin__track" aria-hidden="true">
            <span
              v-for="day in 21"
              :key="day"
              class="checkin__cell"
              :class="{
                'is-done': day <= checkin.streak,
                'is-today': day === checkin.displayDay && !checkin.todayChecked,
                'is-flag': [7, 14, 21].includes(day),
              }"
            ></span>
          </div>

          <div class="checkin__foot">
            <button type="button" class="checkin__stage" @click="router.push('/checkin')">
              <span>{{ checkinStageText }}</span>
              <ChevronRight :size="13" :stroke-width="2" />
            </button>
            <button
              type="button"
              class="btn btn--primary btn--sm checkin__btn"
              :class="{ 'is-done': checkin.todayChecked }"
              :disabled="checkin.todayChecked || checking"
              @click="handleCheckin"
            >
              <Check v-if="checkin.todayChecked" :size="14" :stroke-width="2.8" />
              {{ checkin.todayChecked ? "今日已打卡" : checking ? "打卡中…" : "立即打卡" }}
            </button>
          </div>
        </div>
      </section>

      <!-- 优惠券 / 会员 -->
      <section class="page-pad profile-sec profile-sec--tight">
        <div class="duo">
          <button type="button" class="duo__card" @click="couponsOpen = true">
            <span class="duo__icon duo__icon--rose"><Ticket :size="19" :stroke-width="1.9" /></span>
            <span class="duo__body">
              <b><span class="num">{{ couponCount }}</span> 张可用</b>
              <em>优惠券</em>
            </span>
            <ChevronRight :size="15" :stroke-width="2" class="duo__chev" />
          </button>
          <button type="button" class="duo__card" @click="memberOpen = true">
            <span class="duo__icon duo__icon--honey"><Crown :size="19" :stroke-width="1.9" /></span>
            <span class="duo__body">
              <b>{{ member.level }}</b>
              <em>会员权益</em>
            </span>
            <ChevronRight :size="15" :stroke-width="2" class="duo__chev" />
          </button>
        </div>
      </section>

      <!-- 邀请有礼 -->
      <section class="page-pad profile-sec profile-sec--tight">
        <div class="invite">
          <span class="invite__icon"><Gift :size="21" :stroke-width="1.9" /></span>
          <div class="invite__text">
            <b>邀请有礼</b>
            <p>好友完成检测，双方各得 200 蜜豆 + 8 折券</p>
          </div>
          <button type="button" class="btn btn--dark btn--sm invite__btn" @click="inviteOpen = true">去邀请</button>
        </div>
      </section>

      <!-- 常用工具 -->
      <section class="page-pad profile-sec">
        <div class="profile-sechead">
          <h2 class="display">常用工具</h2>
          <span class="num">QUICK TOOLS</span>
        </div>
        <div class="tools">
          <button type="button" class="tool" @click="openTool('ingredients')">
            <span class="tool__icon tool__icon--sage"><FlaskConical :size="20" :stroke-width="1.9" /></span>
            <b>成分查询</b>
            <em>看懂配方</em>
          </button>
          <button type="button" class="tool" @click="openTool('history')">
            <span class="tool__icon tool__icon--rose"><TrendingUp :size="20" :stroke-width="1.9" /></span>
            <b>趋势记录</b>
            <em>状态变化</em>
          </button>
          <button type="button" class="tool" @click="openTool('reminder')">
            <span class="tool__icon tool__icon--honey"><Bell :size="20" :stroke-width="1.9" /></span>
            <b>订阅提醒</b>
            <em>复测打卡</em>
          </button>
          <button type="button" class="tool" @click="openTool('invite')">
            <span class="tool__icon tool__icon--peach"><Gift :size="20" :stroke-width="1.9" /></span>
            <b>邀请好友</b>
            <em>各得蜜豆</em>
          </button>
        </div>
      </section>

      <!-- 会员与安全 -->
      <section class="page-pad profile-sec">
        <div class="profile-sechead">
          <h2 class="display">会员与安全</h2>
          <span class="num">ACCOUNT & CARE</span>
        </div>
        <div class="rows">
          <button type="button" class="row" @click="memberOpen = true">
            <span class="row__icon row__icon--honey"><Crown :size="17" :stroke-width="1.9" /></span>
            <span class="row__text"><b>会员权益</b><em>{{ member.level }} · {{ member.hint }}</em></span>
            <ChevronRight :size="16" :stroke-width="2" class="row__chev" />
          </button>
          <button type="button" class="row" @click="privacyOpen = true">
            <span class="row__icon row__icon--sage"><ShieldCheck :size="17" :stroke-width="1.9" /></span>
            <span class="row__text"><b>隐私与授权</b><em>照片 30 天自动删除 · 可随时撤回</em></span>
            <ChevronRight :size="16" :stroke-width="2" class="row__chev" />
          </button>
          <button type="button" class="row" @click="feedbackOpen = true">
            <span class="row__icon row__icon--rose"><MessageSquareText :size="17" :stroke-width="1.9" /></span>
            <span class="row__text"><b>意见反馈</b><em>报告不准、功能建议，都可以说</em></span>
            <ChevronRight :size="16" :stroke-width="2" class="row__chev" />
          </button>
          <button type="button" class="row" @click="aboutOpen = true">
            <span class="row__icon row__icon--plain"><Info :size="17" :stroke-width="1.9" /></span>
            <span class="row__text"><b>关于发小蜜</b><em>v2.0.0 · 小蜜工作室</em></span>
            <ChevronRight :size="16" :stroke-width="2" class="row__chev" />
          </button>
        </div>
      </section>

      <footer class="profile-foot">
        <span class="serif">发小蜜</span>
        <em class="num">FA XIAO MI · HAIR ATELIER</em>
        <p>日常护发参考，不替代医疗诊断</p>
      </footer>
    </template>

    <!-- 绑定手机号 -->
    <SheetModal v-model="bindOpen" :title="user?.phone ? '更换绑定手机号' : '绑定手机号'" sub="仅用于同步检测记录与报告，不用于营销推送">
      <div class="bind">
        <p v-if="user?.phone" class="bind__current">当前绑定：<b class="num">{{ maskPhone(user.phone) }}</b></p>
        <label class="field bind__field">
          <span class="bind__prefix num">+86</span>
          <input
            v-model="phoneDraft"
            type="tel"
            inputmode="numeric"
            maxlength="11"
            placeholder="请输入 11 位手机号"
            aria-label="手机号"
          />
        </label>

        <!-- remote：真实短信服务为两步验证（发验证码 → 校验绑定） -->
        <template v-if="isRemote">
          <div class="bind__code">
            <label class="field bind__field">
              <span class="bind__prefix num">#</span>
              <input
                v-model="codeDraft"
                type="tel"
                inputmode="numeric"
                maxlength="6"
                placeholder="6 位短信验证码"
                aria-label="短信验证码"
              />
            </label>
            <button
              type="button"
              class="btn btn--ghost btn--sm bind__code-btn"
              :disabled="sendingCode || resendAfter > 0"
              @click="sendCode"
            >
              {{ sendingCode ? "发送中…" : resendAfter > 0 ? `${resendAfter}s 后重发` : codeSent ? "重新发送" : "获取验证码" }}
            </button>
          </div>
          <p v-if="codeHint" class="bind__hint bind__hint--code">{{ codeHint }}</p>
        </template>

        <p class="bind__hint"><ShieldCheck :size="12" :stroke-width="2" /> 手机号会加密保存，仅你本人可见；可随时在隐私设置中解绑。</p>
      </div>
      <template #footer>
        <button type="button" class="btn btn--primary btn--block" :disabled="binding" @click="submitBind">
          <Smartphone :size="16" :stroke-width="2" />
          {{ binding ? "绑定中…" : user?.phone ? "确认更换" : "确认绑定" }}
        </button>
      </template>
    </SheetModal>

    <!-- 优惠券 -->
    <SheetModal v-model="couponsOpen" title="我的优惠券" sub="结算时自动匹配最优券，不与其他活动叠加">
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
          <button type="button" class="coupon__use" :disabled="coupon.used" @click="goCoupons">
            {{ coupon.used ? "已使用" : "去使用" }}
          </button>
        </article>
        <p v-if="!overview?.coupons?.length" class="sheet-empty">暂时没有可用优惠券，去邀请好友或完成打卡领取吧。</p>
      </div>
    </SheetModal>

    <!-- 蜜豆 -->
    <SheetModal v-model="beansOpen" title="我的蜜豆" :sub="`当前余额 ${beans} 蜜豆 · 可抵扣或兑换权益`">
      <div class="beans">
        <div class="beans__hero">
          <span>蜜豆余额</span>
          <b class="num">{{ beans }}</b>
          <em>100 蜜豆 ≈ ¥10 抵扣额度（演示）</em>
        </div>
        <ul class="ledger">
          <li><span><i class="is-plus">+</i>完成发质检测</span><b class="num">+30</b></li>
          <li><span><i class="is-plus">+</i>21 天养护打卡</span><b class="num">+{{ checkin?.streak ? Math.min(checkin.streak * 5, 100) : 20 }}</b></li>
          <li><span><i class="is-plus">+</i>新蜜见面礼</span><b class="num">+70</b></li>
        </ul>
        <p class="beans__note">蜜豆可通过打卡、检测、邀请好友获得；具体抵扣规则以官方活动页为准。</p>
      </div>
    </SheetModal>

    <!-- 收藏 -->
    <SheetModal v-model="favoritesOpen" title="我的收藏" :sub="`共 ${favoriteCount} 款 · 按你的发质匹配度排序`">
      <div v-if="favoritesLoading" class="sheet-loading">正在整理你的收藏…</div>
      <div v-else-if="favoriteItems.length" class="favs">
        <button v-for="item in favoriteItems" :key="item.product.id" type="button" class="fav" @click="openProduct(item.product.id)">
          <span class="fav__visual"><ProductVisual :product="item.product" variant="mini" /></span>
          <span class="fav__main">
            <em>{{ item.product.brand }}</em>
            <b>{{ item.product.name }}</b>
            <span><i class="num">¥{{ item.product.price }}</i><small>匹配 {{ item.fitScore }}%</small></span>
          </span>
          <ChevronRight :size="16" :stroke-width="2" class="fav__chev" />
        </button>
      </div>
      <div v-else class="sheet-empty sheet-empty--center">
        <BeeAvatar :size="60" ring />
        <p>还没有收藏的产品。<br />在精选货架点亮小爱心，就会出现在这里。</p>
        <button type="button" class="btn btn--primary btn--sm" @click="favoritesOpen = false; router.push('/products')">去逛逛</button>
      </div>
    </SheetModal>

    <!-- 邀请 -->
    <SheetModal v-model="inviteOpen" title="邀请有礼" sub="好友完成首次发质检测，双方各得奖励">
      <div class="invite-sheet">
        <div class="invite-sheet__card">
          <BeeAvatar :size="58" ring />
          <span class="eyebrow eyebrow--light">Invite Code</span>
          <b class="num">{{ inviteCode }}</b>
          <button type="button" class="invite-sheet__copy" @click="copyInvite"><Copy :size="13" :stroke-width="2.2" /> 复制邀请码</button>
        </div>
        <ul class="invite-sheet__steps">
          <li><i class="num">01</i><p>把邀请码发给好友，好友在检测前填写。</p></li>
          <li><i class="num">02</i><p>好友完成首次检测，你得 <b>200 蜜豆</b>。</p></li>
          <li><i class="num">03</i><p>好友同步获得 <b>200 蜜豆 + 1 张 8 折券</b>。</p></li>
        </ul>
      </div>
      <template #footer>
        <button type="button" class="btn btn--primary btn--block" @click="shareInvite">
          <Gift :size="16" :stroke-width="2" />
          分享给好友
        </button>
      </template>
    </SheetModal>

    <!-- 会员权益 -->
    <SheetModal v-model="memberOpen" title="会员权益" :sub="member?.hint">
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
          <p>每完成 1 次发质检测计 1 次进度，升级后享趋势对比、生日月折扣与新品优先体验。</p>
        </div>
        <ul class="member__perks">
          <li><Sparkles :size="15" :stroke-width="1.9" /><span><b>趋势对比报告</b><em>自动叠加历次检测，看到变化曲线</em></span></li>
          <li><Gift :size="15" :stroke-width="1.9" /><span><b>生日月 8 折</b><em>当月精选货架专属优惠</em></span></li>
          <li><BookOpen :size="15" :stroke-width="1.9" /><span><b>成分手帖优先读</b><em>新成分解读提前 7 天开放</em></span></li>
        </ul>
      </div>
      <template #footer>
        <button type="button" class="btn btn--primary btn--block" @click="memberOpen = false; router.push('/detect/photo')">
          去完成一次检测
        </button>
      </template>
    </SheetModal>

    <!-- 订阅提醒 -->
    <SheetModal v-model="reminderOpen" title="订阅提醒" sub="只在需要的时候轻轻提醒你，可随时关闭">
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
      <template #footer>
        <button type="button" class="btn btn--dark btn--block" @click="saveReminders">保存提醒设置</button>
      </template>
    </SheetModal>

    <!-- 隐私与授权 -->
    <SheetModal v-model="privacyOpen" title="隐私与授权" sub="你的照片与数据，始终由你决定去留">
      <div class="privacy-list">
        <div class="privacy-row">
          <span class="privacy-row__icon"><ShieldCheck :size="17" :stroke-width="1.9" /></span>
          <div><b>照片使用授权</b><p>当前：仅本次分析使用。原始照片 30 天内自动删除，报告不保存原图。</p></div>
        </div>
        <div class="privacy-row">
          <span class="privacy-row__icon"><BookOpen :size="17" :stroke-width="1.9" /></span>
          <div><b>个性化推荐</b><p>当前：已开启。仅使用你的问卷与报告结果排序，不影响广告披露。</p></div>
        </div>
        <div class="privacy-row">
          <span class="privacy-row__icon"><Info :size="17" :stroke-width="1.9" /></span>
          <div><b>数据留存</b><p>报告与打卡记录保存在本机；登录后同步至云端，仅你本人可见。</p></div>
        </div>
      </div>
      <template #footer>
        <div class="privacy-actions">
          <button type="button" class="btn btn--ghost btn--block" @click="privacyOpen = false; toast('已生成你的数据副本（演示）', 'success')">导出我的数据</button>
          <button type="button" class="btn btn--soft btn--block" @click="privacyOpen = false; toast('已提交删除申请（演示），24 小时内完成', 'success', 2600)">
            <Trash2 :size="15" :stroke-width="2" /> 申请删除全部数据
          </button>
        </div>
      </template>
    </SheetModal>

    <!-- 意见反馈 -->
    <SheetModal v-model="feedbackOpen" title="意见反馈" sub="你的每一条反馈，都会进入小蜜的改进清单">
      <div class="feedback">
        <div class="feedback__chips">
          <button
            v-for="tag in ['报告不够准', '希望加功能', '产品推荐问题', '体验很顺畅']"
            :key="tag"
            type="button"
            class="chip"
            :class="{ 'is-active': feedbackText.includes(tag) }"
            @click="feedbackText = feedbackText.includes(tag) ? feedbackText.replace(tag, '') : `${tag}：${feedbackText}`"
          >
            {{ tag }}
          </button>
        </div>
        <textarea
          v-model="feedbackText"
          rows="4"
          maxlength="300"
          placeholder="具体说说发生了什么，或你希望小蜜怎么改进…"
          aria-label="反馈内容"
        ></textarea>
        <span class="feedback__count num">{{ feedbackText.length }} / 300</span>
      </div>
      <template #footer>
        <button type="button" class="btn btn--dark btn--block" @click="submitFeedback">提交反馈</button>
      </template>
    </SheetModal>

    <!-- 关于 -->
    <SheetModal v-model="aboutOpen" title="关于发小蜜" sub="先懂头皮，再选洗发水">
      <div class="about">
        <div class="about__brand">
          <img src="/assets/logo-full.png" alt="发小蜜品牌标识" />
        </div>
        <p class="about__desc">
          发小蜜是一个 AI 驱动的个人发质检测与精准洗护助手。通过「头皮照片 + 八道问卷」，帮你看懂自己的发质倾向，找到更合适的成分与产品，并看见推荐背后的依据。
        </p>
        <ul class="about__meta">
          <li><span>版本</span><b class="num">v2.0.0 · Stage 2</b></li>
          <li><span>模型</span><b class="num">faxiaomi-hair-engine-v2.0</b></li>
          <li><span>定位</span><b>日常护发参考，不构成医疗诊断</b></li>
          <li><span>反馈</span><b>hello@faxiaomi.example</b></li>
        </ul>
        <button v-if="isRemote" type="button" class="about__reset about__logout" @click="logout">退出登录</button>
        <button v-else type="button" class="about__reset" @click="resetAll">重置演示数据</button>
      </div>
    </SheetModal>
  </div>
</template>

<style scoped>
.profile {
  padding-bottom: calc(var(--tabbar-space) + 4px);
}

.profile-top {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  padding: calc(env(safe-area-inset-top, 0px) + 18px) var(--pad-x) 12px;
}

.profile-top__title .eyebrow {
  margin-bottom: 5px;
}

.profile-top__title h1 {
  font-size: clamp(26px, 7.4vw, 31px);
  line-height: 1.2;
}

.profile-top__actions {
  display: flex;
  gap: 8px;
  padding-bottom: 2px;
}

.profile-skeleton {
  padding-top: 6px;
}

.profile-skeleton__hero {
  height: 226px;
  border-radius: 28px;
  background: linear-gradient(100deg, #f0ddd0 20%, #faece2 40%, #f0ddd0 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.profile-skeleton__card {
  height: 156px;
  margin-top: 14px;
  border-radius: 24px;
  background: #f6ede3;
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

/* ---------- 会员主卡 ---------- */
.mcard {
  position: relative;
  padding: 18px 15px 14px;
  border-radius: 28px;
  overflow: hidden;
  color: #fff5e8;
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(255, 208, 140, 0.42) 0%, rgba(255, 208, 140, 0) 62%),
    linear-gradient(148deg, #b23c52 0%, #d25768 30%, #eb7f61 68%, #f3b15d 114%);
  box-shadow: 0 28px 50px -28px rgba(170, 74, 62, 0.68), inset 0 1px 0 rgba(255, 255, 255, 0.24);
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
  color: #fff8ee;
  letter-spacing: 0.02em;
}

.mcard__uid {
  display: block;
  margin-top: 2px;
  font-size: 9px;
  letter-spacing: 0.1em;
  color: rgba(255, 244, 228, 0.72);
  white-space: nowrap;
}

.mcard__sub {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 5px;
  font-size: 10px;
  color: rgba(255, 244, 228, 0.86);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.mcard__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: rgba(255, 244, 228, 0.55);
  flex-shrink: 0;
}

.mcard__dot--on {
  background: #c6ebc2;
  box-shadow: 0 0 0 3px rgba(198, 235, 194, 0.22);
}

.mcard__bind {
  flex-shrink: 0;
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(255, 250, 242, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.34);
  color: #fff8ee;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  backdrop-filter: blur(6px);
  transition: transform 0.16s var(--ease), background 0.2s ease;
}

.mcard__bind:active {
  transform: scale(0.95);
  background: rgba(255, 250, 242, 0.26);
}

.mcard__assets {
  position: relative;
  margin-top: 14px;
  padding: 10px 6px 9px;
  border-radius: 18px;
  background: rgba(44, 20, 14, 0.17);
  border: 1px solid rgba(255, 255, 255, 0.16);
  backdrop-filter: blur(8px);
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
  color: rgba(255, 246, 234, 0.9);
}

.mcard__assets-head button {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  font-size: 10px;
  color: rgba(255, 244, 228, 0.7);
  white-space: nowrap;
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
  color: #fffaf1;
}

.mcard__stats span {
  font-size: 10px;
  color: rgba(255, 244, 228, 0.8);
  line-height: 1.4;
}

/* ---------- 区块 ---------- */
.profile-sec {
  margin-top: 22px;
}

.profile-sec--tight {
  margin-top: 10px;
}

/* 打卡卡 */
.checkin {
  padding: 15px 15px 14px;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 26px;
  box-shadow: var(--shadow-1);
}

.checkin.is-done {
  background: linear-gradient(160deg, #fffdf8 0%, #fdf6ea 100%);
}

.checkin__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.checkin__titles {
  min-width: 0;
}

.checkin__title {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  line-height: 1.3;
  color: var(--ink);
  letter-spacing: 0.01em;
  white-space: nowrap;
}

.checkin__sub {
  margin-top: 5px;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.5;
  white-space: nowrap;
}

.checkin__sub b {
  color: var(--ink);
  font-weight: 700;
  font-size: 12px;
}

.checkin__reward {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-width: 62px;
  padding: 6px 9px 5px;
  border-radius: 14px;
  background: var(--honey-soft);
  line-height: 1.15;
}

.checkin__reward b {
  font-size: 19px;
  font-weight: 700;
  color: #9a6516;
}

.checkin__reward span {
  margin-top: 2px;
  font-size: 9px;
  color: var(--honey-deep);
  white-space: nowrap;
}

.checkin__track {
  display: flex;
  gap: 4px;
  margin-top: 14px;
}

.checkin__cell {
  flex: 1;
  height: 5px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.09);
  transition: background 0.3s ease;
}

.checkin__cell.is-flag {
  background: rgba(165, 109, 28, 0.22);
}

.checkin__cell.is-done {
  background: linear-gradient(90deg, #e9aa48, #d68d2c);
}

.checkin__cell.is-today {
  background: var(--rose);
  box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.16);
}

.checkin__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 13px;
}

.checkin__stage {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  min-width: 0;
  font-size: 10.8px;
  color: var(--muted);
  text-align: left;
}

.checkin__stage span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.checkin__stage svg {
  flex-shrink: 0;
  color: var(--faint);
}

.checkin__btn {
  flex-shrink: 0;
  min-height: 42px;
  padding: 0 20px;
  font-size: 13px;
  letter-spacing: 0.04em;
}

.checkin__btn.is-done {
  background: var(--surface-3);
  color: var(--ink-3);
  box-shadow: none;
  opacity: 1;
}

/* 双卡 */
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
  min-height: 76px;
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
  width: 38px;
  height: 38px;
  border-radius: 13px;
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
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.duo__body b .num {
  font-size: 17px;
  margin-right: 1px;
}

.duo__body em {
  font-style: normal;
  font-size: 10px;
  color: var(--muted);
  line-height: 1.3;
  white-space: nowrap;
}

.duo__chev {
  flex-shrink: 0;
  color: var(--faint);
}

/* 邀请 */
.invite {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 12px 12px 12px 13px;
  border-radius: 24px;
  background:
    radial-gradient(70% 100% at 100% 0%, #fff3cf 0%, rgba(255, 243, 207, 0) 64%),
    linear-gradient(135deg, #fbe5b0 0%, #f3c96f 100%);
  border: 1px solid rgba(255, 255, 255, 0.62);
  box-shadow: 0 18px 34px -26px rgba(170, 118, 36, 0.6);
}

.invite__icon {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 13px;
  background: rgba(255, 252, 244, 0.72);
  color: #96611a;
  flex-shrink: 0;
}

.invite__text {
  flex: 1;
  min-width: 0;
}

.invite__text b {
  display: block;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  color: #4c3010;
  line-height: 1.3;
}

.invite__text p {
  margin-top: 2px;
  font-size: 10px;
  line-height: 1.5;
  color: rgba(76, 48, 16, 0.78);
  text-wrap: pretty;
}

.invite__btn {
  flex-shrink: 0;
  min-height: 38px;
  padding: 0 14px;
  font-size: 12px;
}

/* 区块标题 */
.profile-sechead {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 11px;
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

/* 工具 4 等分 */
.tools {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.tool {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0;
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
  width: 40px;
  height: 40px;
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
  background: var(--peach-soft);
  color: #b9592d;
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

/* 列表 */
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

/* ---------- 弹层内容 ---------- */
.bind__current {
  margin-bottom: 10px;
  font-size: 12px;
  color: var(--muted);
}

.bind__current b {
  color: var(--ink);
}

.bind__field {
  height: 52px;
  border-radius: 16px;
}

.bind__prefix {
  padding-right: 10px;
  border-right: 1px solid var(--line);
  font-size: 13px;
  color: var(--ink-3);
  flex-shrink: 0;
}

.bind__hint {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin-top: 10px;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
}

.bind__hint svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--sage);
}

.bind__code {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  margin-top: 8px;
}

.bind__code-btn {
  height: 52px;
  min-width: 96px;
  border-radius: 16px;
}

.bind__hint--code {
  color: var(--honey-deep);
}

.coupons {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.coupon {
  display: flex;
  align-items: stretch;
  gap: 0;
  border-radius: 18px;
  overflow: hidden;
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.coupon.is-used {
  opacity: 0.55;
}

.coupon__amount {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 84px;
  flex-shrink: 0;
  padding: 10px 4px;
  background: linear-gradient(155deg, #d75a6b, #ee8c60);
  color: #fff8ee;
  text-align: center;
}

.coupon__amount b {
  font-size: 21px;
  font-weight: 700;
  line-height: 1.1;
  white-space: nowrap;
}

.coupon__amount span {
  margin-top: 3px;
  font-size: 8.5px;
  opacity: 0.85;
  line-height: 1.3;
}

.coupon__main {
  flex: 1;
  min-width: 0;
  padding: 10px 8px 9px 11px;
}

.coupon__main h4 {
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.35;
}

.coupon__main p {
  margin-top: 3px;
  font-size: 10px;
  color: var(--muted);
  line-height: 1.45;
}

.coupon__main em {
  display: block;
  margin-top: 3px;
  font-style: normal;
  font-size: 9px;
  color: var(--faint);
}

.coupon__use {
  flex-shrink: 0;
  align-self: center;
  margin-right: 10px;
  padding: 7px 10px;
  border-radius: 999px;
  background: var(--espresso);
  color: #ffe9c8;
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}

.coupon__use:disabled {
  background: var(--surface-3);
  color: var(--muted);
}

.beans__hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 18px 12px 16px;
  border-radius: 22px;
  background: linear-gradient(160deg, #fff5df 0%, #fbe4b4 100%);
  border: 1px solid rgba(197, 140, 48, 0.18);
}

.beans__hero span {
  font-size: 10px;
  letter-spacing: 0.12em;
  color: var(--honey-deep);
}

.beans__hero b {
  margin-top: 4px;
  font-size: 44px;
  font-weight: 700;
  line-height: 1;
  color: #8a5812;
}

.beans__hero em {
  margin-top: 6px;
  font-style: normal;
  font-size: 10px;
  color: rgba(138, 88, 18, 0.7);
}

.ledger {
  margin-top: 12px;
  padding: 2px 13px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: var(--surface-2);
}

.ledger li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 0;
  font-size: 11.5px;
  color: var(--ink-2);
}

.ledger li + li {
  border-top: 1px solid var(--line);
}

.ledger li span {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.ledger li i {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  font-style: normal;
  font-size: 12px;
  font-weight: 700;
  background: var(--sage-soft);
  color: var(--sage-deep);
}

.ledger li b {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
}

.beans__note {
  margin-top: 10px;
  font-size: 10px;
  line-height: 1.65;
  color: var(--faint);
}

.sheet-loading {
  padding: 26px 0;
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
  gap: 10px;
  padding: 8px;
  text-align: left;
  border-radius: 18px;
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.fav__visual {
  width: 54px;
  height: 60px;
  border-radius: 13px;
  overflow: hidden;
  flex-shrink: 0;
}

.fav__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.fav__main em {
  font-style: normal;
  font-size: 8.5px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: var(--honey-deep);
}

.fav__main b {
  font-family: var(--font-serif);
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fav__main span {
  display: flex;
  align-items: baseline;
  gap: 7px;
  margin-top: 2px;
}

.fav__main i {
  font-style: normal;
  font-family: var(--font-num);
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
}

.fav__main small {
  font-size: 9.5px;
  font-weight: 600;
  color: var(--rose-deep);
}

.fav__chev {
  color: var(--faint);
  flex-shrink: 0;
}

.sheet-empty {
  padding: 16px 4px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--muted);
  text-align: center;
}

.sheet-empty--center {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 20px 10px 10px;
}

.invite-sheet__card {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 18px 12px 16px;
  border-radius: 24px;
  color: #fff4e4;
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(255, 208, 140, 0.4) 0%, rgba(255, 208, 140, 0) 60%),
    linear-gradient(150deg, #3a2418 0%, #2c1a11 62%, #23130c 100%);
}

.invite-sheet__card .eyebrow {
  margin-top: 10px;
}

.invite-sheet__card > b {
  margin-top: 3px;
  font-size: 34px;
  letter-spacing: 0.12em;
  color: #f6c96d;
  line-height: 1.2;
}

.invite-sheet__copy {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 9px;
  padding: 7px 13px;
  border-radius: 999px;
  background: rgba(255, 244, 228, 0.12);
  border: 1px solid rgba(255, 244, 228, 0.22);
  color: #ffe9c8;
  font-size: 11px;
  font-weight: 600;
}

.invite-sheet__steps {
  margin-top: 12px;
  padding: 2px 13px;
  border-radius: 18px;
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.invite-sheet__steps li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 0;
}

.invite-sheet__steps li + li {
  border-top: 1px solid var(--line);
}

.invite-sheet__steps i {
  flex-shrink: 0;
  padding-top: 1px;
  font-style: italic;
  font-size: 11px;
  font-weight: 700;
  color: var(--rose);
}

.invite-sheet__steps p {
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--ink-2);
}

.invite-sheet__steps b {
  color: var(--honey-deep);
  font-weight: 700;
}

.member__card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 17px 16px;
  border-radius: 22px;
  color: #fff4e4;
  background:
    radial-gradient(80% 70% at 100% 0%, rgba(255, 208, 140, 0.4) 0%, rgba(255, 208, 140, 0) 60%),
    linear-gradient(150deg, #b23c52 0%, #d25768 34%, #ec8162 74%, #f3b15d 114%);
}

.member__card b {
  display: block;
  margin-top: 5px;
  font-family: var(--font-serif);
  font-size: 23px;
  font-weight: 700;
  line-height: 1.2;
}

.member__card em {
  display: block;
  margin-top: 3px;
  font-style: normal;
  font-size: 10.5px;
  color: rgba(255, 244, 228, 0.8);
}

.member__card svg {
  color: rgba(255, 234, 196, 0.85);
}

.member__progress {
  margin-top: 12px;
  padding: 12px 13px;
  border-radius: 18px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.member__progress-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--ink-2);
  font-weight: 600;
}

.member__progress-row span:last-child {
  font-size: 11px;
  color: var(--rose-deep);
}

.member__bar {
  height: 6px;
  margin-top: 8px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.09);
  overflow: hidden;
}

.member__bar i {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--grad-brand);
  transition: width 0.6s var(--ease);
}

.member__progress p {
  margin-top: 8px;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--muted);
}

.member__perks {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin-top: 12px;
}

.member__perks li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 12px;
  border-radius: 15px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.member__perks svg {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--honey-deep);
}

.member__perks b {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.member__perks em {
  display: block;
  margin-top: 1px;
  font-style: normal;
  font-size: 10.5px;
  color: var(--muted);
  line-height: 1.5;
}

.toggles {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 13px;
  border-radius: 16px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  cursor: pointer;
}

.toggle b {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.toggle em {
  display: block;
  margin-top: 2px;
  font-style: normal;
  font-size: 10.5px;
  color: var(--muted);
  line-height: 1.45;
}

.toggle input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}

.toggle > i {
  position: relative;
  flex-shrink: 0;
  width: 44px;
  height: 26px;
  border-radius: 999px;
  background: rgba(70, 42, 24, 0.16);
  transition: background 0.22s ease;
}

.toggle > i::after {
  content: "";
  position: absolute;
  left: 3px;
  top: 3px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: #fffdf9;
  box-shadow: 0 2px 5px rgba(70, 42, 24, 0.25);
  transition: transform 0.22s var(--ease);
}

.toggle input:checked + i {
  background: var(--grad-brand);
}

.toggle input:checked + i::after {
  transform: translateX(18px);
}

.privacy-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.privacy-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 13px;
  border-radius: 17px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.privacy-row__icon {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--sage-soft);
  color: var(--sage-deep);
  flex-shrink: 0;
}

.privacy-row b {
  display: block;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.privacy-row p {
  margin-top: 3px;
  font-size: 11px;
  line-height: 1.65;
  color: var(--muted);
}

.privacy-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.privacy-actions .btn {
  min-height: 44px;
  padding: 0 8px;
  font-size: 11.5px;
  gap: 5px;
}

.feedback {
  position: relative;
}

.feedback__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.feedback__chips .chip {
  height: 30px;
  padding: 0 11px;
  font-size: 11px;
}

.feedback textarea {
  width: 100%;
  min-height: 112px;
  padding: 12px 13px;
  border-radius: 16px;
  border: 1px solid var(--line-strong);
  background: var(--surface-2);
  resize: none;
  outline: none;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink);
}

.feedback textarea:focus {
  border-color: rgba(223, 91, 108, 0.5);
  box-shadow: 0 0 0 3px rgba(223, 91, 108, 0.1);
}

.feedback__count {
  position: absolute;
  right: 10px;
  bottom: 8px;
  font-size: 9px;
  color: var(--faint);
}

.about {
  text-align: center;
}

.about__brand {
  width: 138px;
  margin: 0 auto;
  border-radius: 24px;
  overflow: hidden;
  box-shadow: 0 16px 30px -20px rgba(96, 58, 34, 0.5);
}

.about__desc {
  margin-top: 12px;
  text-align: left;
  font-size: 12px;
  line-height: 1.75;
  color: var(--ink-3);
  text-wrap: pretty;
}

.about__meta {
  margin-top: 12px;
  padding: 3px 13px;
  border-radius: 18px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  text-align: left;
}

.about__meta li {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 0;
  font-size: 11px;
}

.about__meta li + li {
  border-top: 1px solid var(--line);
}

.about__meta span {
  flex-shrink: 0;
  color: var(--muted);
}

.about__meta b {
  font-weight: 600;
  color: var(--ink-2);
  text-align: right;
}

.about__reset {
  margin-top: 14px;
  padding: 6px 12px;
  font-size: 10.5px;
  color: var(--faint);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.about__logout {
  color: var(--rose-deep);
}

@media (max-width: 359px) {
  .mcard__stats b {
    font-size: 21px;
  }

  .mcard__name {
    font-size: 19px;
  }

  .tool em {
    display: none;
  }

  .tool {
    padding: 10px 2px;
  }
}
</style>
