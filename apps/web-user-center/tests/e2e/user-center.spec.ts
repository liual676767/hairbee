import { expect, test, type Page } from '@playwright/test'

const PWD = 'Hairbee@2026'
const TODAY = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Shanghai' }).format(new Date())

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

async function loginAs(page: Page, username: string, password = PWD) {
  await page.goto('/login')
  await page.getByTestId('login-username').fill(username)
  await page.getByTestId('login-password').fill(password)
  await page.getByTestId('login-submit').click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
}

async function registerAs(page: Page, username: string, nickname: string, invite = '') {
  await page.goto('/login')
  await page.getByTestId('tab-register').click()
  await page.getByTestId('register-username').fill(username)
  await page.getByTestId('register-nickname').fill(nickname)
  await page.getByTestId('register-password').fill(PWD)
  if (invite) await page.getByTestId('register-invite').fill(invite)
  await page.getByTestId('register-agree').check()
  await page.getByTestId('register-submit').click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
}

async function goHome(page: Page) {
  await page.goto('/')
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
}

async function expectModalClosed(page: Page) {
  await expect(page.locator('.modal-card')).toHaveCount(0)
}

async function closeUnconfigured(page: Page) {
  await expect(page.locator('.modal-card')).toBeVisible()
  await expect(page.getByTestId('unconfigured-box')).toContainText('未配置')
  await expect(page.getByTestId('unconfigured-box')).toContainText('configured: false')
  await page.getByRole('button', { name: '我知道了' }).click()
  await expectModalClosed(page)
}

// ============================================================
// 1. 登录 / 注册 / 协议弹窗 / 演示账号
// ============================================================
test('01 登录页：受保护路由重定向、注册校验、协议弹窗、注册新账号与实时初始数据', async ({ page }) => {
  const errors = watchErrors(page)

  await page.goto('/reports')
  await expect(page).toHaveURL(/\/login\?redirect=\/reports/)
  await expect(page.getByTestId('login-submit')).toBeVisible()

  // 协议弹窗
  await page.getByTestId('tab-register').click()
  await page.getByTestId('login-policy-btn').click()
  await expect(page.locator('.modal-card')).toContainText('隐私政策（摘要）')
  await expect(page.locator('.modal-card')).toContainText('敏感个人信息')
  await page.locator('.modal-card .modal-close').click()
  await expectModalClosed(page)
  await page.getByTestId('login-terms-btn').click()
  await expect(page.locator('.modal-card')).toContainText('用户协议（摘要）')
  await page.getByRole('button', { name: '我已阅读' }).click()
  await expectModalClosed(page)

  // 注册前端校验：未勾选协议
  await page.getByTestId('register-username').fill('e2e_user')
  await page.getByTestId('register-nickname').fill('测试蜜友')
  await page.getByTestId('register-password').fill(PWD)
  await page.getByTestId('register-submit').click()
  await expect(page.getByTestId('auth-error')).toContainText('请先阅读并同意')

  // 正确注册并自动登录
  await page.getByTestId('register-agree').check()
  await page.getByTestId('register-submit').click()
  // 注册成功后回到登录前想访问的受保护页面
  await expect(page).toHaveURL(/\/reports$/)
  await expect(page.locator('.page-header h1')).toHaveText('我的报告')
  await page.goto('/')
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
  await expect(page.getByTestId('home-nickname')).toContainText('测试蜜友')

  // 首页数字来自实时接口
  await expect(page.getByTestId('stat-favorites-num')).toHaveText('0')
  await expect(page.getByTestId('stat-reports-num')).toHaveText('0')
  await expect(page.getByTestId('stat-points-num')).toHaveText('100')
  await expect(page.getByTestId('stat-coupons-num')).toHaveText('1')
  await expect(page.getByTestId('bell-badge')).toHaveText('1')
  await expect(page.getByTestId('create-plan-btn')).toBeVisible()
  await expect(page.locator('.member-strip')).toContainText('免费用户')
  expect(await page.evaluate(() => Boolean(localStorage.getItem('hairbee_uc_token')))).toBe(true)
  expect(errors).toEqual([])
})

test('01b 登录页：演示账号一键填入、错误密码提示与正常登录', async ({ page }) => {
  await page.goto('/login')
  await page.getByTestId('login-username').fill('demo')
  await page.getByTestId('login-password').fill('WrongPass1')
  await page.getByTestId('login-submit').click()
  await expect(page.getByTestId('auth-error')).toContainText('用户名或密码不正确')
  await page.getByTestId('fill-demo').click()
  await expect(page.getByTestId('login-username')).toHaveValue('demo')
  await expect(page.getByTestId('login-password')).toHaveValue(PWD)
  await page.getByTestId('login-submit').click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
  await expect(page.getByTestId('stat-reports-num')).toHaveText('4')
})

