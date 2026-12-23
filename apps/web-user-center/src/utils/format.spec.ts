import { describe, expect, it } from 'vitest'
import { avatarStyle, formatDateCN, formatYuan, monthLabel, scoreTone, shiftMonth } from './format'

describe('format utils', () => {
  it('格式化人民币分值', () => {
    expect(formatYuan(0)).toBe('0')
    expect(formatYuan(1500)).toBe('15')
    expect(formatYuan(2000)).toBe('20')
    expect(formatYuan(2900)).toBe('29')
    expect(formatYuan(2950)).toBe('29.50')
  })

  it('格式化日期字符串与月份', () => {
    expect(formatDateCN('2026-12-23')).toBe('2026年12月23日')
    expect(formatDateCN('2026-12-23', false)).toBe('12月23日')
    expect(formatDateCN(null)).toBe('—')
    expect(monthLabel(2026, 12)).toBe('2026 年 12 月')
  })

  it('月份切换处理跨年边界', () => {
    expect(shiftMonth(2026, 12, 1)).toEqual({ year: 2027, month: 1 })
    expect(shiftMonth(2026, 1, -1)).toEqual({ year: 2025, month: 12 })
    expect(shiftMonth(2026, 12, -12)).toEqual({ year: 2025, month: 12 })
  })

  it('报告评分色调与头像样式映射', () => {
    expect(scoreTone(80)).toBe('good')
    expect(scoreTone(65)).toBe('mid')
    expect(scoreTone(50)).toBe('low')
    expect(avatarStyle('honey')).toContain('linear-gradient')
    expect(avatarStyle('unknown')).toBe(avatarStyle('sprout'))
  })
})
