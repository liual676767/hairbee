import type {
  AnalysisReport,
  IssueScore,
  QuestionId,
  HairProfileId,
} from "@/types";
import { diagnosisQuestions } from "@/data/questionnaire";
import { getStoredUser } from "@/services/session";
import { api } from "@/services";

export const local = api.mode === "mock";
export function fixture(id: string) {
  return local && !/^FXM-\d{8}-\d{3}$/.test(id);
}
export const date = (t: string) =>
  Number.isFinite(Date.parse(t))
    ? new Date(t).toLocaleString("zh-CN", { hour12: false })
    : "时间未知";
export function answer(r: AnalysisReport, id: QuestionId) {
  return diagnosisQuestions
    .find((q) => q.id === id)
    ?.options.find((o) => o.value === r.input?.[id])?.label;
}
export function source(r: AnalysisReport) {
  return (
    (r.source === "cloud" && getStoredUser()?.isDemo ? "演示账户 · " : "") +
    (r.source === "cloud"
      ? r.aiMetadata?.generationMethod === "vision_model"
        ? "云端 · AI 辅助建议"
        : "云端 · 规则推导"
      : "演示模式 · 问卷规则推导")
  );
}
const dimensions: Record<
  IssueScore["key"],
  [string, string[], QuestionId, string, string, string, string, HairProfileId]
> = {
  oil: [
    "出油倾向",
    ["平衡", "轻度", "中度", "偏重"],
    "scalpOil",
    "洗后明显出油",
    "洗头间隔、运动出汗",
    "记录发根开始贴头皮的时间",
    "清洁集中在发根，发尾轻轻带过",
    "oil_control",
  ],
  damage: [
    "修护需求",
    ["健康", "轻度", "中度", "偏重"],
    "treatment",
    "过去一年染烫",
    "染烫次数、吹风温度",
    "观察湿发梳理时是否容易打结",
    "把护发素用在发中和发尾，减少拉扯",
    "repair_damaged",
  ],
  density: [
    "蓬松需求",
    ["饱满", "轻微", "中度", "明显"],
    "washFrequency",
    "洗发频率",
    "发根油感、造型品用量",
    "比较自然吹干后的发根支撑感",
    "选择轻盈质地，减少发根处的厚重叠涂",
    "volume_balance",
  ],
  sensitivity: [
    "舒缓需求",
    ["稳定", "轻微", "中度", "明显"],
    "comfort",
    "头皮感受",
    "水温、清洁力度",
    "留意洗后是否出现紧绷感",
    "用指腹轻柔清洗，避免用力抓挠",
    "sensitive_care",
  ],
  flake: [
    "头屑困扰",
    ["少", "偶发", "常见", "明显"],
    "dandruff",
    "可见头屑",
    "换季、洗护习惯变化",
    "记录出现频率和洗后的感受",
    "仔细冲净发根，再观察肩部落屑情况",
    "anti_dandruff",
  ],
};
export function signals(r: AnalysisReport) {
  return Object.entries(dimensions).map(
    ([key, [name, levels, q, question, factors, focus, care, tag]]) => {
      const issue = r.issues.find((i) => i.key === key);
      const rank =
        issue && (r.source !== "cloud" || r.personalizationEnabled)
          ? levels.indexOf(issue.level)
          : -1;
      const level =
        rank < 0
          ? "暂无法判断"
          : rank === 0 && key === "damage"
            ? "较低"
            : levels[rank];
      const raw = answer(r, q);
      return {
        priority: issue?.score ?? -1,
        key,
        name,
        rank,
        level,
        factors,
        focus,
        care,
        tag,
        question,
        raw,
      };
    },
  );
}
export function lead(r: AnalysisReport) {
  return signals(r).sort(
    (a, b) => b.rank - a.rank || b.priority - a.priority,
  )[0];
}
export const known = (r: AnalysisReport) =>
  r.source === "mock" || r.personalizationEnabled;
export const steps = [
  "用温水充分打湿发根，洗发水在掌心揉开。",
  "用指腹分区清洗头皮，仔细冲净耳后和后颈。",
  "护发素从发中抹至发尾，按产品说明冲净。",
  "用毛巾按压吸水，移动吹风机吹干发根。",
];
export const still = (navigator.hardwareConcurrency || 8) <= 4;
