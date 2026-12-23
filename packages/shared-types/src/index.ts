/**
 * 发小蜜 HairBee 共享类型契约（第一阶段）
 * 与 services/api/app/schemas/*.py 字段保持一致；后续阶段在此扩展检测/报告/商品等类型。
 */

export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T | null
  request_id: string | null
  detail?: unknown
}

export interface PageData<T> {
  items: T[]
  page: number
  page_size: number
  total: number
  has_more: boolean
}

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  refresh_expires_in: number
}

export type UserStatus = 'active' | 'disabled' | 'deleted'
export type MembershipLevel = 'normal' | 'honey_member' | 'annual_member'

export interface AuthUser {
  id: string
  user_no: string
  nickname: string
  email: string | null
  phone: string | null
  avatar_url: string | null
  status: UserStatus
  is_demo: boolean
  membership_level: MembershipLevel | string
  last_login_at: string | null
  created_at: string
}

export interface AuthResult {
  token: TokenPair
  user: AuthUser
  is_demo: boolean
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

export type ConsentType =
  | 'privacy_policy'
  | 'terms_of_service'
  | 'photo_processing'
  | 'photo_retention'
  | 'data_sharing'
  | 'marketing'
  | 'personalized_recommendation'

export interface UserConsent {
  id: string
  consent_type: ConsentType | string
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

export interface AdminInfo {
  id: string
  username: string
  email: string
  display_name: string
  role_code: string
  role_name: string
  permissions: string[]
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
  report: Record<string, any>
  recommendations: DemoRecommendation[]
  care_plan: Record<string, any>
  stats: Record<string, number>
}

/** 业务错误码（与 app/core/exceptions.py 对齐） */
export const ERROR_CODES = {
  VALIDATION: 42200,
  UNAUTHORIZED: 40100,
  TOKEN_EXPIRED: 40101,
  TOKEN_INVALID: 40102,
  FORBIDDEN: 40300,
  DEMO_ONLY: 40310,
  ACCOUNT_DISABLED: 40320,
  NOT_FOUND: 40400,
  CONFLICT: 40900,
  RATE_LIMITED: 42900,
  INTERNAL: 50000,
  SERVICE_UNAVAILABLE: 50300,
  PROVIDER_NOT_CONFIGURED: 50310
} as const
