/**
 * remote 模式冒烟脚本（真实 HTTP，不依赖浏览器）。
 *
 * 链路：健康检查 → 注册 → 登录 → /user-center/overview → 创建分析 + 提交问卷（真实 20+ 字段）
 *       → /products → 打卡 + 今日打卡状态 → 清理本次注册的账号
 *
 * 用法：
 *   node scripts/remote-smoke.mjs                  # 默认 http://127.0.0.1:8020
 *   HAIRBEE_API_BASE=http://127.0.0.1:8020 node scripts/remote-smoke.mjs
 *   SMOKE_KEEP=1 node scripts/remote-smoke.mjs     # 保留冒烟账号，便于人工排查
 *
 * 行为约定（诚实优先）：
 * - 服务未启动 / 不可达：console.warn 后以退出码 0 跳过，绝不假装通过。
 * - 任何断言失败：打印失败步骤与响应体，以退出码 1 结束。
 * - 本次注册的账号默认在结束时注销（删除全部个人数据），脚本可重复执行。
 */
import { randomUUID } from "node:crypto";

const BASE = (process.env.HAIRBEE_API_BASE || "http://127.0.0.1:8020").replace(/\/$/, "");
const API = `${BASE}/api/v1`;
const KEEP = process.env.SMOKE_KEEP === "1";
const TIMEOUT_MS = Number(process.env.SMOKE_TIMEOUT_MS || 15000);
const PROBE_TIMEOUT_MS = 2000;

const stamp = Date.now().toString(36);
const account = `e-smoke-${stamp}@hairbee.test`;
const password = `Hairbee${stamp.slice(-4)}9`;

const results = [];
const pass = (name, extra = "") => {
  results.push({ name, ok: true });
  console.log(`✓ ${name}${extra ? ` — ${extra}` : ""}`);
};
const fail = (name, error) => {
  results.push({ name, ok: false, error: String(error).slice(0, 500) });
  console.log(`✗ ${name}: ${String(error).slice(0, 300)}`);
};

class SmokeError extends Error {
  constructor(status, code, message, body) {
    super(`${status} ${code} ${message}`);
    this.status = status;
    this.code = code;
    this.body = body;
  }
}

/** 统一解包：`{code:0,data}` 取 data；其余原样返回。 */
const unwrap = (body) => (body && typeof body.code === "number" && "data" in body ? body.data : body);

