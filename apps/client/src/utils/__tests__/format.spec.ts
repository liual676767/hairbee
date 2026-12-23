import { describe, expect, it } from 'vitest'
import { formatDateTime, formatPrice, greetingByHour, maskEmail, maskPhone } from '../format'

describe('formatPrice 分转元展示', () => {
  it('整数元不带小数', () => {
    expect(formatPrice(7700)).toBe('¥77')
    expect(formatPrice(0)).toBe('¥0')
  })
  it('非整数保留两位小数，空值显示占位', () => {
    expect(formatPrice(7740)).toBe('¥77.40')
    expect(formatPrice(null)).toBe('--')
    expect(formatPrice(undefined)).toBe('--')
  })
})

describe('formatDateTime 北京时间', () => {
  it('UTC 时间按 Asia/Shanghai 转换', () => {
    expect(formatDateTime('2026-12-23T12:00:00Z')).toBe('2026-12-23 20:00')
  })
  it('空值返回 --，非法日期原样返回', () => {
    expect(formatDateTime(null)).toBe('--')
    expect(formatDateTime('not-a-date')).toBe('not-a-date')
  })
})

describe('脱敏与问候', () => {
  it('手机号与邮箱脱敏', () => {
    expect(maskPhone('13800138000')).toBe('138****8000')
    expect(maskPhone('')).toBe('未绑定')
    expect(maskEmail('demo@hairbee.local')).toBe('d***@hairbee.local')
  })
  it('问候语按北京时间时段区分', () => {
    expect(greetingByHour(new Date('2026-12-23T02:00:00Z'))).toContain('早上好')
    expect(greetingByHour(new Date('2026-12-23T06:00:00Z'))).toContain('下午好')
    expect(greetingByHour(new Date('2026-12-23T12:00:00Z'))).toContain('晚上好')
  })
})
