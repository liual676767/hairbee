import { request } from './http'
import { AUTH_MODE, foundationAuthApi } from './foundationAuth'
import type {
  AuthPayload,
  CalendarPayload,
  CheckinResult,
  CheckinTodayPayload,
  ComparePayload,
  ConsentsPayload,
  CouponsPayload,
  DataSummaryPayload,
  Favorite,
  FeedbackPayload,
  Integrations,
  InvitePayload,
  MembershipPayload,
  NotificationsPayload,
  Overview,
  PlanDetail,
  PlansPayload,
  PointsPayload,
  ReportDetail,
  ReportSummary,
  RewardClaimResult,
  RewardsPayload,
  TrendPayload,
  UserCoupon,
  UserPublic,
} from '../types'

interface ListResult<T> {
  items: T[]
  total: number
}

interface MessageResult {
  message: string
}

/**
 * 第五阶段原始认证实现（独立模式，默认）。
 * 统一模式下（`VITE_AUTH_MODE=foundation`）改用第一阶段权威认证，见 `foundationAuth.ts`。
 */
const userCenterAuthApi = {
  register(payload: { username: string; password: string; nickname: string; invite_code: string; agreed: boolean }) {
    return request<AuthPayload>('/auth/register', { method: 'POST', body: payload, auth: false })
  },
  login(payload: { username: string; password: string }) {
    return request<AuthPayload>('/auth/login', { method: 'POST', body: payload, auth: false })
  },
  logout() {
    return request<MessageResult>('/auth/logout', { method: 'POST' })
  },
  me() {
    return request<{ user: UserPublic }>('/auth/me')
  },
}

export const authApi = AUTH_MODE === 'foundation' ? foundationAuthApi : userCenterAuthApi

