export interface Option {
  value: string
  label: string
  hint?: string
}

export const OPTIONS: Record<string, Option[]> = {
  age_range: [
    { value: 'under_18', label: '18 岁以下' },
    { value: '18_24', label: '18–24 岁' },
    { value: '25_34', label: '25–34 岁' },
    { value: '35_44', label: '35–44 岁' },
    { value: '45_plus', label: '45 岁及以上' },
  ],
  gender: [
    { value: 'female', label: '女' },
    { value: 'male', label: '男' },
    { value: 'other', label: '其他' },
    { value: 'prefer_not_to_say', label: '不便透露' },
  ],
  hair_type: [
    { value: 'straight_fine', label: '细软直发' },
    { value: 'straight_medium', label: '中等直发' },
    { value: 'straight_coarse', label: '粗硬直发' },
    { value: 'wavy', label: '微卷 / 波浪' },
    { value: 'curly', label: '卷发' },
    { value: 'coily', label: '小卷 / 紧密卷' },
  ],
  scalp_oiliness: [
    { value: 'very_oily', label: '很快就油（半天内）' },
    { value: 'oily', label: '容易出油（1 天内）' },
    { value: 'normal', label: '出油适中' },
    { value: 'dry', label: '偏干 / 紧绷' },
    { value: 'unsure', label: '不确定' },
  ],
  wash_frequency: [
    { value: 'daily', label: '每天洗' },
    { value: 'every_other_day', label: '隔天洗' },
    { value: 'twice_weekly', label: '每周 2 次左右' },
    { value: 'weekly_or_less', label: '每周 1 次或更少' },
  ],
  dandruff: [
    { value: 'none', label: '没有头屑' },
    { value: 'mild', label: '少量头屑' },
    { value: 'moderate', label: '中等头屑' },
    { value: 'severe', label: '严重 / 大片头屑' },
  ],
  scalp_itching: [
    { value: 'none', label: '不痒' },
    { value: 'occasional', label: '偶尔痒' },
    { value: 'frequent', label: '经常痒' },
  ],
  scalp_sensitivity: [
    { value: 'none', label: '不敏感' },
    { value: 'mild', label: '轻微敏感' },
    { value: 'high', label: '明显敏感（易刺痛 / 泛红）' },
  ],
  hair_loss: [
    { value: 'none', label: '几乎不掉发' },
    { value: 'under_50', label: '每天少于 50 根' },
    { value: '50_to_100', label: '每天约 50–100 根' },
    { value: 'over_100', label: '每天超过 100 根' },
    { value: 'unsure', label: '没数过，但感觉变多' },
  ],
  hair_loss_duration: [
    { value: 'none', label: '没有明显掉发' },
    { value: 'under_3_months', label: '3 个月以内' },
    { value: '3_to_12_months', label: '3–12 个月' },
    { value: 'over_1_year', label: '1 年以上' },
  ],
  thinning_areas: [
    { value: 'none', label: '没有明显稀疏' },
    { value: 'hairline', label: '发际线' },
    { value: 'temples', label: '额角' },
    { value: 'crown', label: '头顶' },
    { value: 'parting', label: '发缝' },
    { value: 'diffuse', label: '整体弥漫' },
  ],
  chemical_treatment: [
    { value: 'none', label: '没有烫染' },
    { value: 'dye', label: '染发' },
    { value: 'perm', label: '烫发' },
    { value: 'bleach', label: '漂发' },
    { value: 'relaxer', label: '拉直 / 柔顺' },
  ],
  warning_signs: [
    { value: 'none', label: '以上都没有' },
    { value: 'sudden_patchy_loss', label: '突发斑片状脱发' },
    { value: 'severe_itching', label: '剧烈瘙痒' },
    { value: 'pain_or_pus', label: '疼痛或脓疱' },
    { value: 'open_wounds', label: '头皮破损 / 伤口' },
  ],
  sleep_hours: [
    { value: 'under_6', label: '少于 6 小时' },
    { value: '6_to_7', label: '6–7 小时' },
    { value: '7_to_8', label: '7–8 小时' },
    { value: 'over_8', label: '8 小时以上' },
  ],
  stress_level: [
    { value: 'low', label: '较低' },
    { value: 'moderate', label: '中等' },
    { value: 'high', label: '较高' },
  ],
  diet_pattern: [
    { value: 'balanced', label: '比较均衡' },
    { value: 'high_sugar_oily', label: '高糖高油 / 常吃外卖' },
    { value: 'vegetarian', label: '素食为主' },
    { value: 'irregular', label: '三餐不规律' },
    { value: 'weight_loss', label: '正在节食减重' },
  ],
  care_goals: [
    { value: 'oil_control', label: '控油清爽' },
    { value: 'anti_dandruff', label: '减少头屑' },
    { value: 'hair_loss_care', label: '掉发管理' },
    { value: 'hairline', label: '发际线护理' },
    { value: 'volume', label: '蓬松丰盈' },
    { value: 'repair_damage', label: '修护受损' },
    { value: 'scalp_soothing', label: '舒缓头皮' },
  ],
  routine_preference: [
    { value: 'simple', label: '极简，4–5 步就够' },
    { value: 'moderate', label: '适中，5–7 步' },
    { value: 'detailed', label: '细致，6–8 步' },
  ],
  fragrance_preference: [
    { value: 'prefer_fragrance', label: '喜欢淡香' },
    { value: 'fragrance_free', label: '优先无香精' },
    { value: 'no_preference', label: '都可以' },
  ],
  special_conditions: [
    { value: 'none', label: '以上都没有' },
    { value: 'pregnancy', label: '孕期' },
    { value: 'breastfeeding', label: '哺乳期' },
    { value: 'known_allergy', label: '已知成分过敏' },
    { value: 'recent_scalp_injury', label: '近期头皮外伤' },
  ],
}

