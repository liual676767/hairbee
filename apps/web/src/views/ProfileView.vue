<script setup lang="ts">
import PersonalPanel from "@/components/personal/PersonalPanel.vue";
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { Settings, Smartphone, ShieldCheck } from "lucide-vue-next";
import SheetModal from "@/components/SheetModal.vue";
import DemoBanner from "@/components/DemoBanner.vue";
import ProfileMemberCard from "@/components/profile/ProfileMemberCard.vue";
import ProfileCheckinCard from "@/components/profile/ProfileCheckinCard.vue";
import ProfileToolGrid from "@/components/profile/ProfileToolGrid.vue";
import ProfileSheets from "@/components/profile/ProfileSheets.vue";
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

/* ---------- 弹层状态（透传给 ProfileSheets） ---------- */
const bindOpen = ref(false);
const couponsOpen = ref(false);
const beansOpen = ref(false);
const favoritesOpen = ref(false);
const inviteOpen = ref(false);
const memberOpen = ref(false);
const reminderOpen = ref(false);
const privacyOpen = ref(false);
const feedbackOpen = ref(false);
const aboutOpen = ref(false);

/* ---------- 绑定手机号 ---------- */
const phoneDraft = ref("");
const codeDraft = ref("");
const sendingCode = ref(false);
const codeSent = ref(false);
const codeHint = ref("");
const resendAfter = ref(0);
const binding = ref(false);

/* ---------- 收藏 ---------- */
const favoritesLoading = ref(false);
const favoriteItems = ref<ProductDetailResult[]>([]);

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

const inviteCode = "FXM8827";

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
    codeHint.value = devCode ? `本地开发环境验证码：${devCode}（仅非生产环境返回）` : "验证码已发送，5 分钟内有效。";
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

/* ---------- 退出 / 重置 ---------- */
const logout = async () => {
  aboutOpen.value = false;
  if (isRemote) await logoutRemote();
  clearSession();
  store.favorites = [];
  toast("已退出登录", "success");
  router.replace("/home");
};

