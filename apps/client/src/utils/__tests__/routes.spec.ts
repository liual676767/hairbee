import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import cfg from '../../pages.json'
import { ROUTES, TAB_ROUTES } from '../../router/navigation'

describe('42 页面路由注册与组件文件一致性', () => {
  it('共注册 42 个不重复页面且 .vue 文件全部存在', () => {
    expect(cfg.pages).toHaveLength(42)
    const paths = cfg.pages.map((p) => p.path)
    expect(new Set(paths).size).toBe(42)
    for (const p of paths) {
      const file = resolve(process.cwd(), 'src', `${p}.vue`)
      expect(readFileSync(file, 'utf-8').length).toBeGreaterThan(100)
    }
  })
  it('五栏 tab 路由均指向已注册页面且五栏互不相同', () => {
    const paths = new Set(cfg.pages.map((p) => p.path))
    const tabValues = Object.values(TAB_ROUTES)
    expect(new Set(tabValues).size).toBe(5)
    for (const r of tabValues) {
      expect(paths.has(r.replace(/^\//, ''))).toBe(true)
    }
    for (const r of Object.values(ROUTES)) {
      expect(paths.has(r.replace(/^\//, ''))).toBe(true)
    }
  })
})