export const EXCLUSIVE_NONE_FIELDS = ['thinning_areas', 'chemical_treatment', 'warning_signs', 'special_conditions']

export const PHOTO_VIEWS: { value: string; title: string; subtitle: string; required: boolean; mark: string }[] = [
  { value: 'top', title: '头顶 / 发缝', subtitle: '正对头顶，拨开发缝，露出头皮', required: true, mark: '01' },
  { value: 'hairline', title: '前额发际线', subtitle: '平视或略微俯拍，露出额角与发际线', required: true, mark: '02' },
  { value: 'side', title: '侧面 / 整体（可选）', subtitle: '自然侧光下拍摄一侧发量与轮廓', required: false, mark: '03' },
]

export const SINGLE_FIELDS: { key: string; label: string; group: string; hint?: string }[] = [
  { key: 'age_range', label: '年龄范围', group: 'basic' },
  { key: 'gender', label: '性别', group: 'basic' },
  { key: 'hair_type', label: '发质类型', group: 'basic' },
  { key: 'scalp_oiliness', label: '头皮出油速度', group: 'basic' },
  { key: 'wash_frequency', label: '洗头频率', group: 'basic' },
  { key: 'dandruff', label: '头屑情况', group: 'basic' },
  { key: 'scalp_itching', label: '头皮瘙痒', group: 'basic' },
  { key: 'scalp_sensitivity', label: '头皮敏感度', group: 'basic' },
  { key: 'hair_loss', label: '每日掉发量（自估）', group: 'loss' },
  { key: 'hair_loss_duration', label: '掉发持续时间', group: 'loss' },
  { key: 'sleep_hours', label: '平均睡眠', group: 'life' },
  { key: 'stress_level', label: '近期压力', group: 'life' },
  { key: 'diet_pattern', label: '饮食习惯', group: 'life' },
  { key: 'routine_preference', label: '期望护理流程', group: 'goal' },
  { key: 'fragrance_preference', label: '香精偏好', group: 'goal' },
]

export interface QuestionnaireLike {
  [key: string]: string | string[]
}