// ============================================================
// 2. 个人中心全部入口逐项点击
// ============================================================
test('02 首页全部入口：统计卡、铃铛、头像、会员、计划、打卡、日历、奖励、菜单、集成状态', async ({ page }) => {
  const errors = watchErrors(page)
  await loginAs(page, 'e2e_user')

  // 顶部入口
  await page.getByTestId('home-bell').click()
  await expect(page).toHaveURL(/\/notifications$/)
  await goHome(page)
  await page.getByTestId('home-avatar').click()
  await expect(page).toHaveURL(/\/profile$/)
  await goHome(page)
  await page.getByTestId('home-nickname').click()
  await expect(page).toHaveURL(/\/profile$/)
  await goHome(page)
  await page.getByTestId('home-membership').click()
  await expect(page).toHaveURL(/\/membership$/)
  await goHome(page)

  // 计划与连续打卡
  await page.getByTestId('create-plan-btn').click()
  await expect(page).toHaveURL(/\/plan$/)
  await goHome(page)
  await page.getByTestId('home-calendar-btn').click()
  await expect(page).toHaveURL(/\/calendar$/)
  await goHome(page)
  await page.getByTestId('home-rewards-btn').click()
  await expect(page).toHaveURL(/\/rewards$/)
  await goHome(page)
  await page.getByTestId('home-trends-link').click()
  await expect(page).toHaveURL(/\/trends$/)
  await goHome(page)

  // 四张统计卡
  for (const [testId, path] of [
    ['stat-favorites', '/favorites'],
    ['stat-reports', '/reports'],
    ['stat-points', '/points'],
    ['stat-coupons', '/coupons'],
  ]) {
    await page.getByTestId(testId).click()
    await expect(page).toHaveURL(new RegExp(`${path}$`))
    await goHome(page)
  }

  // 全部菜单入口
  const entries: [string, string, string][] = [
    ['menu-plan', '/plan', '21 天养护计划'],
    ['menu-checkin', '/checkin', '每日打卡'],
    ['menu-calendar', '/calendar', '打卡日历'],
    ['menu-rewards', '/rewards', '连续打卡奖励'],
    ['menu-compare', '/compare', '历史报告对比'],
    ['menu-trends', '/trends', '发质趋势分析'],
    ['menu-favorites', '/favorites', '我的收藏'],
    ['menu-reports', '/reports', '我的报告'],
    ['menu-points', '/points', '蜜豆积分'],
    ['menu-coupons', '/coupons', '优惠券'],
    ['menu-membership', '/membership', '会员权益'],
    ['menu-profile', '/profile', '个人资料'],
    ['menu-phone', '/phone', '手机号绑定'],
    ['menu-invites', '/invites', '邀请记录'],
    ['menu-notifications', '/notifications', '通知提醒'],
    ['menu-feedback', '/feedback', '意见反馈'],
    ['menu-privacy', '/privacy', '隐私授权管理'],
    ['menu-data-deletion', '/data-deletion', '数据删除'],
    ['menu-account-delete', '/account-delete', '账号注销'],
  ]
  for (const [testId, path, title] of entries) {
    await page.getByTestId(testId).click()
    await expect(page).toHaveURL(new RegExp(`${path}$`))
    await expect(page.locator('.page-header h1')).toHaveText(title)
    await goHome(page)
  }

  // 外部服务状态卡与微信绑定入口：均清晰显示未配置
  for (const key of ['wechat', 'payment', 'invite_reward']) {
    await page.getByTestId(`integration-${key}`).click()
    await closeUnconfigured(page)
  }
  await page.getByTestId('menu-wechat').click()
  await expect(page.locator('.modal-card')).toContainText('微信服务未配置')
  await closeUnconfigured(page)

  // 底部导航
  for (const [key, path] of [
    ['plan', '/plan'],
    ['checkin', '/checkin'],
    ['profile', '/profile'],
    ['home', '/'],
  ]) {
    await page.getByTestId(`nav-${key}`).click()
    await expect(page).toHaveURL(new RegExp(`${path === '/' ? '\\/$' : `${path}$`}`))
  }
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
  expect(errors).toEqual([])
})

// ============================================================
// 3. 资料、手机号、反馈、通知、隐私授权、会员未配置
// ============================================================
test('03 个人资料编辑/恢复原值、手机号验证码绑定、意见反馈与通知已读', async ({ page }) => {
  const errors = watchErrors(page)
  await loginAs(page, 'e2e_user')

  // -------- 个人资料 --------
  await page.goto('/profile')
  await expect(page.locator('.page-header h1')).toHaveText('个人资料')
  await expect(page.getByTestId('profile-nickname')).toHaveValue('测试蜜友')
  await page.getByTestId('profile-nickname').fill('测试蜜友Plus')
  await page.getByTestId('profile-avatar-sun').click()
  await page.getByTestId('profile-gender-female').click()
  await page.getByTestId('profile-birthday').fill('2004-05-06')
  await page.getByTestId('profile-hair-wavy').click()
  await page.getByTestId('profile-scalp-sensitive').click()
  await page.getByTestId('profile-bio').fill('细软微卷，敏感头皮，偏爱精简配方。')
  await page.getByTestId('profile-save').click()
  await expect(page.locator('.toast-host')).toContainText('个人资料已更新')
  await expect(page.getByTestId('profile-avatar-preview')).toBeVisible()

  // 恢复原值按钮
  await page.getByTestId('profile-nickname').fill('临时昵称不要保存')
  await page.getByTestId('profile-reset').click()
  await expect(page.getByTestId('profile-nickname')).toHaveValue('测试蜜友Plus')

  // 刷新后数据持久化
  await page.reload()
  await expect(page.getByTestId('profile-nickname')).toHaveValue('测试蜜友Plus')
  await expect(page.getByTestId('profile-bio')).toHaveValue('细软微卷，敏感头皮，偏爱精简配方。')
  await expect(page.locator('.profile-preview')).toContainText('微卷发质')
  await expect(page.locator('.profile-preview')).toContainText('敏感头皮')
  await page.getByTestId('profile-phone-link').click()
  await expect(page).toHaveURL(/\/phone$/)

  // -------- 手机号绑定 --------
  await expect(page.getByTestId('phone-current')).toContainText('尚未绑定手机号')
  await page.getByTestId('phone-input').fill('12345')
  await page.getByTestId('phone-send').click()
  await expect(page.getByTestId('phone-error')).toContainText('11 位')
  await page.getByTestId('phone-input').fill('13912340001')
  await page.getByTestId('phone-send').click()
  await expect(page.getByTestId('phone-dev-code')).toBeVisible()
  const devCode = (await page.locator('.dev-code').innerText()).trim()
  expect(devCode).toMatch(/^\d{6}$/)
  await expect(page.locator('.toast-host')).toContainText('验证码已发送')
  // 错误验证码
  const wrongCode = devCode === '000000' ? '111111' : '000000'
  await page.getByTestId('phone-code').fill(wrongCode)
  await page.getByTestId('phone-bind').click()
  await expect(page.getByTestId('phone-error')).toContainText('验证码不正确')
  // 填入正确验证码并绑定
  await page.getByTestId('phone-fill-code').click()
  await expect(page.getByTestId('phone-code')).toHaveValue(devCode)
  await page.getByTestId('phone-bind').click()
  await expect(page.locator('.toast-host')).toContainText('手机号绑定成功')
  await expect(page.getByTestId('phone-current')).toContainText('139****0001')
  await expect(page.getByTestId('phone-current')).toContainText('已绑定')
  await page.reload()
  await expect(page.getByTestId('phone-current')).toContainText('139****0001')
  // 已绑定手机号可直接登录（退出后在登录页验证）
  await page.getByRole('button', { name: '返回' }).click()

  // -------- 意见反馈 --------
  await page.goto('/feedback')
  await expect(page.getByTestId('feedback-empty')).toBeVisible()
  await page.getByTestId('feedback-category-report').click()
  await page.getByTestId('feedback-content').fill('太短')
  await page.getByTestId('feedback-submit').click()
  await expect(page.getByTestId('feedback-error')).toContainText('至少需要 10 个字')
  const feedbackText = '自动化测试反馈：希望报告对比结果支持导出为长图，方便保存和分享。'
  await page.getByTestId('feedback-content').fill(feedbackText)
  await page.getByTestId('feedback-contact').fill('wechat: e2e_tester')
  await page.getByTestId('feedback-submit').click()
  await expect(page.locator('.toast-host')).toContainText('反馈已提交')
  await expect(page.locator('[data-testid^="feedback-item-"]')).toHaveCount(1)
  await expect(page.locator('[data-testid^="feedback-item-"]').first()).toContainText(feedbackText)
  await expect(page.locator('[data-testid^="feedback-item-"]').first()).toContainText('处理中')
  await page.reload()
  await expect(page.locator('[data-testid^="feedback-item-"]')).toHaveCount(1)

  // -------- 通知提醒 --------
  await page.goto('/notifications')
  await expect(page.getByTestId('notif-filter-all')).toContainText('全部')
  // 注册欢迎 + 手机号绑定成功 + 反馈提交通知 = 3 条未读
  await expect(page.getByTestId('notif-filter-unread')).toContainText('未读（3）')
  const feedbackNotice = page.locator('[data-testid^="notif-item-"]').filter({ hasText: '意见反馈已提交' })
  await expect(feedbackNotice).toHaveCount(1)
  await feedbackNotice.locator('.notif-body').click()
  await expect(page.locator('.modal-card')).toBeVisible()
  await expect(page.locator('.modal-card')).toContainText('意见反馈已提交')
  await page.locator('.modal-card .modal-close').click()
  await expectModalClosed(page)
  await expect(page.getByTestId('notif-filter-unread')).toContainText('未读（2）')
  await page.getByTestId('notif-filter-unread').click()
  await expect(page.locator('[data-testid^="notif-item-"]')).toHaveCount(2)
  await page.getByTestId('notif-read-all').click()
  await expect(page.getByTestId('notifications-empty')).toBeVisible()
  await page.getByTestId('notif-filter-all').click()
  await expect(page.locator('[data-testid^="notif-item-"]')).toHaveCount(3)
  expect(errors).toEqual([])
})

