import { expect, test, type Page } from '@playwright/test'

/**
 * 第六阶段集成：统一模式浏览器 E2E。
 *
 * 覆盖链路：第一阶段权威认证（/api/v1/auth/register|login）
 *   → 桥接开通个人中心档案（uc_users / 积分 / 新客券 / 欢迎通知）
 *   → 第五阶段前端（22 页，VITE_AUTH_MODE=foundation，base=/user-center/）
 *
 * 运行方式（推荐）：services/api/scripts/integration_ui_e2e.py
 * 直接运行需先自行启动统一入口，并设置 HAIRBEE_UNIFIED_BASE_URL。
 */

const APP = process.env.HAIRBEE_UNIFIED_APP_PATH || '/user-center/'
const PWD = 'Hairbee@2026'
const STAMP = Date.now().toString(36)
const ACCOUNT = `uni.${STAMP}@example.com`
const NICK = '统一模式蜜友'

test.describe.configure({ mode: 'serial' })

function watchErrors(page: Page): string[] {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
  page.on('console', (message) => {
    if (message.type() === 'error') {
      const text = message.text()
      if (!text.includes('Failed to load resource') && !text.includes('status of 4')) errors.push(`console: ${text}`)
    }
  })
  return errors
}

test('U1 统一模式：受保护路由重定向、账号规则、邮箱注册与桥接开通个人中心', async ({ page }) => {
  const errors = watchErrors(page)

  // 未登录访问受保护路由 → 重定向到登录页（保留 redirect）
  await page.goto(`${APP}reports`)
  await expect(page).toHaveURL(/\/user-center\/login\?redirect=\/reports/)
  await expect(page.getByTestId('login-submit')).toBeVisible()

  // 统一模式下不展示第五阶段演示账号与邀请码（第一阶段账号体系无这两项）
  await expect(page.getByTestId('fill-demo')).toHaveCount(0)

  await page.getByTestId('tab-register').click()
  await expect(page.getByTestId('register-invite')).toHaveCount(0)

  // 账号规则：统一模式只接受邮箱或手机号（第一阶段 classify_account 约束）
  await page.getByTestId('register-username').fill('bad_name')
  await page.getByTestId('register-nickname').fill(NICK)
  await page.getByTestId('register-password').fill(PWD)
  await page.getByTestId('register-submit').click()
  await expect(page.getByTestId('auth-error')).toContainText('请输入邮箱或手机号')

  // 未勾选协议
  await page.getByTestId('register-username').fill(ACCOUNT)
  await page.getByTestId('register-submit').click()
  await expect(page.getByTestId('auth-error')).toContainText('请先阅读并同意')

  // 正确注册（第一阶段 /api/v1/auth/register）→ 桥接开通个人中心 → 回到 redirect 页面
  await page.getByTestId('register-agree').check()
  await page.getByTestId('register-submit').click()
  await expect(page).toHaveURL(/\/user-center\/reports$/)
  await expect(page.locator('.page-header h1')).toHaveText('我的报告')

  // 首页数据来自 /api/v1/user-center/overview（桥接开通：100 蜜豆 + 1 张新客券 + 1 条欢迎通知）
  await page.goto(APP)
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
  await expect(page.getByTestId('home-nickname')).toContainText(NICK)
  await expect(page.getByTestId('stat-favorites-num')).toHaveText('0')
  await expect(page.getByTestId('stat-reports-num')).toHaveText('0')
  await expect(page.getByTestId('stat-points-num')).toHaveText('100')
  await expect(page.getByTestId('stat-coupons-num')).toHaveText('1')
  await expect(page.getByTestId('bell-badge')).toHaveText('1')
  await expect(page.locator('.member-strip')).toContainText('免费用户')

  // 令牌：第一阶段 access token 存在第五阶段既有键中
  const token = await page.evaluate(() => localStorage.getItem('hairbee_uc_token'))
  expect(Boolean(token)).toBe(true)
  expect(errors).toEqual([])
})

test('U2 统一模式：错误密码提示与邮箱密码重新登录', async ({ page }) => {
  const errors = watchErrors(page)

  await page.goto(`${APP}login`)
  await page.getByTestId('login-username').fill(ACCOUNT)
  await page.getByTestId('login-password').fill('WrongPass1')
  await page.getByTestId('login-submit').click()
  // 第一阶段登录失败文案经统一错误信封（error.message）透出
  await expect(page.getByTestId('auth-error')).toContainText('账号或密码不正确')

  await page.getByTestId('login-password').fill(PWD)
  await page.getByTestId('login-submit').click()
  await expect(page).toHaveURL(/\/user-center\/?$/)
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
  await expect(page.getByTestId('home-nickname')).toContainText(NICK)
  // 幂等：再次登录不重复发放见面礼
  await expect(page.getByTestId('stat-points-num')).toHaveText('100')
  await expect(page.getByTestId('stat-coupons-num')).toHaveText('1')
  expect(errors).toEqual([])
})

test('U3 统一模式：清除令牌后受保护路由重新拦截', async ({ page }) => {
  await page.goto(`${APP}login`)
  await page.getByTestId('login-username').fill(ACCOUNT)
  await page.getByTestId('login-password').fill(PWD)
  await page.getByTestId('login-submit').click()
  await expect(page.getByTestId('home-plan-card')).toBeVisible()

  await page.evaluate(() => localStorage.removeItem('hairbee_uc_token'))
  await page.goto(`${APP}points`)
  await expect(page).toHaveURL(/\/user-center\/login\?redirect=\/points/)
})
