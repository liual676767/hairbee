import { defineConfig, devices } from '@playwright/test'

/**
 * 第六阶段集成：统一模式（VITE_AUTH_MODE=foundation）浏览器 E2E 配置。
 *
 * 与默认 `playwright.config.ts` 的区别：
 * - 不使用 webServer：统一入口由 `services/api/scripts/integration_ui_e2e.py` 启动；
 * - baseURL 指向统一入口（默认 http://127.0.0.1:8138），第五阶段前端挂在 `/user-center/` 子路径；
 * - 用例放在独立目录 `tests/e2e-unified/`：默认配置 `testDir: './tests/e2e'` 不会扫到它，
 *   第五阶段既有的 9 条独立模式用例与默认配置均保持零改动。
 */
const baseURL = process.env.HAIRBEE_UNIFIED_BASE_URL || 'http://127.0.0.1:8138'

export default defineConfig({
  testDir: './tests/e2e-unified',
  testMatch: '**/unified-mode.spec.ts',
  timeout: 120_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  outputDir: 'tests/e2e-unified/test-results',
  use: {
    baseURL,
    viewport: { width: 430, height: 932 },
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
    permissions: ['clipboard-read', 'clipboard-write'],
  },
  projects: [
    {
      name: 'edge-mobile',
      use: { ...devices['Desktop Edge'], channel: 'msedge', viewport: { width: 430, height: 932 } },
    },
  ],
})
