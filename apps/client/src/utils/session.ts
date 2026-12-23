/** 根据当前运行模式准备会话：演示模式自动登录隔离演示账号并加载演示快照；正式模式清理演示凭证 */
import { useAppStore } from '@/stores/app'
import { useUserStore } from '@/stores/user'

export async function ensureSessionForMode(): Promise<void> {
  const app = useAppStore()
  const user = useUserStore()
  if (app.isDemoMode) {
    if (!user.isLoggedIn || !user.isDemoAccount) {
      try {
        await user.loginDemo()
      } catch (e) {
        return
      }
    }
    try {
      await app.loadDemoOverview()
    } catch (e) {
      // 错误信息保存在 appStore.demoError，由页面展示重试入口
    }
  } else if (user.isDemoAccount) {
    user.resetAuth()
  }
}

export function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}
