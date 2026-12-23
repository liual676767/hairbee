export function fmtDateTime(v: any): string {
  if (!v) return '—'
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}

export function fmtDate(v: any): string {
  if (!v) return '—'
  const d = new Date(v)
  if (Number.isNaN(d.getTime())) return String(v).slice(0, 10)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function money(v: any): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '¥0.00'
  return `¥${Number(v).toFixed(2)}`
}

export function cents(v: any): string {
  if (v === null || v === undefined || v === '') return '—'
  return `¥${(Number(v) / 100).toFixed(2)}`
}

export function num(v: any, digits = 0): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: digits, minimumFractionDigits: digits })
}

export function percent(v: any, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  return `${(Number(v) * 100).toFixed(digits)}%`
}

export function pctValue(v: any, digits = 1): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—'
  return `${Number(v).toFixed(digits)}%`
}

export function shortId(v: any, max = 12): string {
  const s = String(v ?? '')
  if (!s) return '—'
  return s.length > max ? `${s.slice(0, Math.max(4, max - 4))}…` : s
}

export function statusTone(v: any): 'success' | 'warning' | 'danger' | 'info' | 'primary' {
  const s = String(v ?? '').toLowerCase()
  if (['published', 'approved', 'active', 'ready', 'resolved', 'enabled', 'success', 'idle', 'good', 'done', 'true'].includes(s)) return 'success'
  if (['pending_review', 'pending', 'draft', 'running', 'warn', 'processing', 'reviewing'].includes(s)) return 'warning'
  if (['failed', 'rejected', 'disabled', 'banned', 'error', 'poor', 'offline', 'false'].includes(s)) return 'danger'
  return 'info'
}

export const STATUS_LABELS: Record<string, string> = {
  active: '启用', disabled: '停用', banned: '封禁', published: '已发布', draft: '草稿',
  archived: '已归档', approved: '已通过', pending: '待处理', pending_review: '待审核',
  rejected: '已驳回', resolved: '已回复', closed: '已关闭', offline: '已下线',
  running: '运行中', idle: '空闲', queued: '排队中', done: '已完成', failed: '失败',
  true: '是', false: '否', good: '良好', warn: '待完善', poor: '不完整'
}

export function statusLabel(v: any): string {
  const s = String(v ?? '')
  return STATUS_LABELS[s] || s || '—'
}
