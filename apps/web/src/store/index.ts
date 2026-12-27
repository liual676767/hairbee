import { reactive } from "vue";
import { dateKey } from "@/domain/recommendation";
import { getStoredUser } from "@/services/session";
import type {
  AnalysisReport,
  CareTask,
  ChatMessage,
  CheckinMilestone,
  CheckinStatus,
  Coupon,
  DiagnosisAnswers,
  ImageQuality,
  PhotoMeta,
  UserProfile,
} from "@/types";

const remote = import.meta.env.VITE_API_MODE === "remote";
export const STORAGE_KEY = "fxm:frontend:v2";
const storageKey = () => remote ? "fxm:quiz:" + (getStoredUser()?.id || "guest") : STORAGE_KEY;
const CYCLE_LENGTH = 21;

export const careTasks: CareTask[] = [
  { key: "cleanse", label: "温和清洁", hint: "指腹按摩头皮 1 分钟" },
  { key: "massage", label: "头皮放松", hint: "睡前指腹按摩 3 分钟" },
  { key: "sleep", label: "早点休息", hint: "尽量 23:30 前入睡" },
];

export const checkinReward = (day: number): number => {
  if (day === 21) return 100;
  if (day === 14) return 30;
  if (day === 7) return 20;
  return 5;
};

export const shiftDateKey = (key: string, days: number): string => {
  const [y, m, d] = key.split("-").map(Number);
  const date = new Date(y, m - 1, d + days);
  return dateKey(date);
};

const weekdayCN = ["日", "一", "二", "三", "四", "五", "六"];

export const computeCheckinStatus = (checkins: string[], now = new Date()): CheckinStatus => {
  const today = dateKey(now);
  const set = new Set(checkins);
  const todayChecked = set.has(today);

  let streak = 0;
  let cursor = todayChecked ? today : shiftDateKey(today, -1);
  while (set.has(cursor) && streak < 400) {
    streak += 1;
    cursor = shiftDateKey(cursor, -1);
  }

  const cycleDay = streak === 0 ? 0 : ((streak - 1) % CYCLE_LENGTH) + 1;
  const displayDay = todayChecked ? cycleDay : (streak % CYCLE_LENGTH) + 1;
  const nextReward = todayChecked ? checkinReward((cycleDay % CYCLE_LENGTH) + 1) : checkinReward(displayDay);

  const milestones: CheckinMilestone[] = [
    { day: 7, title: "屏障观察建议", desc: "记录洗后紧绷、刺痒和出油时间", reward: 20 },
    { day: 14, title: "成分复盘", desc: "对照使用记录回顾产品与感受", reward: 30 },
    { day: 21, title: "趋势复盘", desc: "完成复测后，在历史报告对比两次问卷", reward: 100 },
  ].map((item) => ({
    ...item,
    unlocked: todayChecked && cycleDay >= item.day || !todayChecked && displayDay > item.day,
    isNext: !todayChecked && displayDay === item.day,
  }));

  const week = Array.from({ length: 7 }, (_, index) => {
    const key = shiftDateKey(today, index - 6);
    const [y, m, d] = key.split("-").map(Number);
    const date = new Date(y, m - 1, d);
    return {
      date: key,
      weekday: weekdayCN[date.getDay()],
      checked: set.has(key),
      isToday: key === today,
      isFuture: false,
    };
  });

  return {
    today,
    todayChecked,
    streak,
    displayDay,
    cycleDay,
    cycleLength: CYCLE_LENGTH,
    progressPercent: Math.round(((todayChecked ? cycleDay : displayDay - 1) / CYCLE_LENGTH) * 100),
    nextReward,
    totalCheckins: checkins.length,
    completedCycles: Math.floor(streak / CYCLE_LENGTH),
    milestones,
    week,
  };
};

