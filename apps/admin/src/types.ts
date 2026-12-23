export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  refresh_expires_in: number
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

export interface AdminAuthResult {
  token: TokenPair
  admin: AdminInfo
}

export interface AdminUserItem {
  id: string
  user_no: string
  nickname: string
  account: string | null
  status: string
  is_demo: boolean
  membership_level: string
  last_login_at: string | null
  created_at: string
}

export interface AdminUserDetail extends AdminUserItem {
  email?: string | null
  phone?: string | null
  consents: Array<{
    consent_type: string
    version: string
    granted: boolean
    granted_at: string | null
    revoked_at: string | null
  }>
}

export interface PageData<T> {
  items: T[]
  page: number
  page_size: number
  total: number
  has_more: boolean
}

export interface TrendPoint {
  date: string
  new_users: number
  logins: number
}

export interface RecentUser {
  id: string
  user_no: string
  nickname: string
  account_masked: string | null
  is_demo: boolean
  created_at: string
}

export interface ModuleStatus {
  key: string
  name: string
  status: 'online' | 'phase2'
  note: string
}

export interface DashboardStats {
  total_users: number
  formal_users: number
  demo_users: number
  today_new_users: number
  today_active_users: number
  total_admins: number
  active_consents: number
  total_audit_logs: number
}

export interface DashboardOverview {
  generated_at: string
  timezone: string
  range_days: number
  stats: DashboardStats
  registration_trend: TrendPoint[]
  recent_users: RecentUser[]
  module_status: ModuleStatus[]
  system: {
    app_env: string
    version: string
    demo_mode: boolean
    server_time_beijing: string
    database: string
    pgvector_version: string | null
    redis: string
  }
}
