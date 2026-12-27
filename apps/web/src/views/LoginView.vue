<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ArrowLeft, Check, Eye, EyeOff, LoaderCircle, LockKeyhole, ShieldCheck, UserRound } from "lucide-vue-next";
import BeeAvatar from "@/components/BeeAvatar.vue";
import { request } from "@/services/http";
import { saveSession, type SessionUser } from "@/services/session";
import { toast } from "@/composables/useToast";

/**
 * 登录 / 注册页（remote 模式）。
 * - 端点：POST /api/v1/auth/login 与 /api/v1/auth/register（第一阶段 JWT 权威）
 * - 真实响应：{code:0, data:{token:{access_token,refresh_token,...}, user:{...}, is_demo}}
 * - 令牌落盘：access_token → localStorage["fxm:token"]，refresh_token → localStorage["fxm:refresh"]
 */
type Tab = "login" | "register";

interface AuthResult {
  token?: { access_token?: string; refresh_token?: string };
  user?: Record<string, unknown>;
  is_demo?: boolean;
}

const route = useRoute();
const router = useRouter();

const tab = ref<Tab>(route.query.mode === "register" ? "register" : "login");
const account = ref("");
const password = ref("");
const nickname = ref("");
const consent = ref(false);
const showPassword = ref(false);
const submitting = ref(false);
const errorText = ref("");

const redirect = computed(() => {
  const raw = route.query.redirect;
  const value = Array.isArray(raw) ? raw[0] : raw;
  return typeof value === "string" && value.startsWith("/") && !value.startsWith("/login") ? value : "/home";
});

const isRegister = computed(() => tab.value === "register");
const submitLabel = computed(() => (submitting.value ? (isRegister.value ? "注册中…" : "登录中…") : isRegister.value ? "注册并登录" : "登录"));

const switchTab = (next: Tab) => {
  if (submitting.value) return;
  tab.value = next;
  errorText.value = "";
};

const validate = (): string => {
  const name = account.value.trim();
  if (name.length < 4) return "账号至少 4 位（手机号或邮箱）";
  if (!password.value) return "请输入密码";
  if (isRegister.value) {
    if (nickname.value.trim().length < 1) return "请填写昵称";
    if (password.value.length < 8) return "密码至少 8 位";
    if (!/[A-Za-z]/.test(password.value) || !/\d/.test(password.value)) return "密码需同时包含字母和数字";
    if (!consent.value) return "请先阅读并同意隐私政策与用户协议";
  }
  return "";
};

const toSessionUser = (raw: Record<string, unknown> | undefined): SessionUser | null => {
  if (!raw) return null;
  return {
    id: String(raw.id ?? ""),
    account: typeof raw.email === "string" ? raw.email : typeof raw.phone === "string" ? raw.phone : undefined,
    nickname: String(raw.nickname ?? "蜜友"),
    phone: typeof raw.phone === "string" ? raw.phone : undefined,
    isDemo: Boolean(raw.is_demo),
  };
};

const submit = async () => {
  if (submitting.value) return;
  const message = validate();
  if (message) {
    errorText.value = message;
    toast(message, "warn");
    return;
  }
  errorText.value = "";
  submitting.value = true;
  try {
    const body = isRegister.value
      ? {
          account: account.value.trim(),
          password: password.value,
          nickname: nickname.value.trim(),
          consent_privacy: true,
        }
      : { account: account.value.trim(), password: password.value };

    const result = await request<AuthResult>("POST", isRegister.value ? "/auth/register" : "/auth/login", {
      body,
      auth: false,
    });
    const accessToken = result?.token?.access_token;
    const refreshToken = result?.token?.refresh_token;
    if (!accessToken || !refreshToken) {
      throw new Error("服务端未返回登录令牌，请稍后重试");
    }
    saveSession({ accessToken, refreshToken }, toSessionUser(result.user));
    toast(isRegister.value ? "注册成功，欢迎加入发小蜜" : "登录成功", "success");
    await router.replace(redirect.value);
    location.reload();
  } catch (err) {
    const text = err instanceof Error ? err.message : "登录失败，请稍后重试";
    errorText.value = text;
    toast(text, "warn");
  } finally {
    submitting.value = false;
  }
};

const goHome = () => router.replace("/home");
</script>

