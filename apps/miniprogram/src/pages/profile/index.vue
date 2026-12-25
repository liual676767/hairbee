<script setup lang="ts">import ToastHost from "@/components/ToastHost.vue";

import { computed, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "@/router";

import BeeAvatar from "@/components/BeeAvatar.vue";
import ProductVisual from "@/components/ProductVisual.vue";
import SheetModal from "@/components/SheetModal.vue";
import { api, apiMode, isRemoteMode, remoteAuth } from "@/services";
import { maskPhone, resetDemoData, store } from "@/store";
import { toast } from "@/composables/useToast";
import type { ProfileOverview } from "@/services/types";
import type { ProductDetailResult } from "@/services/types";

const router = useRouter();
const overview = ref<ProfileOverview | null>(null);
const loading = ref(true);
const checking = ref(false);

/* ---------- 远端登录态（mock 模式下完全不出现） ---------- */
const loggedIn = ref(!isRemoteMode || remoteAuth.isLoggedIn());
const loadError = ref("");
const loginOpen = ref(false);
const loginMode = ref<"login" | "register">("login");
const loginAccount = ref("");
const loginPassword = ref("");
const loginNickname = ref("");
const loginBusy = ref(false);
const wechatBusy = ref(false);

const load = async () => {
  if (isRemoteMode && !remoteAuth.isLoggedIn()) {
    loggedIn.value = false;
    overview.value = null;
    loading.value = false;
    return;
  }
  try {
    overview.value = await api.getProfileOverview();
    loadError.value = "";
    loggedIn.value = true;
  } catch (err) {
    loadError.value = err instanceof Error ? err.message : "个人中心加载失败";
    if (err && (err as any).status === 401) loggedIn.value = false;
  } finally {
    loading.value = false;
  }
};

const openLogin = () => {
  loginOpen.value = true;
  loginMode.value = "login";
  loginAccount.value = "";
  loginPassword.value = "";
  loginNickname.value = "";
};

const submitLogin = async () => {
  const account = loginAccount.value.trim();
  const password = loginPassword.value;
  // 与后端契约一致：账号（手机号或邮箱）≥4 位；注册密码 ≥8 位且同时含字母与数字
  if (loginMode.value === "login") {
    if (account.length < 4 || !password) {
      toast("请输入账号与密码（账号至少 4 位）", "warn");
      return;
    }
  } else if (account.length < 4 || password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password) || !loginNickname.value.trim()) {
    toast("注册需要账号（≥4 位）、密码（≥8 位且含字母与数字）与昵称", "warn", 3000);
    return;
  }
  loginBusy.value = true;
  try {
    if (loginMode.value === "login") {
      await remoteAuth.login(account, password);
    } else {
      await remoteAuth.register({ account, nickname: loginNickname.value.trim(), password });
    }
    loginOpen.value = false;
    loading.value = true;
    await load();
    toast(loginMode.value === "login" ? "登录成功" : "注册成功，已登录", "success");
  } catch (err) {
    toast(err instanceof Error ? err.message : "登录失败，请稍后再试", "warn", 2800);
  } finally {
    loginBusy.value = false;
  }
};

const wechatLogin = async () => {
  wechatBusy.value = true;
  try {
    await remoteAuth.loginWithWechat();
    loginOpen.value = false;
    loading.value = true;
    await load();
    toast("微信登录成功", "success");
  } catch (err) {
    if (err && ((err as any).status === 503 || String((err as any).code) === "50310")) {
      toast("未配置微信登录，请使用账号密码", "warn", 2800);
      return;
    }
    toast(err instanceof Error ? err.message : "微信登录失败，请改用账号密码", "warn", 2800);
  } finally {
    wechatBusy.value = false;
  }
};

const logout = async () => {
  await remoteAuth.logout();
  overview.value = null;
  loggedIn.value = false;
  toast("已退出登录", "success");
};

onMounted(load);

/* ---------- 弹层状态 ---------- */
const bindOpen = ref(false);
const phoneDraft = ref("");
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
  bindOpen.value = true;
};
const submitBind = async () => {
  const phone = phoneDraft.value.replace(/\s+/g, "");
  if (!/^1[3-9]\d{9}$/.test(phone)) {
    toast("请输入正确的 11 位手机号", "warn");
    return;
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
    await uni.setClipboardData({ data: text });
    toast(successMsg, "success");
  } catch {
    toast(`请长按复制：${text}`);
  }
};

