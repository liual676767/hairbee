export interface UserPublic {
  id: string
  username: string
  nickname: string
  avatar: string
  gender: string
  gender_label: string
  birthday: string | null
  hair_type: string
  hair_type_label: string
  scalp_type: string
  scalp_type_label: string
  bio: string
  phone_masked: string
  phone_bound: boolean
  phone_bound_at: string | null
  status: string
  created_at: string | null
}

export interface AuthPayload {
  access_token: string
  token_type: string
  expires_at: string
  expires_in: number
  user: UserPublic
}

export interface IntegrationStatus {
  key: string
  name: string
  configured: boolean
  status: string
  code: string
  message: string
  provider?: string
  mode?: string
}

export interface Integrations {
  wechat: IntegrationStatus
  payment: IntegrationStatus
  invite_reward: IntegrationStatus
  sms: IntegrationStatus
}

export interface OverviewStats {
  favorites: number
  reports: number
  points_balance: number
  coupons_usable: number
  unread_notifications: number
  invited_count: number
  checkin_days: number
}

export interface PlanTask {
  day_number: number
  date?: string
  title: string
  description: string
  category: string
  points: number
  done?: boolean
}

export interface PlanDay {
  day_number: number
  date: string
  title: string
  description: string
  category: string
  points: number
  state: 'done' | 'today' | 'missed' | 'upcoming' | string
  checkin_id: string | null
  note: string
}

export interface PlanDetail {
  id: string
  title: string
  goal: string
  goal_label: string
  start_date: string
  end_date: string
  duration_days: number
  status: string
  status_label: string
  completed_days: number
  progress_percent: number
  current_day: number
  today_task: PlanTask | null
  today_checked: boolean
  today_checkin_id: string | null
  days: PlanDay[]
  created_at: string | null
  completed_at: string | null
}

export interface RewardTier {
  milestone: number
  points: number
  status: 'claimed' | 'claimable' | 'locked'
  status_label: string
  claimed_at: string | null
  progress: number
  remaining: number
}

export interface RewardsPayload {
  current_streak: number
  claimed_points_total: number
  claimable_points_total: number
  tiers: RewardTier[]
  rule: string
}

export interface CheckinRecord {
  id: string
  checkin_date: string
  plan_id: string | null
  day_number: number | null
  note: string
  points_awarded: number
  is_today: boolean
  created_at: string | null
}

export interface Overview {
  server_date: string
  user: UserPublic
  stats: OverviewStats
  plan: {
    id: string
    title: string
    goal: string
    goal_label: string
    status: string
    status_label: string
    start_date: string
    end_date: string
    duration_days: number
    current_day: number
    completed_days: number
    progress_percent: number
    today_checked: boolean
    today_task: PlanTask | null
  } | null
  checkin: {
    checked_in_today: boolean
    today_checkin: CheckinRecord | null
    current_streak: number
    base_points: number
    claimable_milestones: number[]
    claimable_points_total: number
  }
  membership: {
    active: boolean
    plan_code: string
    plan_name: string
    expires_at: string | null
    days_remaining: number
  }
  rewards: {
    claimable_milestones: number[]
    claimable_points_total: number
    tiers: RewardTier[]
  }
  integrations: Integrations
}

export interface Favorite {
  id: string
  item_type: string
  item_type_label: string
  item_id: string
  title: string
  subtitle: string
  meta: Record<string, unknown>
  created_at: string | null
}

export interface MetricItem {
  key: string
  label: string
  value: number
}

export interface ReportSummary {
  id: string
  title: string
  source: string
  report_date: string
  overall_score: number
  summary: string
  metric_items: MetricItem[]
  created_at: string | null
}

export interface ReportDetail extends ReportSummary {
  metrics: Record<string, number>
  recommendations: { title: string; content: string }[]
}

export interface CompareRow {
  key: string
  label: string
  base: number
  target: number
  delta: number
  direction: 'improved' | 'declined' | 'stable'
  direction_label: string
}

export interface ComparePayload {
  base: ReportSummary
  target: ReportSummary
  days_between: number
  overall: {
    base: number
    target: number
    delta: number
    direction: string
    direction_label: string
    summary: string
  }
  metrics: CompareRow[]
  insights: string[]
}

export interface TrendPoint {
  report_id: string
  date: string
  value: number
  overall_score: number
}