test('03b 隐私授权：可选授权实时落库、必需协议不可撤回；空报告趋势与会员支付未配置', async ({ page }) => {
  const errors = watchErrors(page)
  await loginAs(page, 'e2e_user')

  await page.goto('/privacy')
  await expect(page.getByTestId('privacy-granted-count')).toHaveText('2')
  await expect(page.getByTestId('consent-status-marketing_messages')).toHaveText('未开启')
  await page.getByTestId('consent-toggle-marketing_messages').click()
  await expect(page.getByTestId('consent-status-marketing_messages')).toHaveText('已开启')
  await expect(page.getByTestId('privacy-granted-count')).toHaveText('3')
  await expect(page.locator('.toast-host')).toContainText('已开启「营销消息推送」授权')
  await page.reload()
  await expect(page.getByTestId('consent-status-marketing_messages')).toHaveText('已开启')
  await page.getByTestId('consent-toggle-marketing_messages').click()
  await expect(page.getByTestId('consent-status-marketing_messages')).toHaveText('未开启')
  await expect(page.getByTestId('privacy-granted-count')).toHaveText('2')
  // 必需协议不可撤回：服务端 409，状态保持已开启
  await page.getByTestId('consent-toggle-privacy_policy').click()
  await expect(page.locator('.toast-host')).toContainText('不能撤回')
  await expect(page.getByTestId('consent-status-privacy_policy')).toHaveText('已开启')
  await expect(page.getByTestId('privacy-granted-count')).toHaveText('2')
  // 隐私页跳转入口
  await page.getByTestId('privacy-data-deletion-link').click()
  await expect(page).toHaveURL(/\/data-deletion$/)
  await page.goto('/privacy')
  await page.getByTestId('privacy-account-delete-link').click()
  await expect(page).toHaveURL(/\/account-delete$/)

  // 新用户无报告：我的报告 / 对比 / 趋势 / 收藏空状态与可用按钮
  await page.goto('/reports')
  await expect(page.getByTestId('reports-empty')).toBeVisible()
  await page.getByRole('button', { name: '对比' }).click()
  await expect(page).toHaveURL(/\/compare$/)
  await expect(page.getByTestId('compare-empty')).toBeVisible()
  await page.getByRole('button', { name: '查看我的报告' }).click()
  await expect(page).toHaveURL(/\/reports$/)
  await page.goto('/trends')
  await expect(page.getByTestId('trend-empty')).toBeVisible()
  await page.getByTestId('trend-metric-moisture').click()
  await expect(page.getByTestId('trend-empty')).toContainText('水润度暂无趋势数据')
  await page.getByRole('button', { name: '查看我的报告' }).click()
  await expect(page).toHaveURL(/\/reports$/)

  // 会员：免费用户 + 点击开通返回支付未配置
  await page.goto('/membership')
  await expect(page.getByTestId('membership-current')).toContainText('免费用户')
  await expect(page.getByTestId('membership-status')).toHaveText('免费版')
  await expect(page.getByTestId('plan-subscribe-free')).toBeDisabled()
  await expect(page.getByTestId('plan-subscribe-plus')).toBeEnabled()
  await page.getByTestId('plan-subscribe-plus').click()
  await expect(page.locator('.modal-card')).toContainText('支付服务未配置')
  await closeUnconfigured(page)
  await page.getByTestId('membership-payment-banner').click()
  await closeUnconfigured(page)
  await expect(page.getByTestId('membership-current')).toContainText('免费用户')
  expect(errors).toEqual([])
})

