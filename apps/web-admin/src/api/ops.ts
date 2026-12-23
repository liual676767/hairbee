import { http } from './http'

export interface NavItem {
  key: string
  label: string
  index: string
  editable?: boolean
}

export interface FieldDef {
  key: string
  label: string
  type: 'text' | 'textarea' | 'number' | 'select' | 'boolean' | 'tags' | 'json' | 'datetime' | 'date' | string
  write?: boolean
  required?: boolean
  width?: number
  options?: Array<{ value: string; label: string }>
}

export interface ResourceDef {
  label: string
  description: string
  fields: FieldDef[]
  search: string[]
  filters: string[]
  default_sort?: string
  readonly: boolean
  create: boolean
  delete: boolean
  single: boolean
  custom_write: boolean
  can_create: boolean
  can_edit: boolean
  can_delete: boolean
  can_adjust: boolean
}

export async function adminLogin(username: string, password: string) {
  const { data } = await http.post('/admin/auth/login', { username, password })
  return data.data
}

export async function fetchNav() {
  const { data } = await http.get('/ops/nav')
  return data as { admin: any; nav: NavItem[] }
}

export async function fetchCatalog() {
  const { data } = await http.get('/ops/catalog')
  return data as { resources: Record<string, ResourceDef>; nav: NavItem[] }
}

export async function fetchOverview() {
  const { data } = await http.get('/ops/overview')
  return data
}
export async function fetchCost() {
  const { data } = await http.get('/ops/cost')
  return data
}
export async function fetchAssistant() {
  const { data } = await http.get('/ops/assistant')
  return data
}
export async function generateAssistant(kind: string) {
  const { data } = await http.post('/ops/assistant/generate', { kind })
  return data
}
export async function fetchMonitor() {
  const { data } = await http.get('/ops/monitor')
  return data
}
export async function fetchMonitorTask(id: string) {
  const { data } = await http.get(`/ops/monitor/tasks/${encodeURIComponent(id)}`)
  return data
}

export async function listResource(resource: string, params: Record<string, any>) {
  const { data } = await http.get(`/ops/${resource}`, { params })
  return data
}
export async function getResource(resource: string, id: string | number) {
  const { data } = await http.get(`/ops/${resource}/${encodeURIComponent(String(id))}`)
  return data
}
export async function createResource(resource: string, payload: any) {
  const { data } = await http.post(`/ops/${resource}`, payload)
  return data
}
export async function updateResource(resource: string, id: string | number, payload: any) {
  const { data } = await http.put(`/ops/${resource}/${encodeURIComponent(String(id))}`, payload)
  return data
}
export async function deleteResource(resource: string, id: string | number) {
  const { data } = await http.delete(`/ops/${resource}/${encodeURIComponent(String(id))}`)
  return data
}

export async function revectorizeKnowledge(id: string | number) {
  const { data } = await http.post(`/ops/knowledge/${id}/revectorize`)
  return data
}
export async function publishQuestionnaire(id: string | number) {
  const { data } = await http.post(`/ops/questionnaires/${id}/publish`)
  return data
}
export async function cloneQuestionnaire(id: string | number) {
  const { data } = await http.post(`/ops/questionnaires/${id}/clone`)
  return data
}
export async function adjustPoints(userId: string, amount: number, note: string) {
  const { data } = await http.post(`/ops/points/${userId}/adjust`, { amount, note })
  return data
}
export async function pointLedger(userId: string, page = 1, pageSize = 20) {
  const { data } = await http.get(`/ops/points/${userId}/ledger`, { params: { page, page_size: pageSize } })
  return data
}
export async function reviewContent(id: string, action: string, note = '') {
  const { data } = await http.post(`/ops/content/${id}/review`, { action, note })
  return data
}
