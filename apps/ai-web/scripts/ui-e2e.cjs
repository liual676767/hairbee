/* 前端真实交互冒烟测试（Playwright + 系统 Edge）。
 * 需要先启动后端、已配置模型（真实或本地测试桩）以及构建后的 H5。
 * 运行：node apps/web/scripts/ui-e2e.cjs
 */
const path = require('path')
const fs = require('fs')

const playwrightPath = process.env.PLAYWRIGHT_CORE_PATH || 'playwright-core'
const { chromium } = require(playwrightPath)

const BASE = process.env.HAIRBEE_WEB_URL || 'http://127.0.0.1:18000'
const OUT_DIR = process.env.HAIRBEE_SCREENSHOT_DIR || path.resolve(__dirname, '../../../docs/verification')
const TOP_IMAGE = process.env.HAIRBEE_SAMPLE_TOP || path.join(OUT_DIR, 'sample-top.jpg')
const HAIRLINE_IMAGE = process.env.HAIRBEE_SAMPLE_HAIRLINE || path.join(OUT_DIR, 'sample-hairline.jpg')

function out(name) {
  fs.mkdirSync(OUT_DIR, { recursive: true })
  return path.join(OUT_DIR, name)
}

async function uploadCard(page, index, file) {
  const card = page.locator('.hb-photo-card').nth(index)
  const chooserPromise = page.waitForEvent('filechooser')
  await card.getByText('选择照片', { exact: true }).click()
  const chooser = await chooserPromise
  await chooser.setFiles(file)
  await page.waitForFunction(
    (idx) => {
      const cards = document.querySelectorAll('.hb-photo-card')
      const node = cards[idx]
      return !!node && !!node.querySelector('.hb-photo-card__badge')
    },
    index,
    { timeout: 20000 },
  )
  await page.waitForTimeout(300)
}

;(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 1020 }, locale: 'zh-CN' })
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(`console: ${msg.text()}`)
  })

  await page.goto(BASE, { waitUntil: 'networkidle', timeout: 30000 })
  await page.waitForSelector('.hb-photos', { timeout: 15000 })
  await page.waitForTimeout(500)
  await page.screenshot({ path: out('ui-desktop-collect.png'), fullPage: true })
  console.log('collect view ready')

  await uploadCard(page, 0, TOP_IMAGE)
  console.log('top photo uploaded')
  await uploadCard(page, 1, HAIRLINE_IMAGE)
  console.log('hairline photo uploaded')
  const photoText = await page.locator('.hb-photos').innerText()
  if (!photoText.includes('质检通过')) throw new Error('照片质检状态未显示为通过')

  await page.getByText('保存问卷', { exact: true }).click()
  await page.waitForFunction(() => document.body.innerText.includes('问卷已保存，可继续修改'), null, {
    timeout: 10000,
  })
  await page.waitForTimeout(500)
  await page.screenshot({ path: out('ui-desktop-ready.png'), fullPage: true })
  console.log('questionnaire saved, ready to start')

  await page.getByText('开始 AI 协同分析', { exact: true }).click()
  await page.waitForSelector('.hb-live', { timeout: 12000 })
  await page.waitForTimeout(650)
  await page.screenshot({ path: out('ui-desktop-progress.png'), fullPage: true })
  const progressPercent = await page.locator('.hb-live__percent').innerText()
  const progressLabel = await page.locator('.hb-live__title').innerText()
  console.log(`live progress observed: ${progressPercent.replace(/\s+/g, '')} · ${progressLabel}`)

  await page.waitForSelector('.hb-report', { timeout: 40000 })
  await page.waitForTimeout(600)
  const reportTitle = await page.locator('.hb-report-hero__title').innerText()
  const reportText = await page.locator('.hb-report').innerText()
  for (const expected of ['发质档案关键发现', '你的日常护理方案', '7 日养护', '依据、AI 协同记录与费用', '免责声明']) {
    if (!reportText.includes(expected)) throw new Error(`报告缺少区块：${expected}`)
  }
  await page.screenshot({ path: out('ui-desktop-report.png'), fullPage: true })
  console.log(`report rendered: ${reportTitle}`)

  // 响应式：同一已完成任务，窄屏应自动恢复报告
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload({ waitUntil: 'networkidle' })
  await page.waitForSelector('.hb-report', { timeout: 20000 })
  await page.waitForTimeout(600)
  await page.screenshot({ path: out('ui-mobile-report.png'), fullPage: true })
  console.log('mobile report restored from backend')

  // 新会话 -> 移动端采集页
  const mobileContext = await browser.newContext({ viewport: { width: 390, height: 844 }, locale: 'zh-CN' })
  const mobilePage = await mobileContext.newPage()
  await mobilePage.goto(BASE, { waitUntil: 'networkidle', timeout: 30000 })
  await mobilePage.waitForSelector('.hb-photos', { timeout: 15000 })
  await mobilePage.waitForTimeout(500)
  await mobilePage.screenshot({ path: out('ui-mobile-collect.png'), fullPage: true })
  console.log('mobile collect page rendered')

  await browser.close()
  if (errors.length) {
    console.error('BROWSER_ERRORS', JSON.stringify(errors, null, 2))
    process.exitCode = 1
  } else {
    console.log('UI_E2E_OK')
  }
})().catch((err) => {
  console.error('UI_E2E_FAILED', err)
  process.exit(1)
})