// ============================================================
// 4. 新用户：打卡 -> 计划（自动关联首日）-> 日历 -> 奖励 -> 积分 -> 收藏
// ============================================================
test('04 打卡、21 天计划、打卡日历、连续奖励、积分与收藏全流程', async ({ page }) => {
  const errors = watchErrors(page)
  await loginAs(page, 'e2e_user')

  // 先打卡再创建计划：今天的打卡自动计入计划第 1 天
  await page.goto('/checkin')
  await expect(page.getByTestId('checkin-streak')).toHaveText('0')
  await expect(page.getByTestId('checkin-status')).toContainText('今日待打卡')
  await page.getByTestId('checkin-note').fill('自动化测试：今天用指腹按摩头皮 1 分钟。')
  await page.getByTestId('checkin-submit').click()
  await expect(page.getByTestId('checkin-status')).toContainText('今日已打卡')
  await expect(page.getByTestId('checkin-streak')).toHaveText('1')
  await expect(page.getByTestId('checkin-done-card')).toBeVisible()
  await expect(page.getByTestId('checkin-done-card')).toContainText('蜜豆 +5')
  await expect(page.getByTestId('checkin-submit')).toHaveCount(0)
  await expect(page.getByTestId('checkin-reward-hint')).toContainText('还差 2 天')
  await page.reload()
  await expect(page.getByTestId('checkin-status')).toContainText('今日已打卡')
  await expect(page.getByTestId('checkin-streak')).toHaveText('1')

  // 创建 21 天计划
  await page.goto('/plan')
  await expect(page.locator('.page-header h1')).toHaveText('21 天养护计划')
  await page.getByTestId('plan-goal-anti_dandruff').click()
  await expect(page.getByTestId('plan-title-input')).toHaveValue('21 天去屑舒缓计划')
  await page.getByTestId('plan-title-input').fill('E2E 舒缓 21 天')
  await page.getByTestId('plan-create-submit').click()
  await expect(page.getByTestId('plan-hero')).toBeVisible()
  await expect(page.getByTestId('plan-hero')).toContainText('E2E 舒缓 21 天')
  await expect(page.getByTestId('plan-hero')).toContainText('去屑舒缓')
  await expect(page.getByTestId('plan-current-day')).toHaveText('1')
  await expect(page.locator('[data-testid^="plan-day-"]')).toHaveCount(21)
  await expect(page.getByTestId('plan-day-1')).toHaveClass(/done/)
  await expect(page.getByTestId('plan-today-card')).toContainText('今日已打卡')
  await page.getByTestId('plan-refresh-btn').click()
  await expect(page.getByTestId('plan-hero')).toBeVisible()

  // 点击天数查看详情
  await page.getByTestId('plan-day-1').click()
  await expect(page.locator('.modal-card')).toContainText('第 1 天 · 温和清洁第一天')
  await expect(page.locator('.modal-card')).toContainText('自动化测试：今天用指腹按摩头皮 1 分钟。')
  await page.getByRole('button', { name: '知道了' }).click()
  await expectModalClosed(page)
  await page.getByTestId('plan-day-2').click()
  await expect(page.locator('.modal-card')).toContainText('第 2 天 · 指腹按摩头皮')
  await expect(page.locator('.modal-card')).toContainText('待开始')
  await page.getByRole('button', { name: '知道了' }).click()
  await expectModalClosed(page)

  // 计划页去打卡（已打卡状态仍可进入打卡页）
  await page.getByTestId('plan-today-btn').click()
  await expect(page).toHaveURL(/\/checkin$/)
  await expect(page.getByTestId('checkin-status')).toContainText('今日已打卡')
  await page.goto('/plan')
  await page.getByTestId('plan-calendar-btn').click()
  await expect(page).toHaveURL(/\/calendar$/)

  // 打卡日历
  const calTitle = page.getByTestId('calendar-month-label')
  await expect(calTitle).toBeVisible()
  const originalMonth = (await calTitle.innerText()).trim()
  const todayCell = page.getByTestId(`calendar-day-${TODAY}`)
  await expect(todayCell).toHaveClass(/checked/)
  await expect(page.getByTestId('calendar-checked-count')).toHaveText('1')
  await expect(page.getByTestId('calendar-points')).toHaveText('5')
  await todayCell.click()
  await expect(page.locator('.modal-card')).toContainText('已打卡 · 蜜豆 +5')
  await expect(page.locator('.modal-card')).toContainText('第 1 天')
  await expect(page.locator('.modal-card')).toContainText('自动化测试：今天用指腹按摩头皮 1 分钟。')
  await page.getByRole('button', { name: '知道了' }).click()
  await expectModalClosed(page)
  // 切换月份与回到本月
  await page.getByTestId('calendar-prev').click()
  await expect(calTitle).not.toHaveText(originalMonth)
  await page.getByTestId('calendar-today').click()
  await expect(calTitle).toHaveText(originalMonth)
  await page.getByTestId('calendar-next').click()
  await expect(calTitle).not.toHaveText(originalMonth)
  await page.getByTestId('calendar-today').click()
  await expect(calTitle).toHaveText(originalMonth)
  // 未来日期详情
  const nextDay = new Date(`${TODAY}T00:00:00+08:00`)
  nextDay.setUTCDate(nextDay.getUTCDate() + 1)
  const nextDayIso = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Shanghai' }).format(nextDay)
  await page.getByTestId(`calendar-day-${nextDayIso}`).click()
  await expect(page.locator('.modal-card')).toContainText('尚未到来')
  await page.getByRole('button', { name: '知道了' }).click()
  await expectModalClosed(page)
  await page.getByTestId('calendar-goto-checkin').click()
  await expect(page).toHaveURL(/\/checkin$/)
  await page.goto('/calendar')
  await page.getByTestId('calendar-goto-rewards').click()
  await expect(page).toHaveURL(/\/rewards$/)

  // 连续打卡奖励：未达档位不可领
  await expect(page.getByTestId('rewards-streak')).toHaveText('1')
  await expect(page.getByTestId('reward-claim-3')).toBeDisabled()
  await expect(page.getByTestId('reward-claim-3')).toContainText('还差 2 天')
  await expect(page.getByTestId('reward-card-3')).toHaveClass(/locked/)
  await page.getByTestId('rewards-goto-checkin').click()
  await expect(page).toHaveURL(/\/checkin$/)

  // 蜜豆积分
  await page.goto('/points')
  await expect(page.getByTestId('points-balance')).toHaveText('105')
  await expect(page.locator('[data-testid^="points-rule-"]')).toHaveCount(5)
  await expect(page.locator('[data-testid^="points-entry-"]')).toHaveCount(2)
  await expect(page.locator('[data-testid^="points-entry-"]').first()).toContainText('每日打卡')
  await page.getByTestId('points-go-checkin').click()
  await expect(page).toHaveURL(/\/checkin$/)
  await page.goto('/points')
  await page.getByTestId('points-go-rewards').click()
  await expect(page).toHaveURL(/\/rewards$/)

  // 我的收藏
  await page.goto('/favorites')
  await expect(page.getByTestId('favorites-empty')).toBeVisible()
  await page.getByTestId('favorites-add-btn').click()
  await page.getByTestId('favorite-catalog-tip-1').click()
  await expect(page.getByTestId('favorite-catalog-tip-1')).toContainText('已收藏')
  await page.getByTestId('favorite-catalog-tip-2').click()
  await expect(page.getByTestId('favorite-catalog-tip-2')).toContainText('已收藏')
  await page.getByRole('button', { name: '完成' }).click()
  await expectModalClosed(page)
  await expect(page.locator('[data-testid^="favorite-item-"]')).toHaveCount(2)
  await page.getByTestId('favorites-filter-product').click()
  await expect(page.getByTestId('favorites-empty')).toContainText('该分类下暂无收藏')
  await page.getByTestId('favorites-filter-all').click()
  await expect(page.locator('[data-testid^="favorite-item-"]')).toHaveCount(2)
  await page.locator('[data-testid^="favorite-remove-"]').first().click()
  await expect(page.locator('[data-testid^="favorite-item-"]')).toHaveCount(1)
  await page.locator('[data-testid^="favorite-remove-"]').first().click()
  await expect(page.getByTestId('favorites-empty')).toBeVisible()
  await page.getByRole('button', { name: '去添加第一条收藏' }).click()
  await page.getByTestId('favorite-catalog-article-1').click()
  await expect(page.getByTestId('favorite-catalog-article-1')).toContainText('已收藏')
  await page.getByRole('button', { name: '完成' }).click()
  await expect(page.locator('[data-testid^="favorite-item-"]')).toHaveCount(1)
  await page.reload()
  await expect(page.locator('[data-testid^="favorite-item-"]')).toHaveCount(1)
  expect(errors).toEqual([])
})

