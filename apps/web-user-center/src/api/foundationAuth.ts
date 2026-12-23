/**
 * 第六阶段集成：第一阶段（基座）认证适配层。
 *
 * 背景：统一入口 `app/main.py` **不挂载**第五阶段 `auth_router`（路径与第一阶段
 * `/api/v1/auth/*` 重叠，二选一后保留第一阶段权威实现）。因此第五阶段前端在
 * 「统一模式」下必须改用第一阶段认证，而「独立模式」（第五阶段原入口
 * `app/main_user_center.py` + 原有 E2E）必须保持原行为不变。
 *
 * 做法：只做**加法**——新增本文件，并在 `api/index.ts` 里按 `VITE_AUTH_MODE`
 * 选择认证实现。默认 `user_center`（保持第五阶段已验证行为与 E2E 不变）；
 * 统一模式下构建时设置 `VITE_AUTH_MODE=foundation` 即可切换。
 *
 * 契约差异（第一阶段）：
 * - 成功响应统一包一层 `{code, message, data, request_id}`；
 * - 错误响应同时带 `{code,message,data,request_id}` 与 `{error:{code,message,details}}`
 *   （见 `app/integration/envelope.py`），因此 `api/http.ts` 现有的错误解析可直接复用；
 * - 注册字段是 `account / password / nickname / consent_privacy`；
 * - 令牌在 `data.token.access_token`，另有 `refresh_token`（本适配层暂不持久化）；
 * - 没有 `/auth/me`，当前用户资料在 `GET /api/v1/users/me`（`data.user` 为 UserOut，
 *   `data.profile` 为 `{gender, birth_year, city, bio}`）。
 */
import { request, setStoredToken } from './http'
import type { AuthPayload, UserPublic } from '../types'

export const AUTH_MODE: 'foundation' | 'user_center' =
  String(import.meta.env.VITE_AUTH_MODE || '').toLowerCase() === 'foundation' ? 'foundation' : 'user_center'

interface Envelope<T> {
  code: number
  message: string
  data: T
  request_id: string | null
}

interface FoundationTokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  refresh_expires_in: number
}

interface FoundationUser {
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

interface FoundationAuthResult {
  token: FoundationTokenPair
  user: FoundationUser
  is_demo: boolean
}

interface FoundationProfile {
  gender: string | null
  birth_year: number | null
  city: string | null
  bio: string | null
}

interface FoundationMe {
  user: FoundationUser
  profile: FoundationProfile | null
  preference: Record<string, unknown> | null
}

const GENDER_LABELS: Record<string, string> = {
  male: '男',
  female: '女',
  other: '其他',
  unknown: '未设置',
}

function maskPhone(phone: string | null): string {
  if (!phone) return ''
  if (phone.length < 7) return phone
  return `${phone.slice(0, 3)}****${phone.slice(-4)}`
}

/**
 * 第一阶段 UserOut(+profile) → 第五阶段 UserPublic。
 * 第一阶段没有 `username` 概念（账号存于 `user_identities`），这里用 `user_no` 占位，
 * 并在统一文档中标注该字段语义差异；发质/头皮类型属于第五阶段个人中心扩展字段，
 * 第一阶段暂无对应列，保持空字符串，由个人中心自身的 PATCH 接口维护。
 */
function toUserPublic(user: FoundationUser, profile?: FoundationProfile | null): UserPublic {
  const gender = profile?.gender ?? ''
  return {
    id: String(user.id),
    username: user.user_no,
    nickname: user.nickname,
    avatar: user.avatar_url ?? '',
    gender,
    gender_label: gender ? GENDER_LABELS[gender] ?? gender : '',
    birthday: profile?.birth_year ? `${profile.birth_year}-01-01` : null,
    hair_type: '',
    hair_type_label: '',
    scalp_type: '',
    scalp_type_label: '',
    bio: profile?.bio ?? '',
    phone_masked: maskPhone(user.phone),
    phone_bound: Boolean(user.phone),
    phone_bound_at: null,
    status: user.status,
    created_at: user.created_at ?? null,
  }
}

function toAuthPayload(result: FoundationAuthResult, user: UserPublic | null): AuthPayload {
  const expiresIn = result.token.expires_in
  return {
    access_token: result.token.access_token,
    token_type: result.token.token_type,
    expires_at: new Date(Date.now() + expiresIn * 1000).toISOString(),
    expires_in: expiresIn,
    user: user ?? toUserPublic(result.user, null),
  }
}

/**
 * 登录/注册后取一次统一入口的兼容端点 `GET /api/v1/auth/me`
 * （`app/integration/auth_bridge.py::build_auth_me_router`，返回第五阶段 `UserPublic`），
 * 顺带触发个人中心档案的幂等开通。失败时回落到第一阶段 UserOut 的最小映射，不阻断登录。
 */
async function fetchUserPublic(accessToken: string): Promise<UserPublic | null> {
  setStoredToken(accessToken)
  try {
    const me = await request<{ user: UserPublic }>('/auth/me')
    return me.user ?? null
  } catch {
    return null
  }
}

export const foundationAuthApi = {
  async register(payload: {
    username: string
    password: string
    nickname: string
    invite_code: string
    agreed: boolean
  }): Promise<AuthPayload> {
    const response = await request<Envelope<FoundationAuthResult>>('/auth/register', {
      method: 'POST',
      auth: false,
      body: {
        account: payload.username.trim().toLowerCase(),
        password: payload.password,
        nickname: payload.nickname,
        consent_privacy: Boolean(payload.agreed),
      },
    })
    const user = await fetchUserPublic(response.data.token.access_token)
    return toAuthPayload(response.data, user)
  },

  async login(payload: { username: string; password: string }): Promise<AuthPayload> {
    const response = await request<Envelope<FoundationAuthResult>>('/auth/login', {
      method: 'POST',
      auth: false,
      body: { account: payload.username.trim().toLowerCase(), password: payload.password },
    })
    const user = await fetchUserPublic(response.data.token.access_token)
    return toAuthPayload(response.data, user)
  },

  async logout(): Promise<{ message: string }> {
    const response = await request<Envelope<{ revoked: number; all_devices: boolean }>>('/auth/logout', {
      method: 'POST',
      body: { all_devices: false },
    })
    return { message: response.message || '已退出登录' }
  },

  me(): Promise<{ user: UserPublic }> {
    return request<{ user: UserPublic }>('/auth/me')
  },
}