const seedCoupons = (): Coupon[] => [
  {
    id: "cpn-01",
    title: "新客首单 8 折券",
    amount: "8 折",
    condition: "全场洗护可用 · 最高减 40 元",
    expireAt: "2027-01-31",
    source: "新蜜见面礼",
    used: false,
  },
  {
    id: "cpn-02",
    title: "满 129 减 20",
    amount: "¥20",
    condition: "单笔实付满 129 元可用",
    expireAt: "2027-01-15",
    source: "21 天养护计划",
    used: false,
  },
  {
    id: "cpn-03",
    title: "闺蜜同享 10 元券",
    amount: "¥10",
    condition: "无门槛 · 可转赠好友",
    expireAt: "2027-02-28",
    source: "邀请有礼",
    used: false,
  },
];

export interface PersistedState {
  user: UserProfile;
  beans: number;
  coupons: Coupon[];
  favorites: string[];
  checkins: string[];
  care: { date: string; done: string[] };
  reports: AnalysisReport[];
  activeReportId: string;
  advisorMessages: ChatMessage[];
  quizDraft: DiagnosisAnswers;
}

const createInitialState = (): PersistedState => {

  return {
    user: {
      handle: "小蜜号",
      uid: "FXM-8827-3104",
      phone: "",
      member: "普通会员",
      joinedAt: dateKey(new Date()),
    },
    beans: 0,
    coupons: seedCoupons(),
    favorites: [],
    checkins: [],
    care: { date: dateKey(new Date()), done: [] },
    reports: [],
    activeReportId: "",
    advisorMessages: [],
    quizDraft: {},
  };
};

const loadPersisted = (): PersistedState => {
  const fallback = createInitialState();
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(storageKey());
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<PersistedState>;
    if (remote) return { ...fallback, quizDraft: parsed?.quizDraft ?? {} };
    if (!parsed || !Array.isArray(parsed.reports)) return fallback;
    // Legacy demos created four fixed reports plus six dates before signup.
    const sample = parsed.reports.find(r => /^FXM-\d{8}-01$/.test(r.id));
    const reports = parsed.reports.filter(r => !/^FXM-\d{8}-(01|21|41|66)$/.test(r.id));
    for (const r of reports) if (r.source === "mock" && r.aiMetadata) {
      Object.assign(r.aiMetadata, {isAiGenerated:false, disclosure:"rule_engine_assisted", generationMethod:"rule_engine"});
      r.disclaimer = "本地问卷规则演示，仅供日常洗护参考。";
    }
    const legacyDays = sample ? Array.from({length:6}, (_,i) => shiftDateKey(dateKey(sample.createdAt), -i-1)) : [];
    const dates = Array.isArray(parsed.checkins) ? [...new Set(parsed.checkins)] : [];
    const hasSeeds = !!sample && legacyDays.every(day => dates.includes(day));
    const care = parsed.care && parsed.care.date === dateKey(new Date()) ? parsed.care : fallback.care;
    return {
      ...fallback,
      ...parsed,
      reports,
      user: { ...fallback.user, ...(parsed.user ?? {}) },
      coupons: Array.isArray(parsed.coupons) && parsed.coupons.length > 0 ? parsed.coupons : fallback.coupons,
      favorites: Array.isArray(parsed.favorites) ? parsed.favorites : fallback.favorites,
      checkins: hasSeeds ? dates.filter(day => !legacyDays.includes(day)) : dates,
      care,
      advisorMessages: Array.isArray(parsed.advisorMessages) ? parsed.advisorMessages : [],
      quizDraft: parsed.quizDraft ?? {},
      activeReportId: parsed.activeReportId && reports.some((r) => r.id === parsed.activeReportId)
        ? parsed.activeReportId
        : reports[0]?.id ?? "",
    };
  } catch {
    return fallback;
  }
};

export interface AnalysisRunState {
  status: "idle" | "running" | "done";
  progress: number;
  stepIndex: number;
}

export const store = reactive({
  ...loadPersisted(),
  photo: null as PhotoMeta | null,
  analysis: { status: "idle", progress: 0, stepIndex: 0 } as AnalysisRunState,
  advisorTyping: false,
});

