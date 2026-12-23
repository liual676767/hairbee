import type { DiagnosisQuestion, HairProfile, HairProfileId } from "@/types";

export const hairProfiles: Record<HairProfileId, HairProfile> = {
  oil_control: {
    id: "oil_control",
    name: "油性头皮倾向",
    shortName: "净澈控油",
    latin: "CLEAR & BALANCE",
    description: "头皮出油快、发根支撑时间短，清洁与温和平衡更重要。",
    color: "#D9576B",
    softColor: "#FCE9E5",
    ingredientGoals: ["氨基酸表活", "PCA 锌", "水杨酸"],
    avoidIngredients: ["高浓度皂基", "厚重硅油叠加"],
  },
  sensitive_care: {
    id: "sensitive_care",
    name: "敏感头皮倾向",
    shortName: "舒缓维稳",
    latin: "SOOTHE & REPAIR",
    description: "头皮容易紧绷、刺痒或泛红，应优先减少刺激并加强屏障护理。",
    color: "#5F8A6B",
    softColor: "#EAF2E8",
    ingredientGoals: ["泛醇", "积雪草", "神经酰胺"],
    avoidIngredients: ["高浓度香精", "强去脂表活", "酒精排名靠前"],
  },
  anti_dandruff: {
    id: "anti_dandruff",
    name: "头屑反复倾向",
    shortName: "净屑平衡",
    latin: "FLAKE RITUAL",
    description: "头皮屑和瘙痒反复出现，适合周期性使用功效成分并观察耐受。",
    color: "#B9822C",
    softColor: "#FBF0DA",
    ingredientGoals: ["吡罗克酮乙醇胺盐", "水杨酸", "甘草酸二钾"],
    avoidIngredients: ["频繁叠加多种强功效成分"],
  },
  repair_damaged: {
    id: "repair_damaged",
    name: "发丝受损倾向",
    shortName: "修护强韧",
    latin: "REPAIR & STRENGTHEN",
    description: "染烫后毛鳞片受损、干枯分叉，需要兼顾头皮清洁与发丝修护。",
    color: "#B9754A",
    softColor: "#F8EDE3",
    ingredientGoals: ["水解角蛋白", "泛醇", "神经酰胺"],
    avoidIngredients: ["高浓度清洁表活长期单用", "热损伤叠加"],
  },
  volume_balance: {
    id: "volume_balance",
    name: "细软塌倾向",
    shortName: "蓬松平衡",
    latin: "AIRY VOLUME",
    description: "发丝直径细、贴头皮，适合轻负担配方与发根蓬松护理。",
    color: "#9B6AA8",
    softColor: "#F4EEF6",
    ingredientGoals: ["轻量聚合物", "咖啡因", "水解小麦蛋白"],
    avoidIngredients: ["厚重成膜剂", "高比例重硅油"],
  },
};

export const profileOrder: HairProfileId[] = [
  "oil_control",
  "sensitive_care",
  "anti_dandruff",
  "repair_damaged",
  "volume_balance",
];