export const ucApi = {
  overview() {
    return request<Overview>('/user-center/overview')
  },
  profile() {
    return request<{ user: UserPublic }>('/user-center/profile')
  },
  updateProfile(payload: Record<string, unknown>) {
    return request<{ message: string; user: UserPublic }>('/user-center/profile', { method: 'PATCH', body: payload })
  },
  sendPhoneCode(phone: string) {
    return request<{
      message: string
      phone_masked: string
      expires_in: number
      resend_after: number
      configured: boolean
      provider: string
      mode: string
      dev_code: string | null
    }>('/user-center/phone/send-code', { method: 'POST', body: { phone } })
  },
  bindPhone(phone: string, code: string) {
    return request<{ message: string; user: UserPublic }>('/user-center/phone/bind', {
      method: 'POST',
      body: { phone, code },
    })
  },
  favorites(itemType?: string) {
    const query = itemType ? `?item_type=${encodeURIComponent(itemType)}` : ''
    return request<ListResult<Favorite>>(`/user-center/favorites${query}`)
  },
  addFavorite(payload: { item_type: string; item_id: string; title: string; subtitle: string }) {
    return request<{ message: string; favorite: Favorite }>('/user-center/favorites', { method: 'POST', body: payload })
  },
  deleteFavorite(id: string) {
    return request<MessageResult>(`/user-center/favorites/${encodeURIComponent(id)}`, { method: 'DELETE' })
  },
  reports() {
    return request<ListResult<ReportSummary>>('/user-center/reports')
  },
  report(id: string) {
    return request<{ report: ReportDetail }>(`/user-center/reports/${encodeURIComponent(id)}`)
  },
  compareReports(baseId?: string, targetId?: string) {
    const params = new URLSearchParams()
    if (baseId) params.set('base_id', baseId)
    if (targetId) params.set('target_id', targetId)
    const query = params.toString()
    return request<ComparePayload>(`/user-center/reports/compare${query ? `?${query}` : ''}`)
  },
  trends(metric: string) {
    return request<TrendPayload>(`/user-center/hair-trends?metric=${encodeURIComponent(metric)}`)
  },
  points() {
    return request<PointsPayload>('/user-center/points')
  },
  coupons() {
    return request<CouponsPayload>('/user-center/coupons')
  },
  claimCoupon(templateId: string) {
    return request<{ message: string; coupon: UserCoupon }>(
      `/user-center/coupons/${encodeURIComponent(templateId)}/claim`,
      { method: 'POST' },
    )
  },
  plans() {
    return request<PlansPayload>('/user-center/plans')
  },
  plan(id: string) {
    return request<{ plan: PlanDetail }>(`/user-center/plans/${encodeURIComponent(id)}`)
  },
  createPlan(payload: { title: string; goal: string }) {
    return request<{ message: string; plan: PlanDetail }>('/user-center/plans', { method: 'POST', body: payload })
  },
  checkinToday() {
    return request<CheckinTodayPayload>('/user-center/checkins/today')
  },
  createCheckin(note: string) {
    return request<CheckinResult>('/user-center/checkins', { method: 'POST', body: { note } })
  },
  calendar(year: number, month: number) {
    return request<CalendarPayload>(`/user-center/checkins/calendar?year=${year}&month=${month}`)
  },
  rewards() {
    return request<RewardsPayload>('/user-center/checkins/rewards')
  },
  claimReward(milestone: number) {
    return request<RewardClaimResult>('/user-center/checkins/rewards/claim', {
      method: 'POST',
      body: { milestone },
    })
  },
  membership() {
    return request<MembershipPayload>('/user-center/membership')
  },
  subscribeMembership(planCode: string) {
    return request<{ message: string }>('/user-center/membership/subscribe', {
      method: 'POST',
      body: { plan_code: planCode },
    })
  },
  invites() {
    return request<InvitePayload>('/user-center/invites')
  },
  claimInviteReward() {
    return request<{ message: string }>('/user-center/invites/claim', { method: 'POST' })
  },
  notifications(filter: 'all' | 'unread' = 'all') {
    return request<NotificationsPayload>(`/user-center/notifications?filter=${filter}`)
  },
  readNotification(id: string) {
    return request<{
      message: string
      notification: { id: string; is_read: boolean; read_at: string | null }
      unread_count: number
    }>(`/user-center/notifications/${encodeURIComponent(id)}/read`, { method: 'POST' })
  },
  readAllNotifications() {
    return request<{ message: string; updated: number; unread_count: number }>(
      '/user-center/notifications/read-all',
      { method: 'POST' },
    )
  },
  feedback() {
    return request<FeedbackPayload>('/user-center/feedback')
  },
  createFeedback(payload: { category: string; content: string; contact: string }) {
    return request<{ message: string; feedback: { id: string } }>('/user-center/feedback', {
      method: 'POST',
      body: payload,
    })
  },
  consents() {
    return request<ConsentsPayload>('/user-center/privacy/consents')
  },
  updateConsent(type: string, granted: boolean) {
    return request<{ message: string; summary: ConsentsPayload }>(
      `/user-center/privacy/consents/${encodeURIComponent(type)}`,
      { method: 'PUT', body: { granted } },
    )
  },
  dataSummary() {
    return request<DataSummaryPayload>('/user-center/privacy/data-summary')
  },
  deleteData(scopes: string[]) {
    return request<{
      message: string
      request_id: string
      scopes: string[]
      deleted_counts: Record<string, number>
      completed_at: string
    }>('/user-center/privacy/data-deletion', { method: 'POST', body: { scopes } })
  },
  deleteAccount(password: string, confirmation: string) {
    return request<{
      message: string
      request_id: string
      deleted_counts: Record<string, number>
      completed_at: string
    }>('/user-center/account/delete', { method: 'POST', body: { password, confirmation } })
  },
  integrations() {
    return request<{ integrations: Integrations }>('/user-center/integrations/status')
  },
  bindWechat() {
    return request<{ message: string }>('/user-center/integrations/wechat/bind', { method: 'POST' })
  },
}