export interface TrendPayload {
  metric: string
  metric_label: string
  points: TrendPoint[]
  report_count: number
  first: TrendPoint | null
  latest: TrendPoint | null
  delta: number
  change_percent: number
  average: number | null
  best: TrendPoint | null
  worst: TrendPoint | null
  direction: string
  direction_label: string
  available_metrics: { key: string; label: string }[]
}

export interface PointEntry {
  id: string
  amount: number
  balance_after: number
  entry_type: string
  title: string
  ref_type: string | null
  ref_id: string | null
  created_at: string | null
}

export interface PointsPayload {
  balance: number
  total_earned: number
  total_spent: number
  updated_at: string | null
  entries: PointEntry[]
  rules: { title: string; points: string; description: string }[]
}

export interface UserCoupon {
  id: string
  template_id: string
  template_code: string
  title: string
  description: string
  coupon_type: string
  amount_cents: number
  min_spend_cents: number
  status: string
  status_label: string
  source: string
  claimed_at: string | null
  expires_at: string | null
  used_at: string | null
}

export interface CouponTemplate {
  id: string
  code: string
  title: string
  description: string
  coupon_type: string
  amount_cents: number
  min_spend_cents: number
  valid_days: number
  stock: number
  claimed: boolean
  can_claim: boolean
  status: string
  status_label: string
}

export interface CouponsPayload {
  my_coupons: UserCoupon[]
  usable_count: number
  available_templates: CouponTemplate[]
  payment: IntegrationStatus
}

export interface MembershipPlan {
  code: string
  name: string
  tier: string
  price_cents: number
  original_price_cents: number
  duration_days: number
  benefits: string[]
  badge: string
  is_free: boolean
  is_current: boolean
}

export interface MembershipPayload {
  current: {
    active: boolean
    plan_code: string
    plan_name: string
    tier: string
    starts_at: string | null
    expires_at: string | null
    days_remaining: number
    auto_renew: boolean
    source: string | null
  }
  plans: MembershipPlan[]
  payment: IntegrationStatus
}

export interface InvitePayload {
  invite_code: string
  invite_count: number
  registered_count: number
  records: {
    id: string
    invitee_label: string
    status: string
    status_label: string
    reward_status: string
    reward_status_label: string
    reward_points: number
    created_at: string | null
  }[]
  reward: IntegrationStatus
}

export interface NotificationItem {
  id: string
  category: string
  title: string
  body: string
  link: string | null
  is_read: boolean
  read_at: string | null
  created_at: string | null
}

export interface NotificationsPayload {
  items: NotificationItem[]
  total: number
  unread_count: number
  filter: string
}

export interface FeedbackItem {
  id: string
  category: string
  category_label: string
  content: string
  contact: string
  status: string
  status_label: string
  reply: string | null
  replied_at: string | null
  created_at: string | null
}

export interface FeedbackPayload {
  items: FeedbackItem[]
  total: number
  categories: { value: string; label: string }[]
}

export interface ConsentItem {
  type: string
  title: string
  description: string
  required: boolean
  current_version: string
  version: string
  granted: boolean
  needs_reconsent: boolean
  granted_at: string | null
  revoked_at: string | null
  updated_at: string | null
}

export interface ConsentsPayload {
  items: ConsentItem[]
  granted_count: number
  required_granted: boolean
}

export interface DataSummaryItem {
  key: string
  label: string
  count: number
  description: string
}

export interface DataSummaryPayload {
  items: DataSummaryItem[]
  plans_count: number
  all_count: number
  note: string
}

export interface PlansPayload {
  today: string
  active_plan: PlanDetail | null
  history: PlanDetail[]
}

export interface CheckinTodayPayload {
  today: string
  checked_in: boolean
  checkin: CheckinRecord | null
  current_streak: number
  base_points: number
  plan: PlanDetail | null
  rewards: RewardsPayload
  claimable_milestones: number[]
}

export interface CheckinResult {
  message: string
  today: string
  checkin: CheckinRecord
  points_awarded: number
  points_balance: number
  current_streak: number
  newly_claimable_milestones: number[]
  rewards: RewardsPayload
  plan: PlanDetail | null
}

export interface CalendarDay {
  date: string
  day: number
  checked: boolean
  is_today: boolean
  is_future: boolean
  checkin_id: string | null
  plan_day: number | null
  points: number
  note: string
}

export interface CalendarPayload {
  year: number
  month: number
  today: string
  first_weekday: number
  days: CalendarDay[]
  checked_days: number
  total_points: number
}

export interface RewardClaimResult {
  message: string
  milestone: number
  points_awarded: number
  points_balance: number
  rewards: RewardsPayload
}
