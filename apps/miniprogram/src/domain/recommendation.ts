import { diagnosisQuestions, hairProfiles, profileOrder, defaultAnswers } from "@/data/questionnaire";
import { products } from "@/data/products";
import type {
  AnalysisReport,
  DiagnosisAnswers,
  HairProfile,
  HairProfileId,
  ImageQuality,
  IssueScore,
  Product,
  Recommendation,
  ReportListItem,
} from "@/types";

const clamp = (value: number, min = 0, max = 100) => Math.min(max, Math.max(min, Math.round(value)));

const optionFor = (questionId: string, answer?: string) => {
  const question = diagnosisQuestions.find((item) => item.id === questionId);
  return question?.options.find((item) => item.value === answer);
};

export const getProfileScores = (answers: DiagnosisAnswers): Record<HairProfileId, number> => {
  const scores = Object.fromEntries(profileOrder.map((id) => [id, 0])) as Record<HairProfileId, number>;
  diagnosisQuestions.forEach((question) => {
    const option = optionFor(question.id, answers[question.id]);
    if (!option) return;
    Object.entries(option.effects).forEach(([profileId, weight]) => {
      scores[profileId as HairProfileId] += weight ?? 0;
    });
  });
  return scores;
};

const issueLevel = (score: number, labels: [string, string, string, string]) => {
  if (score >= 78) return labels[3];
  if (score >= 58) return labels[2];
  if (score >= 35) return labels[1];
  return labels[0];
};

export const buildIssues = (answers: DiagnosisAnswers): IssueScore[] => {
  const oil = optionFor("scalpOil", answers.scalpOil);
  const comfort = optionFor("comfort", answers.comfort);
  const dandruff = optionFor("dandruff", answers.dandruff);
  const treatment = optionFor("treatment", answers.treatment);
  const washFrequency = optionFor("washFrequency", answers.washFrequency);
  const climate = optionFor("climate", answers.climate);
  const stress = optionFor("stress", answers.stress);

  const oilScore = clamp(
    28 +
      (oil?.effects.oil_control ?? 0) * 17 +
      (comfort?.effects.oil_control ?? 0) * 8 +
      (washFrequency?.effects.oil_control ?? 0) * 6 +
      (climate?.effects.oil_control ?? 0) * 5 +
      (stress?.effects.oil_control ?? 0) * 5,
  );
  const sensitivityScore = clamp(
    22 +
      (comfort?.effects.sensitive_care ?? 0) * 15 +
      (washFrequency?.effects.sensitive_care ?? 0) * 5 +
      (climate?.effects.sensitive_care ?? 0) * 8 +
      (stress?.effects.sensitive_care ?? 0) * 10,
  );
  const flakeScore = clamp(
    18 +
      (dandruff?.effects.anti_dandruff ?? 0) * 19 +
      (comfort?.effects.anti_dandruff ?? 0) * 6 +
      (climate?.effects.anti_dandruff ?? 0) * 5 +
      (stress?.effects.anti_dandruff ?? 0) * 5,
  );
  const damageScore = clamp(
    20 +
      (treatment?.effects.repair_damaged ?? 0) * 17 +
      (climate?.effects.repair_damaged ?? 0) * 10 +
      (washFrequency?.effects.repair_damaged ?? 0) * 5,
  );
  const densityScore = clamp(
    24 +
      (oil?.effects.volume_balance ?? 0) * 12 +
      (comfort?.effects.volume_balance ?? 0) * 9 +
      (washFrequency?.effects.volume_balance ?? 0) * 7 +
      (climate?.effects.volume_balance ?? 0) * 5,
  );

  return [
    {
      key: "oil",
      label: "头皮出油",
      score: oilScore,
      level: issueLevel(oilScore, ["平衡", "轻度", "中度", "偏重"]),
      summary: oilScore >= 58 ? "建议缩短发根停留负担，分区清洁。" : "当前油脂节奏较稳定。",
    },
    {
      key: "sensitivity",
      label: "头皮敏感",
      score: sensitivityScore,
      level: issueLevel(sensitivityScore, ["稳定", "轻微", "中度", "明显"]),
      summary:
        sensitivityScore >= 58
          ? "优先精简香精和强功效叠加，观察 7 天耐受。"
          : "暂无明显敏感信号，继续保持温和护理。",
    },
    {
      key: "flake",
      label: "头屑反复",
      score: flakeScore,
      level: issueLevel(flakeScore, ["少", "偶发", "常见", "明显"]),
      summary:
        flakeScore >= 58 ? "功效成分宜周期使用，不建议每天高频叠加。" : "头屑信号较低，保持清洁并避免抓挠。",
    },
    {
      key: "damage",
      label: "发丝受损",
      score: damageScore,
      level: issueLevel(damageScore, ["健康", "轻度", "中度", "偏重"]),
      summary:
        damageScore >= 58
          ? "把修护重点放在发中至发尾，减少热工具叠加。"
          : "发丝结构整体稳定，继续做好防晒与减少摩擦。",
    },
    {
      key: "density",
      label: "细软扁塌",
      score: densityScore,
      level: issueLevel(densityScore, ["饱满", "轻微", "中度", "明显"]),
      summary:
        densityScore >= 58 ? "选择轻量配方，洗后重点吹干发根。" : "发根支撑状态尚可，保持当前护理节奏。",
    },
  ];
};