const resetAll = () => {
  resetDemoData();
  aboutOpen.value = false;
  load();
  toast("演示数据已重置", "success");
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

/* ---------- 复制 / 分享 ---------- */
const copyText = async (text: string, successMsg: string) => {
  try {
    await navigator.clipboard.writeText(text);
    toast(successMsg, "success");
  } catch {
    toast(`请长按复制：${text}`);
  }
};

const copyInvite = () => copyText(inviteCode, "邀请码已复制");

const shareInvite = async () => {
  const text = `我在用发小蜜了解自己的发质，邀请码 ${inviteCode}。邀请奖励需功能启用后才会发放。`;
  if (navigator.share) {
    try {
      await navigator.share({ title: "发小蜜 · 邀请好友", text });
      return;
    } catch {
      return;
    }
  }
  copyText(text, "邀请文案已复制");
};

/* ---------- 反馈 / 工具 ---------- */
const submitFeedback = () => {
  feedbackOpen.value = false;
  toast("收到你的反馈（演示），我们会认真读完", "success");
};

const openTool = (key: string) => {
  if (key === "ingredients") router.push("/ingredients");
  else if (key === "history") router.push("/history");
  else if (key === "reminder") reminderOpen.value = true;
  else if (key === "compare") router.push("/products");
};

const goProducts = () => router.push("/products");
</script>

<template>
  <div class="page page--tab profile">
    <PersonalPanel mode="profile" />
    <div class="page-pad profile-demo-banner">
      <DemoBanner />
    </div>
    <header class="profile-top">
      <div class="profile-top__title">
        <span class="eyebrow eyebrow--plain">My Honey Lab</span>
        <h1 class="display">我的发小蜜</h1>
      </div>
      <div class="profile-top__actions">
        <button type="button" class="icon-btn" aria-label="关于与设置" @click="aboutOpen = true">
          <Settings :size="18" :stroke-width="1.9" />
        </button>
      </div>
    </header>

    <div v-if="loading" class="profile-skeleton page-pad">
      <div class="profile-skeleton__hero"></div>
      <div class="profile-skeleton__card"></div>
    </div>

    <template v-else-if="overview && user && checkin && member">
      <!-- 会员主卡（权益数字只在这里出现一次） -->
      <section class="page-pad">
        <ProfileMemberCard
          :user="user"
          :beans="beans"
          :coupon-count="couponCount"
          :favorite-count="favoriteCount"
          :report-count="reportCount"
          :member-level="member.level"
          :member-level-count="member.current"
          :member-level-target="member.target"
          @bind="openBind"
          @member="memberOpen = true"
          @coupons="couponsOpen = true"
          @beans="beansOpen = true"
          @favorites="openFavorites"
          @reports="router.push('/history')"
        />
      </section>

      <!-- 21 天养护打卡 -->
      <section class="page-pad profile-sec">
        <ProfileCheckinCard
          :checkin="checkin"
          :stage-text="checkinStageText"
          :checking="checking"
          @checkin="handleCheckin"
          @open="router.push('/checkin')"
        />
      </section>

      <!-- 优惠券/会员入口 + 邀请 + 工具 + 会员与安全 -->
      <section class="page-pad profile-sec profile-sec--tight">
        <ProfileToolGrid
          :coupon-count="couponCount"
          :member-level="member.level"
          invitation-text="邀请奖励与分享机制默认关闭"
          @coupons="couponsOpen = true"
          @member="memberOpen = true"
          @invite="inviteOpen = true"
          @tool="openTool"
          @privacy="privacyOpen = true"
          @feedback="feedbackOpen = true"
          @about="aboutOpen = true"
        />
      </section>
    </template>

    <!-- 绑定手机号 -->
    <SheetModal v-model="bindOpen" :title="user?.phone ? '更换绑定手机号' : '绑定手机号'" sub="仅用于同步检测记录与报告，不用于营销推送">
      <div class="bind">
        <p v-if="user?.phone" class="bind__current">当前绑定：<b class="num">{{ maskPhone(user.phone) }}</b></p>
        <label class="field bind__field">
          <span class="bind__prefix num">+86</span>
          <input v-model="phoneDraft" type="tel" inputmode="numeric" maxlength="11" placeholder="请输入 11 位手机号" aria-label="手机号" />
        </label>

        <template v-if="isRemote">
          <div class="bind__code">
            <label class="field bind__field">
              <span class="bind__prefix num">#</span>
              <input v-model="codeDraft" type="tel" inputmode="numeric" maxlength="6" placeholder="6 位短信验证码" aria-label="短信验证码" />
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
          <p v-if="codeHint" class="bind__hint">{{ codeHint }}</p>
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

    <!-- 其余弹层 -->
    <ProfileSheets
      v-model:open-coupons="couponsOpen"
      v-model:open-beans="beansOpen"
      v-model:open-favorites="favoritesOpen"
      v-model:open-invite="inviteOpen"
      v-model:open-member="memberOpen"
      v-model:open-reminder="reminderOpen"
      v-model:open-privacy="privacyOpen"
      v-model:open-feedback="feedbackOpen"
      v-model:open-about="aboutOpen"
      :overview="overview"
      :beans="beans"
      :favorite-count="favoriteCount"
      :favorite-items="favoriteItems"
      :favorites-loading="favoritesLoading"
      :is-remote="isRemote"
      :checking="checking"
      :invite-code="inviteCode"
      @go-products="goProducts"
      @open-product="openProduct"
      @copy-invite="copyInvite"
      @share-invite="shareInvite"
      @logout="logout"
      @reset-demo="resetAll"
      @export-data="toast('已生成你的数据副本（演示）', 'success')"
      @delete-data="toast('已提交删除申请（演示），24 小时内完成', 'success', 2600)"
      @submit-feedback="submitFeedback"
    />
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
  background: linear-gradient(100deg, var(--hb-neutral-soft) 20%, var(--hb-bg) 40%, var(--hb-neutral-soft) 60%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.profile-skeleton__card {
  height: 156px;
  margin-top: 14px;
  border-radius: 24px;
  background: var(--hb-neutral-soft);
}

@keyframes shimmer {
  to {
    background-position: -220% 0;
  }
}

.profile-sec {
  margin-top: 16px;
}

.profile-sec--tight {
  margin-top: 14px;
}

/* ---------- 绑定手机号弹层 ---------- */
.bind {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.bind__current {
  font-size: 11.5px;
  color: var(--muted);
}

.bind__current b {
  color: var(--ink);
}

.bind__field {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 46px;
  padding: 0 13px;
  border-radius: 14px;
  border: 1px solid var(--line);
  background: var(--surface-2);
}

.bind__prefix {
  flex-shrink: 0;
  font-size: 11.5px;
  color: var(--muted);
}

.bind__field input {
  flex: 1;
  min-width: 0;
  border: none;
  background: none;
  font-size: 13px;
  color: var(--ink);
}

.bind__field input:focus {
  outline: none;
}

.bind__code {
  display: flex;
  align-items: center;
  gap: 8px;
}

.bind__code .bind__field {
  flex: 1;
  min-width: 0;
}

.bind__code-btn {
  flex-shrink: 0;
  height: 46px;
}

.bind__hint {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--muted);
}

.bind__hint svg {
  flex-shrink: 0;
}
</style>