export const MULTI_FIELDS: { key: string; label: string; group: string; hint?: string }[] = [
  { key: 'thinning_areas', label: '感觉稀疏的部位', group: 'loss', hint: '可多选' },
  { key: 'chemical_treatment', label: '近一年的烫染 / 造型', group: 'loss', hint: '可多选' },
  { key: 'warning_signs', label: '是否有以下情况', group: 'loss', hint: '可多选，没有请选“以上都没有”' },
  { key: 'care_goals', label: '最想改善的 1–4 个问题', group: 'goal', hint: '最多选 4 项' },
  { key: 'special_conditions', label: '特殊状况', group: 'goal', hint: '可多选，关系到成分安全' },
]

export const DEFAULT_QUESTIONNAIRE: Record<string, string | string[]> = {
  age_range: '18_24',
  gender: 'prefer_not_to_say',
  hair_type: 'straight_fine',
  scalp_oiliness: 'oily',
  wash_frequency: 'every_other_day',
  dandruff: 'mild',
  scalp_itching: 'occasional',
  scalp_sensitivity: 'mild',
  hair_loss: 'under_50',
  hair_loss_duration: 'none',
  thinning_areas: ['none'],
  chemical_treatment: ['none'],
  warning_signs: ['none'],
  sleep_hours: '6_to_7',
  stress_level: 'moderate',
  diet_pattern: 'irregular',
  care_goals: ['oil_control', 'volume'],
  routine_preference: 'moderate',
  fragrance_preference: 'fragrance_free',
  special_conditions: ['none'],
  notes: '',
}

export const HAIR_TYPE_LABELS: Record<string, string> = {
  fine_straight: '细软直发',
  medium_straight: '中等直发',
  coarse_straight: '粗硬直发',
  wavy: '微卷 / 波浪',
  curly: '卷发',
  coily: '小卷 / 紧密卷',
  mixed: '混合发质',
}

export const SCALP_TYPE_LABELS: Record<string, string> = {
  dry: '干性头皮',
  oily: '油性头皮',
  combination: '混合性头皮',
  normal: '中性头皮',
  sensitive: '敏感头皮',
}

export const DANDRUFF_LABELS: Record<string, string> = {
  none: '无明显头屑',
  mild: '少量头屑',
  moderate: '中等头屑',
  severe: '严重头屑',
}

export const RISK_LABELS: Record<string, string> = { low: '低风险', moderate: '需关注', high: '高风险' }
export const QUALITY_LABELS: Record<string, string> = { good: '状态不错', fair: '一般，需养护', poor: '需要重点养护' }
export const VISIBILITY_LABELS: Record<string, string> = { clear: '清晰', partial: '部分可见', obstructed: '明显受阻' }
export const DENSITY_LABELS: Record<string, string> = {
  dense: '浓密',
  moderate: '中等',
  sparse: '偏稀疏',
  cannot_determine: '无法判断',
}
export const TIMING_LABELS: Record<string, string> = {
  morning: '早晨',
  evening: '晚间',
  weekly: '每周',
  as_needed: '按需',
}
export const CATEGORY_LABELS: Record<string, string> = {
  cleanse: '清洁',
  condition: '护发',
  scalp_care: '头皮护理',
  treatment: '密集护理',
  protect: '防护',
  lifestyle: '生活习惯',
}
export const AGENT_LABELS: Record<string, string> = {
  OrchestratorAgent: '协同调度',
  VisionAgent: '视觉观察',
  HairProfileAgent: '发质档案',
  RecommendationAgent: '护理建议',
  ContentAgent: '养护内容',
}
export const SERVICE_LABELS: Record<string, string> = {
  text: 'DeepSeek 文本模型',
  vision: '独立视觉理解模型',
  embedding: 'Embedding 向量模型',
}

export function optionLabel(options: Option[], value: string): string {
  return options.find((item) => item.value === value)?.label ?? value
}

export function labelOf(map: Record<string, string>, value: string | null | undefined, fallback = '—'): string {
  if (!value) return fallback
  return map[value] ?? value
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}年${pad(date.getMonth() + 1)}月${pad(date.getDate())}日 ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatClock(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

export function formatMoney(cny: number): string {
  if (!cny) return '¥0.000000'
  return `¥${cny.toFixed(6)}`
}

export function formatTokens(n: number | null | undefined): string {
  if (n === null || n === undefined) return '—'
  return n.toLocaleString('zh-CN')
}