const call = async (method, path, { token, body, timeoutMs = TIMEOUT_MS } = {}) => {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(`${API}${path}`, {
      method,
      headers: {
        Accept: "application/json",
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        "X-Request-ID": randomUUID().replace(/-/g, ""),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
  const text = await res.text();
  let parsed = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    parsed = { raw: text.slice(0, 300) };
  }
  if (!res.ok) {
    const err = parsed?.error ?? {};
    throw new SmokeError(res.status, err.code ?? parsed?.code ?? `HTTP_${res.status}`, err.message ?? parsed?.message ?? "请求失败", parsed);
  }
  return unwrap(parsed);
};

/**
 * 探针返回三态：
 * - { reachable: false }            端口没人监听 → 跳过（退出码 0）
 * - { reachable: true, healthy: false, info }  端口有服务但 5xx → 视为环境异常，失败（退出码 1）
 * - { reachable: true, healthy: true, info }
 */
const probe = async () => {
  let anyResponse = false;
  let lastInfo = "";
  for (const path of ["/health/live", "/api/v1/health"]) {
    try {
      const res = await fetch(`${BASE}${path}`, { signal: AbortSignal.timeout(PROBE_TIMEOUT_MS) });
      anyResponse = true;
      lastInfo = `${BASE}${path} (${res.status})`;
      if (res.status < 400) return { reachable: true, healthy: true, info: lastInfo };
    } catch {
      /* 连接失败 → 继续尝试下一个探针 */
    }
  }
  if (!anyResponse) return { reachable: false, healthy: false, info: "" };
  return { reachable: true, healthy: false, info: lastInfo || `${BASE} (非 2xx/3xx)` };
};

const QUESTIONNAIRE = {
  age_range: "25_34",
  gender: "prefer_not_to_say",
  hair_type: "straight_medium",
  scalp_oiliness: "oily",
  wash_frequency: "every_other_day",
  dandruff: "mild",
  scalp_itching: "occasional",
  scalp_sensitivity: "mild",
  hair_loss: "none",
  hair_loss_duration: "none",
  thinning_areas: ["none"],
  chemical_treatment: ["none"],
  warning_signs: ["none"],
  sleep_hours: "7_to_8",
  stress_level: "moderate",
  diet_pattern: "balanced",
  care_goals: ["oil_control", "scalp_soothing"],
  routine_preference: "moderate",
  fragrance_preference: "no_preference",
  special_conditions: ["none"],
  notes: "apps/web/scripts/remote-smoke.mjs 冒烟问卷",
  budget_min_cny: 70,
  budget_max_cny: 129,
  intolerance_ingredients: [],
};

const main = async () => {
  const probeInfo = await probe();
  if (!probeInfo.reachable) {
    console.warn(`[remote-smoke] 未检测到可用的 HairBee 服务（${BASE}），已跳过本次冒烟。`);
    console.warn("[remote-smoke] 启动方式示例：cd services/api && python -m uvicorn app.main:app --host 127.0.0.1 --port 8020");
    return 0;
  }
  if (!probeInfo.healthy) {
    fail("健康检查", new Error(`服务可达但未就绪：${probeInfo.info}`));
    console.warn("[remote-smoke] 端口有服务但健康检查失败，未继续业务链路（不把异常环境当成通过）。");
    return 1;
  }
  console.log(`[remote-smoke] 目标服务：${probeInfo.info}`);

  let token = "";
  let registered = false;

  try {
    /* 1. 注册 */
    const registeredBody = await call("POST", "/auth/register", {
      body: { account, password, nickname: "冒烟测试", consent_privacy: true },
    });
    token = registeredBody?.token?.access_token ?? "";
    if (!token || !registeredBody?.token?.refresh_token) throw new Error("注册响应缺少 token.access_token / token.refresh_token");
    if (!registeredBody?.user?.id) throw new Error("注册响应缺少 user.id");
    registered = true;
    pass("注册 /auth/register", `user=${registeredBody.user.user_no ?? registeredBody.user.id} is_demo=${registeredBody.is_demo ?? "?"}`);

    /* 2. 登录（独立走登录端点，验证密码与令牌签发） */
    const loginBody = await call("POST", "/auth/login", { body: { account, password } });
    token = loginBody?.token?.access_token ?? "";
    if (!token) throw new Error("登录响应缺少 token.access_token");
    pass("登录 /auth/login", `expires_in=${loginBody.token.expires_in}s`);

    /* 3. 个人中心概览 */
    const overview = await call("GET", "/user-center/overview", { token });
    if (!overview?.user?.id) throw new Error("overview 缺少 user.id");
    if (typeof overview?.stats?.points_balance !== "number") throw new Error("overview 缺少 stats.points_balance");
    pass("概览 /user-center/overview", `points=${overview.stats.points_balance} checkin_days=${overview.stats.checkin_days}`);

    /* 4. 创建分析任务（真实状态机起点） */
    const analysis = await call("POST", "/user-center/analyses", { token, body: { nickname: "冒烟测试" } });
    if (!analysis?.id) throw new Error("创建分析缺少 id");
    const analysisId = analysis.id;
    pass("创建分析 POST /user-center/analyses", `state=${analysis.state}`);

    /* 5. 提交问卷（照片未齐时允许保存，状态保持 draft） */
    const afterQuiz = await call("PUT", `/user-center/analyses/${encodeURIComponent(analysisId)}/questionnaire`, {
      token,
      body: QUESTIONNAIRE,
    });
    if (!afterQuiz?.id) throw new Error("问卷响应缺少 id");
    pass("提交问卷 PUT …/questionnaire", `state=${afterQuiz.state}`);

    /* 6. 任务快照可读（轮询同款端点） */
    const snapshot = await call("GET", `/user-center/analyses/${encodeURIComponent(analysisId)}`, { token });
    if (!snapshot?.state) throw new Error("快照缺少 state");
    pass("任务快照 GET …/analyses/{id}", `state=${snapshot.state}`);

    /* 7. 商品列表（统一入口下必须带 Bearer） */
    const products = await call("GET", "/products?page_size=5", { token });
    const items = Array.isArray(products?.items) ? products.items : [];
    if (!Array.isArray(products?.items)) throw new Error("商品响应缺少 items 数组");
    pass("商品 GET /products", `total=${products.total ?? items.length} 首条=${items[0]?.product_uid ?? items[0]?.name ?? "空"}`);

    /* 8. 推荐引擎（带真实画像，验证第四阶段链路）
       统一入口下 user_key 被强制绑定为登录用户 ID（main.py reco_require_identity），
       传其他值会 403 FORBIDDEN。与前端 httpAdapter 一致使用 "anonymous"（服务端白名单允许）。 */
    const reco = await call("POST", "/recommendations", {
      token,
      body: {
        user_key: "anonymous",
        profile: {
          scalp_oiliness: "oily",
          dandruff: "mild",
          scalp_sensitivity: "mild",
          care_goals: ["oil_control", "scalp_soothing"],
          budget_min: 70,
          budget_max: 129,
        },
        options: { limit: 3, include_trace: false },
      },
    });
    const picked = Array.isArray(reco?.recommendations) ? reco.recommendations : [];
    pass("推荐 POST /recommendations", `返回 ${picked.length} 款`);

    /* 9. 打卡（幂等：当日重复打卡不应 500） */
    const checkin = await call("POST", "/user-center/checkins", { token, body: { note: "remote-smoke" } });
    if (typeof checkin?.points_awarded !== "number" && typeof checkin?.current_streak !== "number") {
      throw new Error("打卡响应缺少 points_awarded / current_streak");
    }
    pass("打卡 POST /user-center/checkins", `streak=${checkin.current_streak ?? "?"} +${checkin.points_awarded ?? 0}蜜豆`);

    /* 10. 今日打卡状态 + 当月日历 */
    const today = await call("GET", "/user-center/checkins/today", { token });
    const todayFlag = today?.checked_in ?? today?.checked_in_today;
    if (todayFlag !== true) throw new Error(`今日打卡状态未更新：${JSON.stringify(today).slice(0, 200)}`);
    const now = new Date();
    const calendar = await call("GET", `/user-center/checkins/calendar?year=${now.getFullYear()}&month=${now.getMonth() + 1}`, { token });
    const days = Array.isArray(calendar?.days) ? calendar.days : [];
    const checkedDays = days.filter((day) => day?.checked === true).length;
    if (checkedDays < 1) throw new Error(`日历未记录今日打卡：checked_days=${calendar?.checked_days ?? "?"}`);
    pass("今日状态 + 日历", `checked_in=true 本月打卡=${checkedDays} 天`);
  } catch (err) {
    fail("remote 冒烟链路", err);
    if (err?.body) console.log(`  响应体：${JSON.stringify(err.body).slice(0, 600)}`);
  } finally {
    /* 清理：注销本次注册账号，避免污染开发库 */
    if (registered && !KEEP && token) {
      try {
        await call("POST", "/user-center/account/delete", { token, body: { password, confirmation: "确认注销" } });
        console.log("✓ 已注销冒烟账号（SMOKE_KEEP=1 可保留）");
      } catch (err) {
        console.warn(`[remote-smoke] 冒烟账号清理失败（不影响链路结论）：${err.message}`);
      }
    } else if (registered && KEEP) {
      console.log(`[remote-smoke] SMOKE_KEEP=1，保留账号 ${account}`);
    }
  }

  const failed = results.filter((item) => !item.ok);
  console.log(`\n[remote-smoke] 结果：${results.length - failed.length}/${results.length} 通过`);
  return failed.length === 0 ? 0 : 1;
};

main()
  .then((code) => {
    process.exitCode = code;
  })
  .catch((err) => {
    console.error("[remote-smoke] 脚本异常：", err);
    process.exitCode = 1;
  });
