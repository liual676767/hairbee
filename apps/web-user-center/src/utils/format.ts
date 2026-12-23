export const AVATARS: Record<string, { label: string; icon: string; bg: string }> = {
  sprout: { label: '嫩芽', icon: 'sprout', bg: 'linear-gradient(135deg,#d9b36c,#b97a3d)' },
  sun: { label: '暖阳', icon: 'sun', bg: 'linear-gradient(135deg,#f0b45a,#dd7b4d)' },
  honey: { label: '蜜糖', icon: 'honey', bg: 'linear-gradient(135deg,#e9ad45,#c5742e)' },
  wave: { label: '波纹', icon: 'wave', bg: 'linear-gradient(135deg,#7fa9ad,#4f7c84)' },
  leaf: { label: '绿叶', icon: 'leaf', bg: 'linear-gradient(135deg,#9ab37f,#69895a)' },
  star: { label: '星光', icon: 'star', bg: 'linear-gradient(135deg,#b89ac9,#8467a0)' },
}

export function avatarStyle(key: string): string {
  return (AVATARS[key] || AVATARS.sprout).bg
}

export function formatYuan(cents: number): string {
  const value = cents / 100
  return Number.isInteger(value) ? `${value}` : value.toFixed(2)
}

export function formatDateCN(value: string | null | undefined, withYear = true): string {
  if (!value) return '—'
  const d = new Date(value.length <= 10 ? `${value}T00:00:00` : value)
  if (Number.isNaN(d.getTime())) return value
  const y = d.getFullYear()
  const m = d.getMonth() + 1
  const day = d.getDate()
  return withYear ? `${y}年${m}月${day}日` : `${m}月${day}日`
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return value
  const m = d.getMonth() + 1
  const day = d.getDate()
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  return `${m}月${day}日 ${hh}:${mm}`
}

export function relativeTime(value: string | null | undefined): string {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return ''
  const diff = Date.now() - d.getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  if (diff < 7 * 86_400_000) return `${Math.floor(diff / 86_400_000)} 天前`
  return formatDateCN(value, false)
}

export function greeting(): string {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 11) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
}

export function scoreTone(score: number): 'good' | 'mid' | 'low' {
  if (score >= 75) return 'good'
  if (score >= 60) return 'mid'
  return 'low'
}

export function monthLabel(year: number, month: number): string {
  return `${year} 年 ${month} 月`
}

export function shiftMonth(year: number, month: number, delta: number): { year: number; month: number } {
  const index = year * 12 + (month - 1) + delta
  return { year: Math.floor(index / 12), month: (index % 12) + 1 }
}