const inviteCode = "FXM8827";
const copyInvite = () => copyText(inviteCode, "邀请码已复制，发给好友吧");
const shareInvite = async () => {
  const text = `我在用发小蜜测发质，挺准的。用我的邀请码 ${inviteCode}，我们各得 200 蜜豆和 1 张 8 折券。`;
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
  <view class="page page--tab profile">
    <!-- 顶栏 -->
    <view class="profile-top">
      <view class="profile-top__title">
        <text class="eyebrow eyebrow--plain">My Honey Lab</text>
        <view class="display">我的发小蜜</view>
      </view>
      <view class="profile-top__actions">
        <view class="icon-btn" @tap="aboutOpen = true">
          <HbIcon name="settings" :size="18"   />
        </view>
      </view>
    </view>

    <view v-if="loading" class="profile-skeleton page-pad">
      <view class="profile-skeleton__hero"></view>
      <view class="profile-skeleton__card"></view>
    </view>

    <!-- remote 模式：未登录 / 加载失败 -->
    <template v-else-if="isRemoteMode && (!loggedIn || !overview)">
      <view class="page-pad">
        <view class="login-guest">
          <BeeAvatar :size="64" ring />
          <view class="login-guest__title display">还没有登录</view>
          <view class="login-guest__text">
            {{ loadError || "登录后可同步检测报告、收藏、打卡与蜜豆；检测与 AI 顾问都需要登录后使用。" }}
          </view>
          <view class="login-guest__actions">
            <view class="btn btn--primary btn--block" @tap="openLogin">去登录 / 注册</view>
          </view>
          <view class="login-guest__note">
            当前数据模式：{{ apiMode }}（VITE_API_MODE）。未登录时不会展示任何示例数据。
          </view>
        </view>
      </view>
    </template>

    <template v-else-if="overview && user && checkin && member">
      <!-- 会员主卡 -->
      <view class="page-pad">
        <view class="mcard">
          <image class="mcard__comb" src="/static/icons/decor-comb-white.png" mode="aspectFit" />

          <view class="mcard__head">
            <BeeAvatar :size="60" ring />
            <view class="mcard__id">
              <view class="mcard__name">{{ user.handle }}</view>
              <text class="mcard__uid num">ID {{ user.uid }}</text>
              <text class="mcard__sub">
                <template v-if="user.phone">
                  <text class="mcard__dot mcard__dot--on"></text>已绑定 {{ maskPhone(user.phone) }}
                </template>
                <template v-else>
                  <text class="mcard__dot"></text>登录后同步检测记录
                </template>
              </text>
            </view>
            <view v-if="isRemoteMode" class="mcard__bind" @tap="logout">退出登录</view>
            <view v-else class="mcard__bind" @tap="openBind">
              {{ user.phone ? "更换" : "绑定手机号" }}
            </view>
          </view>

          <view class="mcard__assets">
            <view class="mcard__assets-head">
              <text>我的权益</text>
              <view @tap="memberOpen = true">更多 <HbIcon name="chevron-right" :size="12"   /></view>
            </view>
            <view class="mcard__stats">
              <view @tap="couponsOpen = true">
                <text class="num">{{ couponCount }}</text>
                <text>优惠券</text>
              </view>
              <view @tap="beansOpen = true">
                <text class="num">{{ beans }}</text>
                <text>蜜豆</text>
              </view>
              <view @tap="openFavorites">
                <text class="num">{{ favoriteCount }}</text>
                <text>收藏</text>
              </view>
              <view @tap="router.push('/history')">
                <text class="num">{{ reportCount }}</text>
                <text>报告</text>
              </view>
            </view>
          </view>
        </view>
      </view>

      <!-- 21 天养护打卡 -->
      <view class="page-pad profile-sec">
        <view class="checkin" :class="{ 'is-done': checkin.todayChecked }">
          <view class="checkin__head">
            <view class="checkin__titles">
              <view class="checkin__title">21 天养护打卡</view>
              <view class="checkin__sub">
                {{ checkin.todayChecked ? "今日已完成" : `已连续 ${checkin.streak} 天` }} · 当前第
                <text class="num">{{ checkin.displayDay }}</text> / 21 天
              </view>
            </view>
            <view class="checkin__reward">
              <text class="num">+{{ checkin.nextReward }}</text>
              <text>{{ checkin.todayChecked ? "明日蜜豆" : "下次蜜豆" }}</text>
            </view>
          </view>

          <view class="checkin__track">
            <text
              v-for="day in 21"
              :key="day"
              class="checkin__cell"
              :class="{
                'is-done': day <= checkin.streak,
                'is-today': day === checkin.displayDay && !checkin.todayChecked,
                'is-flag': [7, 14, 21].includes(day),
              }"
            ></text>
          </view>

          <view class="checkin__foot">
            <view class="checkin__stage" @tap="router.push('/checkin')">
              <text>{{ checkinStageText }}</text>
              <HbIcon name="chevron-right" :size="13"   />
            </view>
            <view
              class="btn btn--primary btn--sm checkin__btn"
              :class="{ 'is-done': checkin.todayChecked }"
              :disabled="checkin.todayChecked || checking"
              @tap="handleCheckin"
            >
              <HbIcon name="check" v-if="checkin.todayChecked" :size="14"   />
              {{ checkin.todayChecked ? "今日已打卡" : checking ? "打卡中…" : "立即打卡" }}
            </view>
          </view>
        </view>
      </view>

      <!-- 优惠券 / 会员 -->
      <view class="page-pad profile-sec profile-sec--tight">
        <view class="duo">
          <view class="duo__card" @tap="couponsOpen = true">
            <text class="duo__icon duo__icon--rose"><HbIcon name="ticket" :size="19"   /></text>
            <text class="duo__body">
              <text><text class="num">{{ couponCount }}</text> 张可用</text>
              <text>优惠券</text>
            </text>
            <HbIcon name="chevron-right" :size="15"  class="duo__chev"  />
          </view>
          <view class="duo__card" @tap="memberOpen = true">
            <text class="duo__icon duo__icon--honey"><HbIcon name="crown" :size="19"   /></text>
            <text class="duo__body">
              <text>{{ member.level }}</text>
              <text>会员权益</text>
            </text>
            <HbIcon name="chevron-right" :size="15"  class="duo__chev"  />
          </view>
        </view>
      </view>

      <!-- 邀请有礼 -->
      <view class="page-pad profile-sec profile-sec--tight">
        <view class="invite">
          <text class="invite__icon"><HbIcon name="gift" :size="21"   /></text>
          <view class="invite__text">
            <text>邀请有礼</text>
            <view>好友完成检测，双方各得 200 蜜豆 + 8 折券</view>
          </view>
          <view class="btn btn--dark btn--sm invite__btn" @tap="inviteOpen = true">去邀请</view>
        </view>
      </view>

      <!-- 常用工具 -->
      <view class="page-pad profile-sec">
        <view class="profile-sechead">
          <view class="display">常用工具</view>
          <text class="num">QUICK TOOLS</text>
        </view>
        <view class="tools">
          <view class="tool" @tap="openTool('ingredients')">
            <text class="tool__icon tool__icon--sage"><HbIcon name="flask-conical" :size="20"   /></text>
            <text>成分查询</text>
            <text>看懂配方</text>
          </view>
          <view class="tool" @tap="openTool('history')">
            <text class="tool__icon tool__icon--rose"><HbIcon name="trending-up" :size="20"   /></text>
            <text>趋势记录</text>
            <text>状态变化</text>
          </view>
          <view class="tool" @tap="openTool('reminder')">
            <text class="tool__icon tool__icon--honey"><HbIcon name="bell" :size="20"   /></text>
            <text>订阅提醒</text>
            <text>复测打卡</text>
          </view>
          <view class="tool" @tap="openTool('invite')">
            <text class="tool__icon tool__icon--peach"><HbIcon name="gift" :size="20"   /></text>
            <text>邀请好友</text>
            <text>各得蜜豆</text>
          </view>
        </view>
      </view>

      <!-- 会员与安全 -->
      <view class="page-pad profile-sec">
        <view class="profile-sechead">
          <view class="display">会员与安全</view>
          <text class="num">ACCOUNT & CARE</text>
        </view>
        <view class="rows">
          <view class="row" @tap="memberOpen = true">
            <text class="row__icon row__icon--honey"><HbIcon name="crown" :size="17"   /></text>
            <text class="row__text"><text>会员权益</text><text>{{ member.level }} · {{ member.hint }}</text></text>
            <HbIcon name="chevron-right" :size="16"  class="row__chev"  />
          </view>
          <view class="row" @tap="privacyOpen = true">
            <text class="row__icon row__icon--sage"><HbIcon name="shield-check" :size="17"   /></text>
            <text class="row__text"><text>隐私与授权</text><text>照片 30 天自动删除 · 可随时撤回</text></text>
            <HbIcon name="chevron-right" :size="16"  class="row__chev"  />
          </view>
          <view class="row" @tap="feedbackOpen = true">
            <text class="row__icon row__icon--rose"><HbIcon name="message-square-text" :size="17"   /></text>
            <text class="row__text"><text>意见反馈</text><text>报告不准、功能建议，都可以说</text></text>
            <HbIcon name="chevron-right" :size="16"  class="row__chev"  />
          </view>
          <view class="row" @tap="aboutOpen = true">
            <text class="row__icon row__icon--plain"><HbIcon name="info" :size="17"   /></text>
            <text class="row__text"><text>关于发小蜜</text><text>v2.0.0 · 小蜜工作室</text></text>
            <HbIcon name="chevron-right" :size="16"  class="row__chev"  />
          </view>
        </view>
      </view>

      <view class="profile-foot">
        <text class="serif">发小蜜</text>
        <text class="num">FA XIAO MI · HAIR ATELIER</text>
        <view>日常护发参考，不替代医疗诊断</view>
      </view>
    </template>

    <!-- 登录 / 注册（仅 remote 模式出现） -->
    <SheetModal
      v-model="loginOpen"
      :title="loginMode === 'login' ? '登录发小蜜' : '注册新账号'"
      sub="账号体系由统一后端提供：登录后报告、打卡与顾问对话才会同步到云端"
    >
      <view class="login">
        <view class="login__tabs">
          <view :class="{ 'is-active': loginMode === 'login' }" @tap="loginMode = 'login'">账号登录</view>
          <view :class="{ 'is-active': loginMode === 'register' }" @tap="loginMode = 'register'">注册</view>
        </view>
        <text class="field login__field">
          <HbIcon name="user-round" :size="15"   />
          <input v-model="loginAccount" type="text" placeholder="手机号 / 邮箱 / 用户名" />
        </text>
        <text v-if="loginMode === 'register'" class="field login__field">
          <HbIcon name="user-round" :size="15"   />
          <input v-model="loginNickname" type="text" maxlength="20" placeholder="昵称" />
        </text>
        <text class="field login__field">
          <HbIcon name="lock-icon" :size="15"   />
          <input v-model="loginPassword" type="password" placeholder="密码" />
        </text>
        <view class="login__hint">
          登录凭证仅保存在本机 storage `fxm:token`；退出登录会同时清除本地凭证。注册密码需 ≥8 位且同时包含字母与数字。
        </view>
      </view>
      <template #footer>
        <view class="login__footer">
          <view class="btn btn--primary btn--block" :disabled="loginBusy" @tap="submitLogin">
            {{ loginBusy ? "处理中…" : loginMode === "login" ? "登录" : "注册并登录" }}
          </view>
          <view class="btn btn--ghost btn--block" :disabled="wechatBusy" @tap="wechatLogin">
            <HbIcon name="message-circle" :size="15"   />
            {{ wechatBusy ? "微信登录中…" : "微信一键登录" }}
          </view>
        </view>
      </template>
    </SheetModal>

    <!-- 绑定手机号 -->
    <SheetModal v-model="bindOpen" :title="user?.phone ? '更换绑定手机号' : '绑定手机号'" sub="仅用于同步检测记录与报告，不用于营销推送">
      <view class="bind">
        <view v-if="user?.phone" class="bind__current">当前绑定：<text class="num">{{ maskPhone(user.phone) }}</text></view>
        <text class="field bind__field">
          <text class="bind__prefix num">+86</text>
          <input
            v-model="phoneDraft"
            type="tel"
            inputmode="numeric"
            maxlength="11"
            placeholder="请输入 11 位手机号"
          />
        </text>
        <view class="bind__hint"><HbIcon name="shield-check" :size="12"   /> 手机号会加密保存，仅你本人可见；可随时在隐私设置中解绑。</view>
      </view>
      <template #footer>
        <view class="btn btn--primary btn--block" :disabled="binding" @tap="submitBind">
          <HbIcon name="smartphone" :size="16"   />
          {{ binding ? "绑定中…" : user?.phone ? "确认更换" : "确认绑定" }}
        </view>
      </template>
    </SheetModal>

    <!-- 优惠券 -->
    <SheetModal v-model="couponsOpen" title="我的优惠券" sub="结算时自动匹配最优券，不与其他活动叠加">
      <view class="coupons">
        <view v-for="coupon in overview?.coupons ?? []" :key="coupon.id" class="coupon" :class="{ 'is-used': coupon.used }">
          <view class="coupon__amount">
            <text class="num">{{ coupon.amount }}</text>
            <text>{{ coupon.source }}</text>
          </view>
          <view class="coupon__main">
            <view>{{ coupon.title }}</view>
            <view>{{ coupon.condition }}</view>
            <text>有效期至 {{ coupon.expireAt }}</text>
          </view>
          <view class="coupon__use" :disabled="coupon.used" @tap="goCoupons">
            {{ coupon.used ? "已使用" : "去使用" }}
          </view>
        </view>
        <view v-if="!overview?.coupons?.length" class="sheet-empty">暂时没有可用优惠券，去邀请好友或完成打卡领取吧。</view>
      </view>
    </SheetModal>

    <!-- 蜜豆 -->
    <SheetModal v-model="beansOpen" title="我的蜜豆" :sub="`当前余额 ${beans} 蜜豆 · 可抵扣或兑换权益`">
      <view class="beans">
        <view class="beans__hero">
          <text>蜜豆余额</text>
          <text class="num">{{ beans }}</text>
          <text>100 蜜豆 ≈ ¥10 抵扣额度（演示）</text>
        </view>
        <view class="ledger">
          <view><text><text class="is-plus">+</text>完成发质检测</text><text class="num">+30</text></view>
          <view><text><text class="is-plus">+</text>21 天养护打卡</text><text class="num">+{{ checkin?.streak ? Math.min(checkin.streak * 5, 100) : 20 }}</text></view>
          <view><text><text class="is-plus">+</text>新蜜见面礼</text><text class="num">+70</text></view>
        </view>
        <view class="beans__note">蜜豆可通过打卡、检测、邀请好友获得；具体抵扣规则以官方活动页为准。</view>
      </view>
    </SheetModal>

    <!-- 收藏 -->
    <SheetModal v-model="favoritesOpen" title="我的收藏" :sub="`共 ${favoriteCount} 款 · 按你的发质匹配度排序`">
      <view v-if="favoritesLoading" class="sheet-loading">正在整理你的收藏…</view>
      <view v-else-if="favoriteItems.length" class="favs">
        <view v-for="item in favoriteItems" :key="item.product.id" class="fav" @tap="openProduct(item.product.id)">
          <text class="fav__visual"><ProductVisual :product="item.product" variant="mini" /></text>
          <text class="fav__main">
            <text>{{ item.product.brand }}</text>
            <text>{{ item.product.name }}</text>
            <text><text class="num">¥{{ item.product.price }}</text><text>匹配 {{ item.fitScore }}%</text></text>
          </text>
          <HbIcon name="chevron-right" :size="16"  class="fav__chev"  />
        </view>
      </view>
      <view v-else class="sheet-empty sheet-empty--center">
        <BeeAvatar :size="60" ring />
        <view>还没有收藏的产品。<br />在精选货架点亮小爱心，就会出现在这里。</view>
        <view class="btn btn--primary btn--sm" @tap="favoritesOpen = false; router.push('/products')">去逛逛</view>
      </view>
    </SheetModal>

    <!-- 邀请 -->
    <SheetModal v-model="inviteOpen" title="邀请有礼" sub="好友完成首次发质检测，双方各得奖励">
      <view class="invite-sheet">
        <view class="invite-sheet__card">
          <BeeAvatar :size="58" ring />
          <text class="eyebrow eyebrow--light">Invite Code</text>
          <text class="num">{{ inviteCode }}</text>
          <view class="invite-sheet__copy" @tap="copyInvite"><HbIcon name="copy" :size="13"   /> 复制邀请码</view>
        </view>
        <view class="invite-sheet__steps">
          <view><text class="num">01</text><view>把邀请码发给好友，好友在检测前填写。</view></view>
          <view><text class="num">02</text><view>好友完成首次检测，你得 <text>200 蜜豆</text>。</view></view>
          <view><text class="num">03</text><view>好友同步获得 <text>200 蜜豆 + 1 张 8 折券</text>。</view></view>
        </view>
      </view>
      <template #footer>
        <view class="btn btn--primary btn--block" @tap="shareInvite">
          <HbIcon name="gift" :size="16"   />
          分享给好友
        </view>
      </template>
    </SheetModal>

    <!-- 会员权益 -->
    <SheetModal v-model="memberOpen" title="会员权益" :sub="member?.hint">
      <view class="member">
        <view class="member__card">
          <view>
            <text class="eyebrow eyebrow--light">Current Tier</text>
            <text>{{ member?.level }}</text>
            <text>升级 {{ member?.nextLevel }}</text>
          </view>
          <HbIcon name="crown" :size="36"   />
        </view>
        <view class="member__progress">
          <view class="member__progress-row">
            <text>检测进度</text>
            <text class="num">{{ member?.current }} / {{ member?.target }}</text>
          </view>
          <view class="member__bar"><text :style="{ width: `${memberPercent}%` }"></text></view>
          <view>每完成 1 次发质检测计 1 次进度，升级后享趋势对比、生日月折扣与新品优先体验。</view>
        </view>
        <view class="member__perks">
          <view><HbIcon name="sparkles" :size="15"   /><text><text>趋势对比报告</text><text>自动叠加历次检测，看到变化曲线</text></text></view>
          <view><HbIcon name="gift" :size="15"   /><text><text>生日月 8 折</text><text>当月精选货架专属优惠</text></text></view>
          <view><HbIcon name="book-open" :size="15"   /><text><text>成分手帖优先读</text><text>新成分解读提前 7 天开放</text></text></view>
        </view>
      </view>
      <template #footer>
        <view class="btn btn--primary btn--block" @tap="memberOpen = false; router.push('/detect/photo')">
          去完成一次检测
        </view>
      </template>
    </SheetModal>

    <!-- 订阅提醒 -->
    <SheetModal v-model="reminderOpen" title="订阅提醒" sub="只在需要的时候轻轻提醒你，可随时关闭">
      <view class="toggles">
        <text class="toggle">
          <text><text>复测提醒</text><text>距离上次检测 21 天后提醒</text></text>
          <input v-model="reminders.retest" type="checkbox" />
          <text></text>
        </text>
        <text class="toggle">
          <text><text>每日打卡提醒</text><text>每天 20:00 提醒完成养护打卡</text></text>
          <input v-model="reminders.checkin" type="checkbox" />
          <text></text>
        </text>
        <text class="toggle">
          <text><text>成分手帖更新</text><text>每周 1 次，新成分解读上线时通知</text></text>
          <input v-model="reminders.notes" type="checkbox" />
          <text></text>
        </text>
      </view>
      <template #footer>
        <view class="btn btn--dark btn--block" @tap="saveReminders">保存提醒设置</view>
      </template>
    </SheetModal>

    <!-- 隐私与授权 -->
    <SheetModal v-model="privacyOpen" title="隐私与授权" sub="你的照片与数据，始终由你决定去留">
      <view class="privacy-list">
        <view class="privacy-row">
          <text class="privacy-row__icon"><HbIcon name="shield-check" :size="17"   /></text>
          <view><text>照片使用授权</text><view>当前：仅本次分析使用。原始照片 30 天内自动删除，报告不保存原图。</view></view>
        </view>
        <view class="privacy-row">
          <text class="privacy-row__icon"><HbIcon name="book-open" :size="17"   /></text>
          <view><text>个性化推荐</text><view>当前：已开启。仅使用你的问卷与报告结果排序，不影响广告披露。</view></view>
        </view>
        <view class="privacy-row">
          <text class="privacy-row__icon"><HbIcon name="info" :size="17"   /></text>
          <view>
            <text>数据留存</text>
            <view>{{ isRemoteMode ? "报告与打卡记录保存在统一后端账号中，仅你本人可见；本机只缓存登录凭证与最近一次分析 ID。" : "报告与打卡记录保存在本机；登录后同步至云端，仅你本人可见。" }}</view>
          </view>
        </view>
      </view>
      <template #footer>
        <view class="privacy-actions">
          <view class="btn btn--ghost btn--block" @tap="privacyOpen = false; toast('已生成你的数据副本（演示）', 'success')">导出我的数据</view>
          <view class="btn btn--soft btn--block" @tap="privacyOpen = false; toast('已提交删除申请（演示），24 小时内完成', 'success', 2600)">
            <HbIcon name="trash2" :size="15"   /> 申请删除全部数据
          </view>
        </view>
      </template>
    </SheetModal>

    <!-- 意见反馈 -->
    <SheetModal v-model="feedbackOpen" title="意见反馈" sub="你的每一条反馈，都会进入小蜜的改进清单">
      <view class="feedback">
        <view class="feedback__chips">
          <view
            v-for="tag in ['报告不够准', '希望加功能', '产品推荐问题', '体验很顺畅']"
            :key="tag"
            class="chip"
            :class="{ 'is-active': feedbackText.includes(tag) }"
            @tap="feedbackText = feedbackText.includes(tag) ? feedbackText.replace(tag, '') : `${tag}：${feedbackText}`"
          >
            {{ tag }}
          </view>
        </view>
        <textarea
          v-model="feedbackText"
          rows="4"
          maxlength="300"
          placeholder="具体说说发生了什么，或你希望小蜜怎么改进…"
        ></textarea>
        <text class="feedback__count num">{{ feedbackText.length }} / 300</text>
      </view>
      <template #footer>
        <view class="btn btn--dark btn--block" @tap="submitFeedback">提交反馈</view>
      </template>
    </SheetModal>

    <!-- 关于 -->
    <SheetModal v-model="aboutOpen" title="关于发小蜜" sub="先懂头皮，再选洗发水">
      <view class="about">
        <view class="about__brand">
          <image src="/static/assets/logo-full.png" alt="发小蜜品牌标识"  mode="aspectFit" />
        </view>
        <view class="about__desc">
          发小蜜是一个 AI 驱动的个人发质检测与精准洗护助手。通过「头皮照片 + 八道问卷」，帮你看懂自己的发质倾向，找到更合适的成分与产品，并看见推荐背后的依据。
        </view>
        <view class="about__meta">
          <view><text>版本</text><text class="num">v2.0.0 · Stage 2</text></view>
          <view><text>模型</text><text class="num">faxiaomi-hair-engine-v2.0</text></view>
          <view><text>定位</text><text>日常护发参考，不构成医疗诊断</text></view>
          <view><text>反馈</text><text>hello@faxiaomi.example</text></view>
        </view>
        <!-- 重置演示数据只对 mock 有意义：remote 模式不会写入任何示例数据 -->
        <view v-if="!isRemoteMode" class="about__reset" @tap="resetAll">重置演示数据</view>
      </view>
    </SheetModal>
  </view>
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
  font-size: 30px;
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