// ============================================================
// 5. 演示账号：报告、对比、趋势、打卡领奖、优惠券、会员、邀请、通知、反馈、退出
// ============================================================
test('05 演示账号：报告详情/对比/趋势、卡券、会员支付未配置、邀请未配置与全链路按钮', async ({ page }) => {
  const errors = watchErrors(page)
  await page.goto('/login')
  await page.getByTestId('fill-demo').click()
  await page.getByTestId('login-submit').click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
  await expect(page.getByTestId('stat-reports-num')).toHaveText('4')
  await expect(page.getByTestId('stat-points-num')).toHaveText('125')
  await expect(page.getByTestId('stat-coupons-num')).toHaveText('2')
  await expect(page.getByTestId('bell-badge')).toHaveText('3')
  await expect(page.locator('.member-strip')).toContainText('养护会员')
  await expect(page.getByTestId('home-plan-card')).toContainText('第 6 天')

  // ---------- 我的报告 ----------
  await page.goto('/reports')
  await expect(page.locator('[data-testid^="report-card-"]')).toHaveCount(4)
  await expect(page.locator('[data-testid^="report-card-"]').first()).toContainText('最新报告')
  await page.locator('[data-testid^="report-detail-btn-"]').first().click()
  await expect(page).toHaveURL(/\/reports\/[0-9a-f-]+$/)
  await expect(page.getByTestId('report-score')).toHaveText('73')
  await expect(page.locator('[data-testid^="report-metric-"]')).toHaveCount(6)
  await expect(page.getByTestId('report-metric-scalp_health')).toContainText('76')
  await expect(page.locator('.advice-card')).toHaveCount(3)
  // 详情 -> 趋势
  await page.getByTestId('report-trend-btn').click()
  await expect(page).toHaveURL(/\/trends$/)
  await expect(page.getByTestId('trend-delta')).toHaveText('+13')
  await expect(page.getByTestId('trend-chart')).toBeVisible()
  // 趋势指标切换
  await page.getByTestId('trend-metric-scalp_health').click()
  await expect(page.getByTestId('trend-delta')).toHaveText('+21')
  await expect(page.locator('.chart-date')).toHaveCount(4)
  await page.getByTestId('trend-metric-moisture').click()
  await expect(page.getByTestId('trend-delta')).toHaveText('+16')
  // 趋势 -> 报告详情
  await page.locator('.list-card .list-row').first().click()
  await expect(page).toHaveURL(/\/reports\/[0-9a-f-]+$/)
  await expect(page.getByTestId('report-score')).toHaveText('60')
  // 最早一份报告没有上一份可对比，按钮跳到对比页并默认取最新两份（68 -> 73）
  await page.getByTestId('report-compare-btn').click()
  await expect(page).toHaveURL(/\/compare$/)
  await expect(page.getByTestId('compare-overall')).toBeVisible()
  await expect(page.getByTestId('compare-delta')).toContainText('+5')
  await expect(page.locator('[data-testid^="compare-metric-"]')).toHaveCount(6)
  const baseValue = await page.getByTestId('compare-base').inputValue()
  const targetValue = await page.getByTestId('compare-target').inputValue()
  // 交换
  await page.getByTestId('compare-swap').click()
  await expect(page.getByTestId('compare-base')).toHaveValue(targetValue)
  await expect(page.getByTestId('compare-target')).toHaveValue(baseValue)
  await expect(page.getByTestId('compare-delta')).toContainText('-5')
  // 选择同一份报告 -> 客户端阻止
  const currentBase = await page.getByTestId('compare-base').inputValue()
  await page.getByTestId('compare-target').selectOption(currentBase)
  await page.getByTestId('compare-run').click()
  await expect(page.getByTestId('compare-error')).toContainText('不能相同')
  // 重新选择另一份有效报告（最早一份）并对比
  const options = await page.getByTestId('compare-target').locator('option').all()
  await page.getByTestId('compare-target').selectOption({ index: options.length - 1 })
  await expect(page.getByTestId('compare-target')).not.toHaveValue(currentBase)
  await page.getByTestId('compare-run').click()
  await expect(page.getByTestId('compare-overall')).toBeVisible()
  await expect(page.getByTestId('compare-error')).toHaveCount(0)
  await page.getByTestId('compare-trends-btn').click()
  await expect(page).toHaveURL(/\/trends$/)

  // ---------- 每日打卡 + 领取连续 3 天奖励 ----------
  await page.goto('/checkin')
  await expect(page.getByTestId('checkin-streak')).toHaveText('5')
  await expect(page.getByTestId('checkin-reward-hint')).toContainText('有 10 蜜豆')
  await page.getByTestId('checkin-note').fill('演示账号第 6 天打卡：吹干发根。')
  await page.getByTestId('checkin-submit').click()
  await expect(page.getByTestId('checkin-status')).toContainText('今日已打卡')
  await expect(page.getByTestId('checkin-streak')).toHaveText('6')
  await expect(page.locator('.toast-host')).toContainText('打卡成功')
  await page.getByTestId('checkin-rewards-btn').click()
  await expect(page).toHaveURL(/\/rewards$/)
  await expect(page.getByTestId('rewards-streak')).toHaveText('6')
  await page.getByTestId('reward-claim-3').click()
  await expect(page.getByTestId('reward-status-3')).toHaveText('已领取')
  await expect(page.getByTestId('reward-claim-3')).toBeDisabled()
  await expect(page.getByTestId('rewards-claimed-total')).toHaveText('10')
  await expect(page.locator('.toast-host')).toContainText('蜜豆 +10')
  await page.reload()
  await expect(page.getByTestId('reward-status-3')).toHaveText('已领取')
  await expect(page.getByTestId('reward-claim-7')).toBeDisabled()
  await page.getByTestId('rewards-goto-calendar').click()
  await expect(page).toHaveURL(/\/calendar$/)
  await page.goto('/checkin')
  await page.getByTestId('checkin-plan-btn').click()
  await expect(page).toHaveURL(/\/plan$/)

  // 积分流水实时更新：125 + 5 + 10 = 140
  await page.goto('/points')
  await expect(page.getByTestId('points-balance')).toHaveText('140')
  await expect(page.locator('[data-testid^="points-entry-"]').first()).toContainText('连续打卡 3 天奖励')
  await expect(page.locator('[data-testid^="points-entry-"]').nth(1)).toContainText('每日打卡')
  await expect(page.locator('[data-testid^="points-entry-"]')).toHaveCount(8)

  // ---------- 优惠券 ----------
  await page.goto('/coupons')
  await expect(page.getByTestId('coupon-tab-mine')).toContainText('2')
  await page.getByTestId('coupon-tab-center').click()
  await expect(page.locator('[data-testid^="coupon-template-"]')).toHaveCount(3)
  await expect(page.getByTestId('coupon-claim-FULL99')).toBeDisabled()
  await expect(page.getByTestId('coupon-claim-FULL199')).toBeEnabled()
  await page.getByTestId('coupon-claim-FULL199').click()
  await expect(page.getByTestId('coupon-claim-FULL199')).toContainText('已领取')
  await expect(page.locator('.toast-host')).toContainText('优惠券领取成功')
  await page.getByTestId('coupon-tab-mine').click()
  await expect(page.getByTestId('coupon-tab-mine')).toContainText('3')
  await expect(page.locator('[data-testid^="coupon-card-"]')).toHaveCount(3)
  await expect(page.locator('[data-testid^="coupon-card-"]').first()).toContainText('满 199 减 40 元')
  await page.locator('[data-testid^="coupon-use-"]').first().click()
  await expect(page.locator('.modal-card')).toContainText('支付服务未配置')
  await closeUnconfigured(page)
  await page.getByTestId('coupon-payment-banner').click()
  await closeUnconfigured(page)

  // ---------- 会员权益 ----------
  await page.goto('/membership')
  await expect(page.getByTestId('membership-current')).toContainText('养护会员')
  await expect(page.getByTestId('membership-status')).toHaveText('生效中')
  await expect(page.getByTestId('membership-expire')).toContainText('剩余 20 天')
  await expect(page.locator('[data-testid^="plan-card-"]')).toHaveCount(3)
  await expect(page.getByTestId('plan-subscribe-plus')).toBeDisabled()
  await page.getByTestId('plan-subscribe-pro').click()
  await expect(page.locator('.modal-card')).toContainText('支付服务未配置')
  await closeUnconfigured(page)
  // 支付未配置不改变会员状态
  await expect(page.getByTestId('membership-current')).toContainText('养护会员')
  await page.getByTestId('membership-payment-banner').click()
  await closeUnconfigured(page)

  // ---------- 邀请记录 ----------
  await page.goto('/invites')
  await expect(page.getByTestId('invite-code')).toHaveText('HAIRBEE8')
  await expect(page.locator('[data-testid^="invite-record-"]')).toHaveCount(1)
  await expect(page.locator('[data-testid^="invite-record-"]').first()).toContainText('小**')
  await expect(page.getByTestId('invite-reward-banner')).toContainText('邀请奖励服务未配置')
  await expect(page.getByTestId('invite-reward-banner')).toContainText('INVITE_REWARD_NOT_CONFIGURED')
  await page.getByTestId('invite-copy-btn').click()
  await expect(page.locator('.toast-host')).toContainText('邀请码已复制')
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('HAIRBEE8')
  await page.getByTestId('invite-copy-text-btn').click()
  await expect(page.locator('.toast-host')).toContainText('邀请文案已复制')
  const copiedText = await page.evaluate(() => navigator.clipboard.readText())
  expect(copiedText).toContain('HAIRBEE8')
  expect(copiedText).toContain('/login?invite=HAIRBEE8')
  await page.getByTestId('invite-claim-btn').click()
  await expect(page.locator('.modal-card')).toContainText('邀请奖励服务未配置')
  await closeUnconfigured(page)
  await expect(page.locator('[data-testid^="invite-record-"]')).toHaveCount(1)

  // ---------- 通知提醒（含跳转） ----------
  await page.goto('/notifications')
  const unreadButton = page.getByTestId('notif-filter-unread')
  await expect(unreadButton).toContainText('未读（')
  const unreadBefore = Number((await unreadButton.innerText()).match(/（(\d+)）/)?.[1] || 0)
  expect(unreadBefore).toBeGreaterThanOrEqual(4) // 初始 3 + 领券通知（打卡奖励通知可能已在初始 3 条中）
  await page.locator('[data-testid^="notif-item-"]').first().locator('.notif-body').click()
  await expect(page.locator('.modal-card')).toBeVisible()
  await page.locator('.modal-card .modal-close').click()
  await expectModalClosed(page)
  await page.getByTestId('notif-read-all').click()
  await expect(page.locator('.toast-host')).toContainText('标为已读')
  await expect(page.getByTestId('notif-read-all')).toBeDisabled()
  await page.getByTestId('notif-filter-unread').click()
  await expect(page.getByTestId('notifications-empty')).toBeVisible()
  await page.getByTestId('notif-filter-all').click()
  const reportNotice = page.locator('[data-testid^="notif-item-"]').filter({ hasText: '第 4 次发质分析报告已生成' })
  await expect(reportNotice).toHaveCount(1)
  await reportNotice.locator('.notif-body').click()
  await expect(page.locator('.modal-card')).toContainText('前往查看')
  await page.getByTestId('notif-modal-link').click()
  await expect(page).toHaveURL(/\/reports$/)
  await goHome(page)
  await expect(page.getByTestId('bell-badge')).toHaveCount(0)

  // ---------- 意见反馈（演示账号已有一条回复） ----------
  await page.goto('/feedback')
  await expect(page.locator('[data-testid^="feedback-item-"]')).toHaveCount(1)
  await expect(page.locator('[data-testid^="feedback-item-"]').first()).toContainText('发小蜜回复')
  await page.getByTestId('feedback-category-suggestion').click()
  await page.getByTestId('feedback-content').fill('建议报告对比页增加护理建议汇总导出功能。')
  await page.getByTestId('feedback-submit').click()
  await expect(page.locator('[data-testid^="feedback-item-"]')).toHaveCount(2)
  await expect(page.locator('[data-testid^="feedback-item-"]').first()).toContainText('处理中')

  // ---------- 退出登录：取消与确认 ----------
  await goHome(page)
  await page.getByTestId('logout-btn').click()
  await expect(page.locator('.modal-card')).toContainText('退出当前账号')
  await page.getByRole('button', { name: '再想想' }).click()
  await expectModalClosed(page)
  await expect(page.getByTestId('home-plan-card')).toBeVisible()
  await page.getByTestId('logout-btn').click()
  await page.getByTestId('logout-confirm').click()
  await expect(page).toHaveURL(/\/login$/)
  expect(await page.evaluate(() => localStorage.getItem('hairbee_uc_token'))).toBeNull()
  await page.goto('/')
  await expect(page).toHaveURL(/\/login\?redirect=\/$/)
  expect(errors).toEqual([])
})

