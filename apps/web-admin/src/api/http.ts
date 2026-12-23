import axios, { AxiosError } from 'axios'

export const TOKEN_KEY = 'hairbee_web_admin_token'

export const http = axios.create({
  baseURL: '/api/v1',
  timeout: 120000
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

export function errorMessage(err: unknown, fallback = '请求失败，请稍后重试'): string {
  const e = err as AxiosError<any>
  const data = e?.response?.data
  return (
    data?.error?.message ||
    data?.detail?.message ||
    data?.message ||
    (e?.message === 'Network Error' ? '无法连接后端服务，请确认 API 已启动' : e?.message) ||
    fallback
  )
}

http.interceptors.response.use(
  (res) => res,
  (err: AxiosError) => {
    if (err.response?.status === 401) {
      localStorage.removeItem(TOKEN_KEY)
      if (!window.location.hash.includes('/login')) {
        const redirect = encodeURIComponent(window.location.hash.replace(/^#/, '') || '/overview')
        window.location.hash = `/login?redirect=${redirect}`
      }
    }
    const wrapped = Object.assign(new Error(errorMessage(err)), {
      status: err.response?.status,
      payload: err.response?.data,
      cause: err
    })
    return Promise.reject(wrapped)
  }
)