export const diagnosisQuestions: DiagnosisQuestion[] = [
  {
    id: "scalpOil",
    eyebrow: "头皮状态",
    title: "洗完头多久开始明显出油？",
    description: "按最近一个月的日常状态选择，不必参考加班或旅行等特殊日子。",
    options: [
      {
        value: "under_12h",
        label: "不到半天",
        hint: "午后发根已经成缕",
        effects: { oil_control: 3, volume_balance: 1 },
      },
      {
        value: "one_day",
        label: "约 1 天",
        hint: "第二天早上就需要洗头",
        effects: { oil_control: 2 },
      },
      {
        value: "two_days",
        label: "约 2 天",
        hint: "第二天下午开始变油",
        effects: { oil_control: 1, volume_balance: 1 },
      },
      {
        value: "three_days",
        label: "3 天或更久",
        hint: "头皮和头发都比较干",
        effects: { sensitive_care: 1, repair_damaged: 1 },
      },
    ],
  },
  {
    id: "comfort",
    eyebrow: "头皮感受",
    title: "洗后或一天结束时，头皮最常是什么感受？",
    description: "同时考虑刺痒、紧绷，以及更换产品后的耐受反应。",
    options: [
      {
        value: "comfortable",
        label: "基本舒适",
        hint: "没有明显紧绷、刺痒或泛红",
        effects: {},
      },
      {
        value: "reactive",
        label: "容易紧绷或刺痛",
        hint: "换新产品时更明显",
        effects: { sensitive_care: 3 },
      },
      {
        value: "itchy",
        label: "经常发痒",
        hint: "抓挠后可能有小颗粒",
        effects: { sensitive_care: 2, anti_dandruff: 2 },
      },
      {
        value: "greasy",
        label: "又油又闷",
        hint: "发根贴头皮，头皮不透气",
        effects: { oil_control: 3, volume_balance: 1 },
      },
    ],
  },
  {
    id: "dandruff",
    eyebrow: "头屑观察",
    title: "肩部或梳子上能看到头屑吗？",
    description: "自然光下观察即可，不需要刻意用力刮头皮。",
    options: [
      { value: "none", label: "几乎没有", effects: {} },
      {
        value: "occasional",
        label: "偶尔少量",
        hint: "换季时更明显",
        effects: { anti_dandruff: 2 },
      },
      {
        value: "frequent",
        label: "经常可见",
        hint: "细小白屑反复出现",
        effects: { anti_dandruff: 3, sensitive_care: 1 },
      },
      {
        value: "large_flakes",
        label: "有较大片屑",
        hint: "可能伴随泛红或厚痂",
        effects: { anti_dandruff: 3, sensitive_care: 2 },
      },
    ],
  },
  {
    id: "treatment",
    eyebrow: "染烫与发丝",
    title: "过去 12 个月染烫过几次？",
    description: "包括补染、漂发和拉直；发尾如果干燥分叉，可选更高频项。",
    options: [
      { value: "none", label: "没有", effects: {} },
      { value: "once", label: "1 次", effects: { repair_damaged: 1 } },
      {
        value: "multiple",
        label: "2 至 3 次",
        effects: { repair_damaged: 2, sensitive_care: 1 },
      },
      {
        value: "frequent",
        label: "4 次或更多",
        hint: "含漂发、频繁补染",
        effects: { repair_damaged: 3, sensitive_care: 1 },
      },
    ],
  },
  {
    id: "washFrequency",
    eyebrow: "洗发频率",
    title: "最近一个月通常多久洗一次头？",
    description: "按大多数日子的习惯选择，不计算运动后的临时清洗。",
    options: [
      {
        value: "daily",
        label: "几乎每天",
        hint: "一天不洗就很难受",
        effects: { oil_control: 2, sensitive_care: 1 },
      },
      { value: "alternate", label: "隔天一次", effects: { oil_control: 1 } },
      {
        value: "twice_week",
        label: "每周 2 次左右",
        effects: { volume_balance: 1 },
      },
      {
        value: "weekly_or_less",
        label: "每周 1 次或更少",
        hint: "头皮偏干或发丝较干",
        effects: { sensitive_care: 1, repair_damaged: 1, volume_balance: 1 },
      },
    ],
  },
  {
    id: "climate",
    eyebrow: "城市气候",
    title: "你所在城市今年的气候更接近哪种？",
    description: "跨城市生活时，以一年中居住时间更长的城市为准。",
    options: [
      {
        value: "humid_hot",
        label: "湿热、出汗多",
        hint: "闷热季节长",
        effects: { oil_control: 2, volume_balance: 1 },
      },
      {
        value: "dry_cold",
        label: "干冷或湿度低",
        hint: "秋冬容易起静电、干枯",
        effects: { sensitive_care: 1, repair_damaged: 2 },
      },
      {
        value: "seasonal",
        label: "换季温差明显",
        hint: "头屑或刺痒常随季节波动",
        effects: { sensitive_care: 2, anti_dandruff: 1 },
      },
      { value: "stable_mild", label: "气候相对温和稳定", effects: {} },
    ],
  },
  {
    id: "stress",
    eyebrow: "作息压力",
    title: "最近一个月的作息与压力状态如何？",
    description: "熬夜和持续压力可能影响头皮舒适度，请选择最接近的状态。",
    options: [
      { value: "low", label: "作息规律、压力低", effects: {} },
      {
        value: "occasional",
        label: "偶尔熬夜或压力大",
        hint: "每周 1 至 2 次",
        effects: { oil_control: 1 },
      },
      {
        value: "frequent",
        label: "经常熬夜或压力偏高",
        hint: "每周 3 次以上",
        effects: { oil_control: 2, sensitive_care: 1 },
      },
      {
        value: "severe",
        label: "长期作息不规律、压力高",
        effects: { oil_control: 2, sensitive_care: 2, anti_dandruff: 1 },
      },
    ],
  },
  {
    id: "budget",
    eyebrow: "预算偏好",
    title: "单瓶洗发水更希望控制在哪个价格带？",
    description: "预算只影响同匹配度产品的排序，不会改变发质判断。",
    options: [
      { value: "value", label: "80 元以内", hint: "高性价比优先", effects: {} },
      { value: "mid", label: "80–120 元", hint: "成分与价格兼顾", effects: {} },
      { value: "premium", label: "120–200 元", hint: "更关注配方与体验", effects: {} },
      { value: "flexible", label: "200 元以上也可", hint: "只要真正适合", effects: {} },
    ],
  },
];

/** 演示与默认报告使用的八题答案：轻度出油、整体状态良好 */
export const defaultAnswers: Record<string, string> = {
  scalpOil: "two_days",
  comfort: "comfortable",
  dandruff: "none",
  treatment: "none",
  washFrequency: "alternate",
  climate: "stable_mild",
  stress: "occasional",
  budget: "mid",
};

export const budgetLabel: Record<string, string> = {
  value: "80 元以内",
  mid: "80–120 元",
  premium: "120–200 元",
  flexible: "200 元以上也可",
};

export function answerLabel(questionId: string, value?: string): string {
  if (!value) return "未作答";
  const q = diagnosisQuestions.find((item) => item.id === questionId);
  return q?.options.find((item) => item.value === value)?.label ?? value;
}