// ============================================================
// 6. 数据删除
// ============================================================
test('06 数据删除：选择/取消/确认弹窗、按类别真实删除、保留积分与优惠券', async ({ page }) => {
  const errors = watchErrors(page)
  await registerAs(page, 'e2e_data', '数据删除测试')

  // 准备数据：收藏 1、打卡 1、计划 1、反馈 1；通知：欢迎 + 计划 + 反馈 = 3
  await page.getByTestId('menu-favorites').click()
  await page.getByTestId('favorites-add-btn').click()
  await page.getByTestId('favorite-catalog-tip-3').click()
  await page.getByRole('button', { name: '完成' }).click()
  await expect(page.locator('[data-testid^="favorite-item-"]')).toHaveCount(1)
  await page.goto('/checkin')
  await page.getByTestId('checkin-note').fill('数据删除测试打卡')
  await page.getByTestId('checkin-submit').click()
  await expect(page.getByTestId('checkin-status')).toContainText('今日已打卡')
  await page.goto('/plan')
  await page.getByTestId('plan-create-submit').click()
  await expect(page.getByTestId('plan-hero')).toBeVisible()
  await page.goto('/feedback')
  await page.getByTestId('feedback-content').fill('这是一条用于验证数据删除功能的反馈内容。')
  await page.getByTestId('feedback-submit').click()
  await expect(page.locator('[data-testid^="feedback-item-"]')).toHaveCount(1)

  await goHome(page)
  await page.getByTestId('menu-data-deletion').click()
  await expect(page.locator('.page-header h1')).toHaveText('数据删除')
  await expect(page.getByTestId('scope-count-reports')).toHaveText('0 份报告')
  await expect(page.getByTestId('scope-count-favorites')).toHaveText('1 条收藏')
  await expect(page.getByTestId('scope-count-checkins')).toHaveText('1 天打卡')
  await expect(page.getByTestId('scope-count-notifications')).toHaveText('3 条通知')
  await expect(page.getByTestId('scope-count-feedback')).toHaveText('1 条反馈')
  await expect(page.getByTestId('data-delete-submit')).toBeDisabled()

  // 选择 / 取消选择
  await page.getByTestId('scope-toggle-favorites').click()
  await expect(page.getByTestId('scope-toggle-favorites')).toHaveAttribute('aria-checked', 'true')
  await expect(page.getByTestId('data-delete-submit')).toBeEnabled()
  await page.getByTestId('scope-toggle-favorites').click()
  await expect(page.getByTestId('data-delete-submit')).toBeDisabled()

  // 选择收藏、打卡、反馈后删除，取消一次再确认
  await page.getByTestId('scope-toggle-favorites').click()
  await page.getByTestId('scope-toggle-checkins').click()
  await page.getByTestId('scope-toggle-feedback').click()
  await page.getByTestId('data-delete-submit').click()
  await expect(page.locator('.modal-card')).toContainText('确认删除所选数据')
  await expect(page.locator('.modal-card')).toContainText('我的收藏、打卡记录与养护计划、意见反馈')
  await page.getByRole('button', { name: '取消' }).click()
  await expectModalClosed(page)
  await expect(page.getByTestId('scope-count-favorites')).toHaveText('1 条收藏')

  await page.getByTestId('data-delete-submit').click()
  await page.getByTestId('data-delete-confirm').click()
  await expect(page.getByTestId('data-delete-result')).toContainText('所选数据已删除')
  await expect(page.getByTestId('data-delete-result')).toContainText('favorites: 1')
  await expect(page.getByTestId('data-delete-result')).toContainText('feedback: 1')
  await expect(page.getByTestId('data-delete-result')).toContainText('plans: 1')
  await expect(page.getByTestId('scope-count-favorites')).toHaveText('0 条收藏')
  await expect(page.getByTestId('scope-count-checkins')).toHaveText('0 天打卡')
  await expect(page.getByTestId('scope-count-feedback')).toHaveText('0 条反馈')
  await expect(page.getByTestId('scope-count-notifications')).toHaveText('3 条通知')

  // 全选删除剩余数据
  await page.getByTestId('scope-select-all').click()
  await expect(page.getByTestId('data-delete-submit')).toContainText('删除所选数据')
  await page.getByTestId('data-delete-submit').click()
  await expect(page.locator('.modal-card')).toContainText('我的收藏、打卡记录与养护计划、通知提醒、意见反馈')
  await page.getByTestId('data-delete-confirm').click()
  await expect(page.getByTestId('data-delete-result')).toContainText('notifications: 3')
  for (const key of ['reports', 'favorites', 'checkins', 'notifications', 'feedback']) {
    await expect(page.getByTestId(`scope-count-${key}`)).toContainText('0 ')
  }
  await page.reload()
  for (const key of ['reports', 'favorites', 'checkins', 'notifications', 'feedback']) {
    await expect(page.getByTestId(`scope-count-${key}`)).toContainText('0 ')
  }
  // 积分与优惠券保留，计划已删除
  await goHome(page)
  await expect(page.getByTestId('stat-favorites-num')).toHaveText('0')
  await expect(page.getByTestId('stat-points-num')).toHaveText('105')
  await expect(page.getByTestId('stat-coupons-num')).toHaveText('1')
  await expect(page.getByTestId('create-plan-btn')).toBeVisible()
  expect(errors).toEqual([])
})