<template>
  <div class="page login">
    <header class="login__top">
      <button type="button" class="icon-btn" aria-label="返回首页" @click="goHome">
        <ArrowLeft :size="19" :stroke-width="2" />
      </button>
      <span class="login__brand">
        <BeeAvatar :size="26" ring />
        发小蜜
      </span>
    </header>

    <main class="login__main">
      <section class="login__intro">
        <span class="eyebrow">Sign in · 账号</span>
        <h1 class="display">登录后，<br />记录每一次变化。</h1>
        <p>检测报告、21 天养护打卡与收藏都会同步到你的账号；不登录也可以浏览商品与成分。</p>
      </section>

      <div class="login__tabs" role="tablist" aria-label="登录或注册">
        <button
          type="button"
          role="tab"
          class="login__tab"
          :class="{ 'is-active': tab === 'login' }"
          :aria-selected="tab === 'login'"
          @click="switchTab('login')"
        >
          登录
        </button>
        <button
          type="button"
          role="tab"
          class="login__tab"
          :class="{ 'is-active': tab === 'register' }"
          :aria-selected="tab === 'register'"
          @click="switchTab('register')"
        >
          注册
        </button>
      </div>

      <form class="login__form" novalidate @submit.prevent="submit">
        <label class="field login__field">
          <UserRound :size="16" :stroke-width="1.9" />
          <input
            v-model="account"
            type="text"
            autocomplete="username"
            inputmode="text"
            maxlength="120"
            placeholder="手机号或邮箱"
            aria-label="账号"
          />
        </label>

        <label v-if="isRegister" class="field login__field">
          <BeeAvatar :size="16" />
          <input
            v-model="nickname"
            type="text"
            autocomplete="nickname"
            maxlength="30"
            placeholder="昵称（展示在报告里）"
            aria-label="昵称"
          />
        </label>

        <label class="field login__field">
          <LockKeyhole :size="16" :stroke-width="1.9" />
          <input
            v-model="password"
            :type="showPassword ? 'text' : 'password'"
            :autocomplete="isRegister ? 'new-password' : 'current-password'"
            maxlength="64"
            :placeholder="isRegister ? '密码（至少 8 位，含字母和数字）' : '密码'"
            aria-label="密码"
          />
          <button type="button" class="login__eye" :aria-label="showPassword ? '隐藏密码' : '显示密码'" @click="showPassword = !showPassword">
            <EyeOff v-if="showPassword" :size="15" :stroke-width="1.9" />
            <Eye v-else :size="15" :stroke-width="1.9" />
          </button>
        </label>

        <button
          v-if="isRegister"
          type="button"
          class="login__consent"
          role="checkbox"
          :aria-checked="consent"
          @click="consent = !consent"
        >
          <span class="login__box" :class="{ 'is-on': consent }">
            <Check v-if="consent" :size="12" :stroke-width="3" />
          </span>
          <span>我已阅读并同意《隐私政策》与《用户协议》，同意按说明处理我的发质数据。</span>
        </button>

        <p v-if="errorText" class="login__error" role="alert">{{ errorText }}</p>

        <button type="submit" class="btn btn--primary btn--block login__submit" :disabled="submitting">
          <LoaderCircle v-if="submitting" :size="16" :stroke-width="2.2" class="login__spin" />
          {{ submitLabel }}
        </button>
      </form>

      <p class="login__switch">
        <template v-if="isRegister">已经有账号了？<button type="button" @click="switchTab('login')">直接登录</button></template>
        <template v-else>还没有账号？<button type="button" @click="switchTab('register')">注册一个</button></template>
      </p>

      <div class="login__note">
        <ShieldCheck :size="13" :stroke-width="1.9" />
        <p>账号与令牌由服务端签发；本页只在浏览器本地保存访问令牌，退出登录即清除。</p>
      </div>
    </main>
  </div>
</template>

<style scoped>
.login {
  min-height: 100dvh;
  padding-bottom: 40px;
  background:
    radial-gradient(80% 50% at 20% 0%, #ffe9dd 0%, rgba(255, 233, 221, 0) 62%),
    radial-gradient(60% 40% at 100% 100%, #f7e6c4 0%, rgba(247, 230, 196, 0) 62%),
    var(--bg);
}

.login__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: calc(env(safe-area-inset-top, 0px) + 14px) var(--pad-x) 6px;
}

.login__brand {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--ink);
}

.login__main {
  padding: 8px var(--pad-x) 0;
}

.login__intro h1 {
  margin-top: 10px;
  font-size: clamp(27px, 7.4vw, 32px);
  line-height: 1.3;
  text-wrap: balance;
}

.login__intro p {
  margin-top: 10px;
  max-width: 320px;
  font-size: 12.2px;
  line-height: 1.72;
  color: var(--ink-3);
}

.login__tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  margin-top: 22px;
  padding: 4px;
  border-radius: 14px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}

.login__tab {
  height: 40px;
  border-radius: 11px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-3);
  transition: background 0.2s ease, color 0.2s ease, box-shadow 0.2s ease;
}

.login__tab.is-active {
  background: var(--surface);
  color: var(--ink);
  box-shadow: var(--shadow-1);
}

.login__form {
  display: flex;
  flex-direction: column;
  gap: 11px;
  margin-top: 16px;
}

.login__field {
  height: 50px;
  border-radius: 14px;
  color: var(--muted);
}

.login__field input {
  color: var(--ink);
}

.login__eye {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  color: var(--muted);
  flex-shrink: 0;
}

.login__consent {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 2px;
  padding: 2px;
  text-align: left;
  font-size: 11.5px;
  line-height: 1.62;
  color: var(--ink-3);
}

.login__box {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  margin-top: 1px;
  border-radius: 6px;
  border: 1.5px solid var(--line-strong);
  background: var(--surface);
  color: #fff;
  flex-shrink: 0;
  transition: background 0.18s ease, border-color 0.18s ease;
}

.login__box.is-on {
  background: var(--rose);
  border-color: var(--rose);
}

.login__error {
  padding: 9px 12px;
  border-radius: 11px;
  background: var(--rose-soft);
  color: var(--rose-deep);
  font-size: 12px;
  line-height: 1.55;
}

.login__submit {
  margin-top: 4px;
}

.login__spin {
  animation: spin 0.9s linear infinite;
}

.login__switch {
  margin-top: 14px;
  text-align: center;
  font-size: 12px;
  color: var(--ink-3);
}

.login__switch button {
  color: var(--rose-deep);
  font-weight: 600;
  padding: 2px 3px;
}

.login__note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin-top: 26px;
  padding: 11px 13px;
  border-radius: 14px;
  background: rgba(255, 253, 249, 0.86);
  border: 1px solid var(--line);
  color: var(--ink-3);
}

.login__note p {
  font-size: 11px;
  line-height: 1.62;
}

.login__note svg {
  flex-shrink: 0;
  margin-top: 1px;
  color: var(--sage-deep);
}
</style>