export const persist = (): void => {
  if (typeof window === "undefined") return;
  const snapshot: PersistedState = {
    user: store.user,
    beans: store.beans,
    coupons: store.coupons,
    favorites: store.favorites,
    checkins: store.checkins,
    care: store.care,
    reports: store.reports,
    activeReportId: store.activeReportId,
    advisorMessages: store.advisorMessages,
    quizDraft: store.quizDraft,
  };
  try {
    window.localStorage.setItem(storageKey(), JSON.stringify(remote ? { quizDraft: store.quizDraft } : snapshot));
  } catch {
    // 存储空间不足时保持内存态，不阻断交互
  }
};

export const getActiveReport = (): AnalysisReport | null =>
  store.reports.find((item) => item.id === store.activeReportId) ?? store.reports[0] ?? null;

export const setActiveReport = (id: string): void => {
  if (store.reports.some((item) => item.id === id)) {
    store.activeReportId = id;
    persist();
  }
};

export const addAnalysisReport = (report: AnalysisReport): void => {
  store.reports = [report, ...store.reports.filter((item) => item.id !== report.id)].slice(0, 30);
  store.activeReportId = report.id;
  store.beans += 30;
  store.advisorMessages = [];
  store.quizDraft = {};
  store.analysis = { status: "done", progress: 100, stepIndex: 4 };
  persist();
};

export const toggleFavorite = (productId: string): string[] => {
  store.favorites = store.favorites.includes(productId)
    ? store.favorites.filter((id) => id !== productId)
    : [...store.favorites, productId];
  persist();
  return store.favorites;
};

export const doCheckIn = (): { awarded: boolean; rewardPoints: number; day: number; status: CheckinStatus } => {
  const status = computeCheckinStatus(store.checkins);
  if (status.todayChecked) {
    return { awarded: false, rewardPoints: 0, day: status.cycleDay, status };
  }
  const day = status.displayDay;
  const rewardPoints = checkinReward(day);
  store.checkins = [...store.checkins, status.today];
  store.beans += rewardPoints;
  persist();
  return { awarded: true, rewardPoints, day, status: computeCheckinStatus(store.checkins) };
};

export const ensureCareDate = (): void => {
  const today = dateKey(new Date());
  if (store.care.date !== today) {
    store.care = { date: today, done: [] };
    persist();
  }
};

export const toggleCareTask = (key: string): void => {
  ensureCareDate();
  store.care.done = store.care.done.includes(key)
    ? store.care.done.filter((item) => item !== key)
    : [...store.care.done, key];
  persist();
};

export const updatePhone = (phone: string): void => {
  store.user.phone = phone;
  persist();
};

export const claimCoupon = (id: string): Coupon | null => {
  const coupon = store.coupons.find((item) => item.id === id) ?? null;
  if (coupon && !coupon.used) {
    coupon.used = true;
    store.beans += 10;
    persist();
  }
  return coupon;
};

export const saveQuizAnswer = (questionId: keyof DiagnosisAnswers, value: string): void => {
  store.quizDraft = { ...store.quizDraft, [questionId]: value };
  persist();
};

export const clearQuizDraft = (): void => {
  store.quizDraft = {};
  persist();
};

export const setPhoto = (photo: PhotoMeta | null): void => {
  store.photo = photo;
};

export const setAnalysisState = (patch: Partial<AnalysisRunState>): void => {
  Object.assign(store.analysis, patch);
};

export const resetAdvisorMessages = (): void => {
  store.advisorMessages = [];
  store.advisorTyping = false;
  persist();
};

export const resetDemoData = (): void => {
  const fresh = createInitialState();
  Object.assign(store, fresh, {
    photo: null,
    analysis: { status: "idle", progress: 0, stepIndex: 0 },
    advisorTyping: false,
  });
  persist();
};

if (typeof window !== "undefined") {
  (window as unknown as { __fxmReset?: () => void }).__fxmReset = resetDemoData;
}

export const maskPhone = (phone: string): string =>
  phone.length >= 7 ? `${phone.slice(0, 3)}****${phone.slice(-4)}` : phone;
