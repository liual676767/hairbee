/** 展示格式化工具（金额单位：分；时间按北京时间展示） */
export function formatPrice(cents: number | null | undefined): string {
  if (cents === null || cents === undefined) return '--'
  const yuan = cents / 100
  return `¥${Number.isInteger(yuan) ? yuan : yuan.toFixed(2)}`
}

export function formatDateTime(input: string | number | Date | null | undefined): string {
  if (!input) return '--'
  const date = input instanceof Date ? input : new Date(input)
  if (Number.isNaN(date.getTime())) return String(input)
  const parts = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false
  }).formatToParts(date)
  const get = (type: string) => parts.find((p) => p.type === type)?.value || ''
  return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}`
}

export function maskPhone(phone: string | null | undefined): string {
  if (!phone) return '未绑定'
  if (phone.length < 7) return phone
  return `${phone.slice(0, 3)}****${phone.slice(-4)}`
}

export function maskEmail(email: string | null | undefined): string {
  if (!email) return ''
  const [name, domain] = email.split('@')
  if (!domain) return email
  return `${name.slice(0, 1)}***@${domain}`
}

export function greetingByHour(now: Date = new Date()): string {
  const hour = Number(new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Shanghai', hour: '2-digit', hour12: false }).format(now))
  if (hour < 12) return '早上好，今天也要好好照顾头发。'
  if (hour < 18) return '下午好，给头发一点温柔呵护。'
  return '晚上好，看看今天的养护计划吧。'
}
