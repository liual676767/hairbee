/** 错误提示与业务错误码映射 */
import { ApiError } from './request'

export function describeError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.kind === 'network') return '网络连接不可用，请检查网络或确认后端服务已启动后重试'
    if (err.kind === 'timeout') return '请求超时，请稍后重试'
    if (err.code === 42900) return '操作过于频繁，请稍后再试'
    if (err.code === 40101 || err.code === 40102) return '登录已过期，请重新登录'
    if (err.code === 40310) return '演示模式未开启，请切换至正式模式登录'
    if (err.code === 50310) return err.message
    if (err.statusCode === 0) return err.message || '网络异常，请稍后重试'
    return err.message || '操作失败，请稍后重试'
  }
  if (err instanceof Error) return err.message
  return '操作失败，请稍后重试'
}

export function showError(err: unknown): void {
  uni.showToast({ title: describeError(err), icon: 'none', duration: 2400 })
}