const scoreProduct = (
  product: Product,
  targetProfile: HairProfile,
  secondaryProfile: HairProfile,
  avoidIngredients: string[],
  answers: DiagnosisAnswers,
  flakeScore: number,
) => {
  const tagScore = product.tags.reduce((total, tag) => {
    if (tag === targetProfile.id) return total + 10;
    if (tag === secondaryProfile.id) return total + 8;
    return total;
  }, 0);

  const goalProfiles = [targetProfile, secondaryProfile];
  const ingredientScore = product.ingredients.reduce((total, ingredient) => {
    const isGoal = goalProfiles.some((profile) =>
      profile.ingredientGoals.some(
        (goal) => ingredient.name.includes(goal) || goal.includes(ingredient.name),
      ),
    );
    return total + (isGoal ? 6 : 1);
  }, 0);

  const cautionPenalty = product.caution.length > 0 ? 1 : 0;
  const avoidPenalty = avoidIngredients.some((avoid) =>
    product.ingredients.some((ingredient) => ingredient.name.includes(avoid)),
  )
    ? 16
    : 0;
  // 头屑信号很低时，不优先推功效型去屑产品，避免过度护理
  const overCarePenalty =
    product.tags.includes("anti_dandruff") && flakeScore < 40 && targetProfile.id !== "anti_dandruff" ? 10 : 0;

  const budget = answers.budget;
  const budgetBonus =
    budget === "value"
      ? product.price <= 80
        ? 8
        : product.price > 120
          ? -10
          : 0
      : budget === "mid"
        ? product.price >= 70 && product.price <= 129
          ? 8
          : 0
        : budget === "premium"
          ? product.price >= 100 && product.price <= 200
            ? 8
            : 0
          : 0;

  return clamp(
    56 + tagScore + ingredientScore - cautionPenalty - avoidPenalty + budgetBonus - overCarePenalty,
    42,
    98,
  );
};

/** 为指定答案计算全部商品的匹配度并排序（第一名即首选） */
export const rankProducts = (answers: DiagnosisAnswers = defaultAnswers): Recommendation[] => {
  const scores = getProfileScores(answers);
  const issues = buildIssues(answers);
  const flakeScore = issues.find((issue) => issue.key === "flake")?.score ?? 0;
  const rankedProfiles = [...profileOrder].sort((a, b) => scores[b] - scores[a]);
  const targetProfile = hairProfiles[rankedProfiles[0]];
  const secondaryProfile = hairProfiles[rankedProfiles[1]];
  const avoidIngredients = Array.from(
    new Set([...targetProfile.avoidIngredients, ...secondaryProfile.avoidIngredients]),
  );

  return products
    .map((product) => {
      const fitScore = scoreProduct(
        product,
        targetProfile,
        secondaryProfile,
        avoidIngredients,
        answers,
        flakeScore,
      );
      const profileMatches = product.tags.filter(
        (tag) => tag === targetProfile.id || tag === secondaryProfile.id,
      );
      const matchedIngredients = product.ingredients.filter((ingredient) =>
        [targetProfile, secondaryProfile].some((profile) =>
          profile.ingredientGoals.some(
            (goal) => ingredient.name.includes(goal) || goal.includes(ingredient.name),
          ),
        ),
      );
      const reasons = [
        profileMatches.length > 0
          ? `覆盖${profileMatches
              .map((id) => hairProfiles[id]?.shortName)
              .filter(Boolean)
              .join("、")}需求`
          : "配方负担较轻，适合作为日常轮换",
        ...matchedIngredients.slice(0, 2).map((item) => `${item.name}：${item.benefit}`),
      ];
      return { product, fitScore, reasons, matchedIngredients };
    })
    .sort(
      (a, b) =>
        b.fitScore - a.fitScore ||
        (b.product.qualityScore ?? 0) - (a.product.qualityScore ?? 0) ||
        a.product.id.localeCompare(b.product.id),
    );
};

