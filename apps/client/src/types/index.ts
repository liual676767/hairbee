/** 客户端类型定义（与 packages/shared-types/src/index.ts、后端 Pydantic Schema 对齐） */
export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T | null
  request_id: string | null
  detail?: unknown
}

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  refresh_expires_in: number
}

export interface AuthUser {
  id: string
  user_no: string
  nickname: string
  email: string | null
  phone: string | null
  avatar_url: string | null
  status: string
  is_demo: boolean
  membership_level: string
  last_login_at: string | null
  created_at: string
}

export interface AuthResult {
  token: TokenPair
  user: AuthUser
  is_demo: boolean
}

export interface UserProfile {
  gender: string | null
  birth_year: number | null
  city: string | null
  bio: string | null
}

export interface UserPreference {
  fragrance_preference: string | null
  fragrance_free: boolean
  brand_preferences: string[]
  excluded_brands: string[]
  excluded_ingredients: string[]
  budget_min: number | null
  budget_max: number | null
  other_needs: string | null
  updated_at?: string | null
}

export interface MeData {
  user: AuthUser
  profile: UserProfile | null
  preference: UserPreference | null
}

export interface UserConsent {
  id: string
  consent_type: string
  version: string
  granted: boolean
  granted_at: string | null
  revoked_at: string | null
  source: string
  created_at: string
}

export interface MetaConfig {
  app_name: string
  version: string
  app_env: string
  mode: 'demo' | 'production'
  timezone: string
  features: {
    demo_mode: boolean
    wechat_login: boolean
    ai_analysis: boolean
    knowledge_base: boolean
    recommendation: boolean
    care_plan: boolean
    membership_payment: boolean
  }
}

export interface DemoRecommendation {
  rank: number
  brand: string
  name: string
  spec: string
  price_cents: number
  price_per_100ml_cents: number
  match_score: number
  match_label: string
  reason: string
  match_basis: string[]
  cautions: string
  demo: boolean
}

export interface DemoFeature {
  key: string
  label: string
  score: number | null
  note: string
}

export interface DemoReport {
  report_no: string
  title: string
  generated_at: string
  analysis_mode: string
  image_count: number
  questionnaire_version: string
  version: string
  ai_generated_label: string
  core_summary: string
  tags: string[]
  features: DemoFeature[]
  evidence: {
    questionnaire: string[]
    image: string[]
    knowledge: string[]
    unknown: string[]
  }
  care_advice: {
    cleansing: string
    conditioner: string
    ends_care: string
    daily_habits: string
    avoid: string
  }
  ingredient_focus: { name: string; reason: string }[]
  next_actions: string[]
  disclaimer: string
}

export interface DemoCarePlan {
  plan_id: string
  title: string
  subtitle: string
  current_day: number
  total_days: number
  streak_days: number
  completed_days: number
  progress_percent: number
  today_task: { title: string; description: string; points_reward: number }
  today_checked_in: boolean
  stages: { name: string; range: string; goal: string; done: boolean }[]
  points_balance: number
  stage_rewards: string
}

export interface DemoOverview {
  is_demo: boolean
  data_label: string
  notice: string
  demonstration_only: boolean
  profile: {
    scalp_tendency: string
    hair_feature: string
    main_needs: string[]
    summary: string
    last_detected_at: string
    tags: string[]
  }
  report: DemoReport
  recommendations: DemoRecommendation[]
  care_plan: DemoCarePlan
  stats: { reports: number; favorites: number; coupons: number; points: number; invitations: number }
}

export type TabKey = 'home' | 'recommend' | 'detect' | 'report' | 'mine'

export interface DetectImage {
  path: string
  size?: number
  source: 'camera' | 'album'
  addedAt: number
}

export interface QuestionnaireAnswers {
  oil_time?: string
  scalp_state?: string
  hair_state?: string
  dandruff?: string
  dye_history?: string
  wash_frequency?: string
  pain_points: string[]
  budget?: string
  excluded_ingredients?: string
  fragrance?: string
  other_needs?: string
}