.profile-sec {
  margin-top: 22px;
}

.profile-sec--tight {
  margin-top: 10px;
}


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



.login-guest {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 40px 22px 28px;
  text-align: center;
  border-radius: 28px;
  background: var(--surface);
  border: 1px solid var(--line);
  box-shadow: var(--shadow-1);
}

.login-guest__title {
  font-size: 22px;
}

.login-guest__text {
  font-size: 12px;
  line-height: 1.7;
  color: var(--ink-3);
  max-width: 280px;
}

.login-guest__actions {
  width: 100%;
  margin-top: 8px;
}

.login-guest__note {
  font-size: 10.5px;
  color: var(--muted);
  word-break: break-all;
}

.login {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.login__tabs {
  display: flex;
  gap: 6px;
  padding: 3px;
  border-radius: 14px;
  background: rgba(70, 42, 24, 0.05);
}

.login__tabs > view {
  flex: 1;
  text-align: center;
  padding: 8px 0;
  border-radius: 11px;
  font-size: 12px;
  color: var(--muted);
}

.login__tabs > view.is-active {
  background: var(--surface);
  color: var(--ink);
  font-weight: 600;
  box-shadow: 0 4px 10px -6px rgba(80, 46, 24, 0.4);
}

.login__field {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 11px 13px;
  border-radius: 14px;
  background: var(--surface);
  border: 1px solid var(--line);
}

.login__field input {
  flex: 1;
  font-size: 13px;
}

.login__hint {
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
}

.login__footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

</style>