const pad = (value: number) => String(value).padStart(2, "0");

export const dateKey = (date: Date | string | number): string => {
  const d = new Date(date);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

export const formatDateCN = (value: string | number | Date, withYear = false): string => {
  const d = new Date(value);
  const base = `${d.getMonth() + 1} 月 ${d.getDate()} 日`;
  return withYear ? `${d.getFullYear()} 年 ${base}` : base;
};

export interface AnalyzeOptions {
  createdAt?: string | number | Date;
  id?: string;
  photoQuality?: ImageQuality;
  source?: "mock" | "cloud";
  personalized?: boolean;
}

export const analyzeHair = (answers: DiagnosisAnswers, options: AnalyzeOptions = {}): AnalysisReport => {
  const createdAt = new Date(options.createdAt ?? Date.now());
  const scores = getProfileScores(answers);
  const rankedProfiles = [...profileOrder].sort((a, b) => scores[b] - scores[a]);
  const profile = hairProfiles[rankedProfiles[0]];
  const secondaryProfile = hairProfiles[rankedProfiles[1]];
  const issues = buildIssues(answers);
  const averageConcern = issues.reduce((total, issue) => total + issue.score, 0) / issues.length;
  const answered = Object.keys(answers).filter((key) => Boolean(answers[key as keyof DiagnosisAnswers])).length;
  const photoQuality = options.photoQuality ?? "questionnaire_only";
  const confidenceBase = clamp((62 + (answered / diagnosisQuestions.length) * 30) * (photoQuality === "questionnaire_only" ? 0.95 : 1), 60, 96);
  const score = clamp(100 - averageConcern * 0.6, 56, 95);
  const recommendations = rankProducts(answers).slice(0, 3);
  const topIssue = [...issues].sort((a, b) => b.score - a.score)[0];

  const summary = `你的主要信号是“${topIssue.label}${topIssue.level}”。建议以${profile.ingredientGoals
    .slice(0, 2)
    .join("、")}为核心，先一次只调整一个变量，连续观察 7 至 14 天。`;

  return {
    id: options.id ?? `FXM-${dateKey(createdAt).replace(/-/g, "")}-${Math.floor(100 + Math.random() * 900)}`,
    createdAt: createdAt.toISOString(),
    score,
    confidence: confidenceBase,
    profile,
    secondaryProfile,
    title: `${profile.shortName} · 兼顾${secondaryProfile.shortName}`,
    summary,
    issues,
    ingredientGoals: Array.from(new Set([...profile.ingredientGoals, ...secondaryProfile.ingredientGoals])).slice(0, 5),
    avoidIngredients: Array.from(new Set([...profile.avoidIngredients, ...secondaryProfile.avoidIngredients])),
    recommendations,
    personalizationEnabled: options.personalized ?? true,
    imageQuality: photoQuality,
    disclaimer: "本报告由 AI 辅助生成，仅供日常护发参考，不构成医疗诊断或治疗建议。",
    input: { ...answers },
    source: options.source ?? "mock",
    aiMetadata: {
      isAiGenerated: photoQuality !== "questionnaire_only",
      disclosure: photoQuality !== "questionnaire_only" ? "ai_assisted" : "rule_engine_assisted",
      generationMethod: photoQuality !== "questionnaire_only" ? "vision_model" : "rule_engine",
      provider: "local-mock",
      model: "faxiaomi-hair-engine-v2.0",
      promptVersion: "questionnaire-v2.0",
      generatedAt: createdAt.toISOString(),
      confidence: confidenceBase,
      schemaVersion: "ai-disclosure-v1",
    },
  };
};

export const toReportListItem = (report: AnalysisReport): ReportListItem => {
  const primaryIssue = [...report.issues].sort((a, b) => b.score - a.score)[0];
  return {
    id: report.id,
    createdAt: report.createdAt,
    score: report.score,
    confidence: report.confidence,
    profileId: report.profile.id,
    profileName: report.profile.shortName,
    secondaryName: report.secondaryProfile.shortName,
    primaryIssue: primaryIssue.label,
    primaryIssueScore: primaryIssue.score,
    primaryIssueLevel: primaryIssue.level,
  };
};
