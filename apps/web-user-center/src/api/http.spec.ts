import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, getStoredToken, request, setStoredToken, setUnauthorizedHandler } from './http'

describe('http API client', () => {
  beforeEach(() => {
    localStorage.clear()
    setUnauthorizedHandler(() => {})
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    setUnauthorizedHandler(() => {})
  })

  it('在请求头中携带 Bearer Token 并返回解析后的 JSON', async () => {
    setStoredToken('my-token')
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ user: { nickname: '小蜜' } }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const data = await request<{ user: { nickname: string } }>('/user-center/profile')
    expect(data.user.nickname).toBe('小蜜')
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/v1/user-center/profile')
    expect((init.headers as Record<string, string>).Authorization).toBe('Bearer my-token')
  })

  it('401 时清空本地 Token 并触发未授权处理回调', async () => {
    setStoredToken('expired-token')
    const onUnauthorized = vi.fn()
    setUnauthorizedHandler(onUnauthorized)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ error: { code: 'TOKEN_EXPIRED', message: '登录已过期，请重新登录', details: {} } }),
          { status: 401, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    )

    await expect(request('/user-center/overview')).rejects.toMatchObject({
      name: 'ApiError',
      code: 'TOKEN_EXPIRED',
      status: 401,
    })
    expect(getStoredToken()).toBe('')
    expect(onUnauthorized).toHaveBeenCalledTimes(1)
  })

  it('503 未配置响应保留 code 与 details，不触发退出登录', async () => {
    setStoredToken('valid-token')
    const onUnauthorized = vi.fn()
    setUnauthorizedHandler(onUnauthorized)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: 'PAYMENT_NOT_CONFIGURED',
              message: '支付服务尚未接入',
              details: { configured: false, status: 'unconfigured' },
            },
          }),
          { status: 503, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    )

    try {
      await request('/user-center/membership/subscribe', { method: 'POST', body: { plan_code: 'plus' } })
      throw new Error('expected ApiError')
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError)
      const apiError = error as ApiError
      expect(apiError.code).toBe('PAYMENT_NOT_CONFIGURED')
      expect(apiError.status).toBe(503)
      expect(apiError.details.configured).toBe(false)
    }
    expect(onUnauthorized).not.toHaveBeenCalled()
    expect(getStoredToken()).toBe('valid-token')
  })

  it('登录接口 401 不误触发已有会话的退出处理', async () => {
    const onUnauthorized = vi.fn()
    setUnauthorizedHandler(onUnauthorized)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: 'INVALID_CREDENTIALS', message: '用户名或密码不正确' } }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    )
    await expect(request('/auth/login', { method: 'POST', auth: false, body: {} })).rejects.toBeInstanceOf(ApiError)
    expect(onUnauthorized).not.toHaveBeenCalled()
  })
})