// ============================================================
// 7. 账号注销
// ============================================================
test('07 账号注销：校验、最终确认、数据清除、旧账号无法登录、邀请记录匿名化', async ({ page }) => {
  const errors = watchErrors(page)
  await registerAs(page, 'e2e_bye', '待注销用户', 'HAIRBEE8')
  // 准备数据
  await page.getByTestId('menu-favorites').click()
  await page.getByTestId('favorites-add-btn').click()
  await page.getByTestId('favorite-catalog-tip-1').click()
  await page.getByRole('button', { name: '完成' }).click()
  await page.goto('/checkin')
  await page.getByTestId('checkin-note').fill('注销前的最后一条打卡')
  await page.getByTestId('checkin-submit').click()
  await expect(page.getByTestId('checkin-status')).toContainText('今日已打卡')
  await page.goto('/feedback')
  await page.getByTestId('feedback-content').fill('这是一条注销前提交的反馈，将被永久删除。')
  await page.getByTestId('feedback-submit').click()
  await expect(page.locator('[data-testid^="feedback-item-"]')).toHaveCount(1)

  await goHome(page)
  await page.getByTestId('menu-account-delete').click()
  await expect(page.locator('.page-header h1')).toHaveText('账号注销')
  await expect(page.locator('.danger-stats')).toContainText('1')
  await expect(page.locator('.danger-stats')).toContainText('105')

  // 未勾选 / 未填密码 / 确认词错误
  await page.getByTestId('delete-submit').click()
  await expect(page.getByTestId('delete-form-error')).toContainText('请逐项勾选确认')
  await page.getByTestId('delete-ack-1').check()
  await page.getByTestId('delete-ack-2').check()
  await page.getByTestId('delete-ack-3').check()
  await page.getByTestId('delete-password').fill(PWD)
  await page.getByTestId('delete-confirm-input').fill('注销')
  await page.getByTestId('delete-submit').click()
  await expect(page.getByTestId('delete-form-error')).toContainText('确认注销')
  await page.getByTestId('delete-confirm-input').fill('确认注销')
  await page.getByTestId('delete-submit').click()
  await expect(page.locator('.modal-card')).toContainText('最后一次确认')
  // 取消
  await page.getByRole('button', { name: '再想想' }).click()
  await expectModalClosed(page)
  await expect(page.getByTestId('delete-submit')).toBeVisible()

  // 密码错误：服务端返回错误，账号未删除
  await page.getByTestId('delete-password').fill('WrongPass1')
  await page.getByTestId('delete-submit').click()
  await page.getByTestId('delete-final-confirm').click()
  await expect(page.getByTestId('delete-error')).toContainText('登录密码不正确')
  await page.getByRole('button', { name: '再想想' }).click()
  await expectModalClosed(page)

  // 正确密码并最终确认
  await page.getByTestId('delete-password').fill(PWD)
  await page.getByTestId('delete-submit').click()
  await page.getByTestId('delete-final-confirm').click()
  await expect(page.getByTestId('account-delete-success')).toBeVisible()
  await expect(page.getByTestId('account-delete-success')).toContainText('账号已注销')
  expect(await page.evaluate(() => localStorage.getItem('hairbee_uc_token'))).toBeNull()
  await page.getByTestId('account-delete-back-login').click()
  await expect(page).toHaveURL(/\/login$/)

  // 旧账号不能登录
  await page.getByTestId('login-username').fill('e2e_bye')
  await page.getByTestId('login-password').fill(PWD)
  await page.getByTestId('login-submit').click()
  await expect(page.getByTestId('auth-error')).toContainText('用户名或密码不正确')

  // 邀请人视角：被邀请人匿名化，记录仍在且奖励仍未配置
  await page.getByTestId('fill-demo').click()
  await page.getByTestId('login-submit').click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/invites')
  await expect(page.locator('[data-testid^="invite-record-"]')).toHaveCount(2)
  await expect(page.locator('[data-testid^="invite-record-"]').first()).toContainText('已注销用户')
  await expect(page.locator('[data-testid^="invite-record-"]').first()).toContainText('奖励未配置')
  // 演示账号数据未受影响
  await goHome(page)
  await expect(page.getByTestId('stat-reports-num')).toHaveText('4')
  expect(errors).toEqual([])
})
