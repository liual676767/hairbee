<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { InfoFilled, Lock, MagicStick, Plus, Refresh, Search } from '@element-plus/icons-vue'
import { useOpsStore } from '@/stores/ops'
import {
  adjustPoints, cloneQuestionnaire, createResource, deleteResource, getResource, listResource, pointLedger,
  publishQuestionnaire, reviewContent, revectorizeKnowledge, updateResource,
  type FieldDef, type ResourceDef,
} from '@/api/ops'
import { cents, fmtDate, fmtDateTime, money, num, shortId, statusLabel, statusTone } from '@/utils/format'

type Option = { label: string; value: string }
type Row = Record<string, any>

const route = useRoute()
const ops = useOpsStore()
const resource = computed(() => String(route.params.resource || ''))
const def = computed<ResourceDef | undefined>(() => ops.resources[resource.value])
const loading = ref(false)
const saving = ref(false)
const rows = ref<Row[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const q = ref('')
const filters = reactive<Record<string, any>>({})
const dynamic = reactive<Record<string, any[]>>({})
const loadError = ref('')

const MODULE_INDEX: Record<string, string> = {
  users: '02', analyses: '03', reports: '04', products: '05', brands: '06', ingredients: '07',
  knowledge: '08', agents: '09', models: '10', reco: '11', questionnaires: '12', care: '13',
  points: '14', memberships: '15', coupons: '16', partners: '17', content: '18', feedback: '19',
  settings: '20', audit: '21',
}

const COLUMNS: Record<string, string[]> = {
  users: ['id', 'username', 'nickname', 'status', 'gender', 'hair_type', 'scalp_type', 'phone', 'last_login_at', 'created_at'],
  analyses: ['id', 'nickname', 'state', 'latest_report_status', 'report_count', 'questionnaire_version', 'created_at', 'completed_at'],
  reports: ['id', 'analysis_id', 'nickname', 'status', 'version', 'created_at'],
  products: ['id', 'name', 'brand', 'category', 'price_cents', 'review_status', 'is_active', 'is_demo', 'updated_at'],
  brands: ['id', 'name', 'code', 'status', 'sort_order', 'updated_at'],
  ingredients: ['id', 'inci_name', 'display_name', 'canonical_group', 'functions', 'risk_level', 'status', 'updated_at'],
  knowledge: ['id', 'doc_uid', 'kb_code', 'title', 'section', 'tags', 'review_status', 'is_active', 'updated_at'],
  agents: ['agent_key', 'display_name', 'role', 'enabled', 'model_key', 'updated_at'],
  models: ['id', 'display_name', 'model_key', 'provider', 'modality', 'input_price_per_million', 'output_price_per_million', 'is_estimated', 'is_default', 'enabled'],
  reco: ['id', 'rule_version', 'weights', 'diversity', 'updated_by', 'updated_at'],
  questionnaires: ['id', 'version_tag', 'title', 'status', 'is_current', 'created_by', 'published_at'],
  care: ['id', 'nickname', 'title', 'status', 'duration_days', 'task_total', 'task_done', 'start_date', 'created_at'],
  points: ['user_id', 'username', 'nickname', 'balance', 'total_earned', 'total_spent', 'updated_at'],
  memberships: ['user_id', 'nickname', 'plan_name', 'plan_code', 'status', 'started_at', 'expires_at', 'auto_renew', 'source'],
  coupons: ['id', 'code', 'title', 'coupon_type', 'amount_cents', 'min_spend_cents', 'valid_days', 'stock', 'claimed_count', 'status'],
  partners: ['id', 'name', 'partner_type', 'contact_name', 'contact_phone', 'status', 'stage', 'created_at'],
  content: ['id', 'title', 'content_type', 'channel', 'status', 'source', 'reviewed_by', 'created_at'],
  feedback: ['id', 'nickname', 'category', 'content', 'status', 'created_at'],
  settings: ['key', 'value', 'description', 'updated_by', 'updated_at'],
  audit: ['created_at', 'actor_username', 'actor_type', 'action', 'resource', 'resource_id', 'request_id'],
}

const label = (k: string, fallback?: string) => def.value?.fields.find((f) => f.key === k)?.label || fallback || k
const no = computed(() => MODULE_INDEX[resource.value] || '··')
const filterFields = computed(() => {
  const enabled = def.value?.filters || []
  return enabled.map((key) => {
    const short = key.split('.').pop() as string
    const field = def.value?.fields.find((f) => f.key === key) || def.value?.fields.find((f) => f.key === short)
    return { key, short, label: field?.label || short, type: field?.type || 'text', field }
  })
})
const columns = computed<FieldDef[]>(() => {
  const keys = COLUMNS[resource.value] || (def.value?.fields || []).map((f) => f.key)
  return keys.map((k) => def.value?.fields.find((f) => f.key === k)).filter(Boolean) as FieldDef[]
})
const writeFields = computed(() => (def.value?.fields || []).filter((f) => f.write))
const canCreate = computed(() => Boolean(def.value?.can_create))
const canEdit = computed(() => Boolean(def.value?.can_edit) && writeFields.value.length > 0)
const canDelete = computed(() => Boolean(def.value?.can_delete))
const canAdjust = computed(() => Boolean(def.value?.can_adjust))
const createLabel = computed(() => {
  const m: Record<string, string> = {
    products: '新增商品', brands: '新增品牌', ingredients: '新增成分', knowledge: '新增知识文档',
    models: '新增模型', questionnaires: '新建问卷版本', coupons: '新建优惠券', partners: '新增合作线索', content: '新建内容草稿',
  }
  return m[resource.value] || '新增记录'
})
const emptyText = computed(() => loading.value ? '' : '暂无记录，尝试调整筛选条件')

// ------------------------------------------------------------ option dictionaries
const FILTER_OPTIONS: Record<string, Option[]> = {
  canonical_group: [
    'amino_acid_surfactant', 'sulfate', 'silicone', 'alcohol', 'fragrance', 'essential_oil', 'menthol',
    'hydrating', 'soothing', 'plant_oil', 'ceramide', 'panthenol', 'niacinamide', 'caffeine', 'zinc_pca',
    'salicylic_acid', 'hydrolyzed_protein', 'tea_extract', 'oct', 'preservative',
  ].map((x) => ({ label: x, value: x })),
  'audit.action': [
    'ops.settings.update', 'ops.products.create', 'ops.products.update', 'ops.knowledge.update', 'ops.knowledge.create',
    'ops.knowledge.revectorize', 'ops.questionnaires.create', 'ops.questionnaires.update', 'ops.questionnaires.clone',
    'ops.questionnaires.publish', 'ops.questionnaires.delete', 'ops.content.review', 'ops.reco.update', 'ops.points.adjust',
    'admin.auth.login', 'ops.assistant.generate',
  ].map((x) => ({ label: x, value: x })),
  'audit.resource': ['settings', 'products', 'knowledge', 'questionnaires', 'reco', 'content', 'points', 'reports', 'feedback', 'users', 'assistant', 'auth'].map((x) => ({ label: x, value: x })),
}

function optionsFor(field: FieldDef | undefined, res = resource.value): Option[] {
  if (!field) return []
  if (field.type === 'boolean') return [{ label: '是', value: 'true' }, { label: '否', value: 'false' }]
  if (field.key === 'brand_code' && dynamic.brands?.length) {
    return dynamic.brands.filter((b) => b.code).map((b) => ({ label: `${b.name} · ${b.code}`, value: b.code }))
  }
  if (field.key === 'model_key' && res === 'agents') {
    return [{ label: '跟随全局默认模型', value: '' }, ...(dynamic.models || []).map((m) => ({ label: `${m.display_name} · ${m.model_key}`, value: m.model_key }))]
  }
  // The backend catalog is the single source of truth for controlled enums.
  // OPTIONS below is only a small fallback for free-text filter columns.
  return field.options || FILTER_OPTIONS[`${res}.${field.key}`] || FILTER_OPTIONS[field.key] || []
}

function statusOptions(res: string, key: string): Option[] {
  const short = key.split('.').pop() as string
  const field = def.value?.fields.find((f) => f.key === key) || def.value?.fields.find((f) => f.key === short)
  if (field?.type === 'boolean') return [{ label: '是', value: 'true' }, { label: '否', value: 'false' }]
  if (short === 'is_default') return [{ label: '默认', value: 'true' }, { label: '非默认', value: 'false' }]
  if (short === 'is_estimated') return [{ label: '估算费用', value: 'true' }, { label: '真实计费', value: 'false' }]
  if (short === 'enabled' && res === 'models') return [{ label: '启用', value: 'true' }, { label: '停用', value: 'false' }]
  if (short === 'enabled' && res === 'agents') return [{ label: '启用', value: 'true' }, { label: '停用', value: 'false' }]
  return optionsFor(field, res)
}

// ------------------------------------------------------------ list & filters
function buildParams() {
  const params: Record<string, any> = { page: page.value, page_size: pageSize.value }
  if (q.value.trim()) params.q = q.value.trim()
  for (const ff of filterFields.value) {
    const v = filters[ff.key]
    if (v !== '' && v !== null && v !== undefined) params[ff.key] = v
  }
  return params
}

async function load() {
  if (!def.value) return
  loading.value = true
  loadError.value = ''
  try {
    const data = await listResource(resource.value, buildParams())
    rows.value = data.items || []
    total.value = Number(data.total || 0)
  } catch (e: any) {
    rows.value = []
    total.value = 0
    loadError.value = e?.message || '加载失败'
    ElMessage.error(loadError.value)
  } finally {
    loading.value = false
  }
}

async function loadLookups(res: string) {
  try {
    if (res === 'products') {
      const d = await listResource('brands', { page: 1, page_size: 100 })
      dynamic.brands = d.items || []
    } else if (res === 'agents') {
      const d = await listResource('models', { page: 1, page_size: 100 })
      dynamic.models = d.items || []
    }
  } catch { /* 字典加载失败不阻断主列表 */ }
}

function resetFromRoute() {
  for (const k of Object.keys(filters)) delete filters[k]
  for (const ff of filterFields.value) filters[ff.key] = ''
  q.value = typeof route.query.q === 'string' ? route.query.q : ''
  for (const ff of filterFields.value) {
    const raw = route.query[ff.key] ?? route.query[ff.short]
    if (typeof raw === 'string' && raw) filters[ff.key] = raw
  }
}

async function initResource() {
  await ops.ensureCatalog()
  resetFromRoute()
  page.value = 1
  await loadLookups(resource.value)
  await load()
}
watch(resource, () => { initResource() }, { immediate: true })

function search() { page.value = 1; load() }
function resetFilters() {
  q.value = ''
  for (const ff of filterFields.value) filters[ff.key] = ''
  page.value = 1
  load()
}
function onPage(p: number) { page.value = p; load() }
function onSize(s: number) { pageSize.value = s; page.value = 1; load() }

// ------------------------------------------------------------ display helpers
function rowKey(row: Row): string | number {
  if (resource.value === 'agents') return row.agent_key
  if (resource.value === 'settings') return row.key
  if (resource.value === 'points' || resource.value === 'memberships') return row.user_id
  return row.id
}
function isMoneyColumn(f: FieldDef) {
  return resource.value === 'products' && f.key === 'price_cents'
}
function isMoneyField(f: FieldDef) {
  return (f.key === 'price_cents' || f.key === 'amount_cents' || f.key === 'min_spend_cents')
}
function columnMinWidth(f: FieldDef) {
  if (f.width) return Math.max(90, Math.round(f.width / 3))
  if (f.type === 'datetime') return 162
  if (['id', 'analysis_id', 'user_id', 'resource_id', 'request_id', 'agent_key'].includes(f.key)) return 155
  if (f.key === 'name' || f.key === 'title' || f.key === 'display_name') return 190
  if (f.key === 'action' || f.key === 'request_id') return 200
  if (f.type === 'json' || f.type === 'textarea') return 200
  if (f.type === 'tags') return 170
  return 126
}
function compact(v: any): string {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'object') {
    const s = JSON.stringify(v)
    return s.length > 64 ? s.slice(0, 64) + '…' : s
  }
  const s = String(v)
  return s.length > 72 ? s.slice(0, 72) + '…' : s
}
function pretty(v: any): string {
  if (v === null || v === undefined) return '—'
  return typeof v === 'object' ? JSON.stringify(v, null, 2) : String(v)
}
function displayText(f: FieldDef, v: any): string {
  if (v === null || v === undefined || v === '') return '—'
  if (f.type === 'select' || f.type === 'text') {
    const hit = optionsFor(f).find((o) => String(o.value) === String(v))
    if (hit) return hit.label
  }
  return String(v)
}
function statusSelectValue(f: FieldDef, v: any): string {
  const hit = optionsFor(f).find((o) => String(o.value) === String(v))
  return hit ? hit.label : statusLabel(String(v ?? ''))
}
function filterHasOptions(ff: { key: string }): boolean {
  return statusOptions(resource.value, ff.key).length > 0
}
function isNegativeStatus(v: any) {
  return ['failed', 'rejected', 'disabled', 'closed', 'cancelled', 'banned', 'expired', 'offline', 'high', 'pending_review'].includes(String(v))
}
function isPositiveStatus(v: any) {
  return ['active', 'approved', 'published', 'completed', 'resolved', 'replied', 'done', 'enabled', 'official'].includes(String(v))
}
function tagsOf(v: any): string[] {
  if (Array.isArray(v)) return v.map(String)
  if (v === null || v === undefined || v === '') return []
  return String(v).split(/[,，、]/).filter(Boolean)
}
function inputStep(f: FieldDef) {
  if (isMoneyField(f)) return 100
  if (f.key.includes('price') || f.key === 'ph_value' || f.key === 'similarity_threshold') return 0.01
  return 1
}
function inputPrecision(f: FieldDef) {
  if (isMoneyField(f)) return 0
  if (f.key.includes('price') || f.key === 'ph_value') return 4
  if (f.key === 'similarity_threshold') return 2
  return 0
}

// ------------------------------------------------------------ detail drawer
const detailVisible = ref(false)
const detailRow = ref<Row>({})
async function openDetail(row: Row) {
  detailRow.value = { ...row }
  detailVisible.value = true
  try {
    const full = await getResource(resource.value, rowKey(row))
    if (full && typeof full === 'object') detailRow.value = { ...row, ...full }
  } catch { /* 列表行本身也可用于展示 */ }
}
function detailSpan(f: FieldDef) {
  return f.type === 'json' || f.type === 'textarea' || ['id', 'analysis_id', 'user_id', 'request_id', 'doc_uid'].includes(f.key) ? 2 : 1
}

// ------------------------------------------------------------ editor
const editorVisible = ref(false)
const editingId = ref<string | number | null>(null)
const editorMode = ref<'create' | 'edit'>('create')
const editorForm = reactive<Record<string, any>>({})
const jsonDrafts = reactive<Record<string, string>>({})
const editorTitle = computed(() => `${editorMode.value === 'create' ? createLabel.value : '编辑' + (def.value?.label || '')}`)
const editFields = computed(() => writeFields.value)

function defaultValues(res: string): Record<string, any> {
  if (res === 'products') return {
    category: 'shampoo', review_status: 'pending', is_active: false,
    target_hair_types: [], target_scalp_types: [], efficacy_tags: [], free_from: [], cautions_tags: [], price_cents: undefined,
  }
  if (res === 'brands') return { status: 'active', sort_order: 0 }
  if (res === 'ingredients') return { status: 'active', risk_level: 'unknown', functions: [], safety_flags: [] }
  if (res === 'knowledge') return { kb_code: 'scalp_hair', review_status: 'pending', is_active: true, tags: [] }
  if (res === 'models') return {
    modality: 'text', currency: 'CNY', enabled: true, is_default: false, is_estimated: true, price_source: 'estimated',
    input_price_per_million: 0, output_price_per_million: 0, image_price_per_call: 0, embedding_price_per_million: 0,
  }
  if (res === 'questionnaires') return { status: 'draft', fields: [] }
  if (res === 'coupons') return { coupon_type: 'cash', status: 'active', amount_cents: 0, min_spend_cents: 0, valid_days: 30, stock: 100, sort_order: 0 }
  if (res === 'partners') return { partner_type: 'brand', status: 'lead', stage: '' }
  if (res === 'content') return { content_type: 'article', channel: 'in_app' }
  return {}
}

function fillEditor(row: Row | null, res: string) {
  for (const k of Object.keys(editorForm)) delete editorForm[k]
  for (const k of Object.keys(jsonDrafts)) delete jsonDrafts[k]
  const defaults = defaultValues(res)
  for (const f of editFields.value) {
    let v = row ? row[f.key] : defaults[f.key]
    if (v === undefined && f.type === 'tags') v = []
    if (v === undefined && f.type === 'boolean') v = false
    if (f.type === 'json') {
      jsonDrafts[f.key] = JSON.stringify(v ?? (f.key === 'weights' || f.key === 'diversity' ? {} : f.key === 'fields' ? [] : null), null, 2)
      editorForm[f.key] = ''
    } else if (f.type === 'datetime') {
      editorForm[f.key] = v ? localDateString(v) : ''
    } else if (f.type === 'tags') {
      editorForm[f.key] = Array.isArray(v) ? [...v] : tagsOf(v)
    } else if (f.type === 'boolean') {
      editorForm[f.key] = Boolean(v)
    } else if (v === undefined || v === null) {
      editorForm[f.key] = undefined
    } else {
      editorForm[f.key] = v
    }
  }
}

function localDateString(v: any): string {
  const d = new Date(String(v))
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

async function openCreate() {
  editorMode.value = 'create'
  editingId.value = null
  fillEditor(null, resource.value)
  editorVisible.value = true
  if (resource.value === 'questionnaires') {
    try {
      const d = await listResource('questionnaires', { page: 1, page_size: 100 })
      const current = (d.items || []).find((x: Row) => x.is_current) || (d.items || [])[0]
      if (current?.fields && editFields.value.some((f) => f.key === 'fields')) {
        jsonDrafts.fields = JSON.stringify(current.fields, null, 2)
      }
    } catch { /* 无历史问卷时由管理员自行填写字段定义 */ }
  }
}

function openEdit(row: Row) {
  editorMode.value = 'edit'
  editingId.value = rowKey(row)
  fillEditor(row, resource.value)
  editorVisible.value = true
}

function requiredMissing(f: FieldDef): boolean {
  if (f.type === 'json') {
    const s = (jsonDrafts[f.key] || '').trim()
    return Boolean(f.required) && (!s || s === 'null')
  }
  const v = editorForm[f.key]
  if (Array.isArray(v)) return Boolean(f.required) && v.length === 0
  return Boolean(f.required) && (v === '' || v === null || v === undefined)
}

function buildPayload(): Row | null {
  const payload: Row = {}
  for (const f of editFields.value) {
    if (requiredMissing(f)) {
      ElMessage.warning(`请填写「${f.label}」`)
      return null
    }
    if (f.type === 'json') {
      const raw = (jsonDrafts[f.key] || '').trim()
      if (!raw) { payload[f.key] = null; continue }
      try { payload[f.key] = JSON.parse(raw) }
      catch (e: any) {
        ElMessage.error(`「${f.label}」不是合法 JSON：${e.message}`)
        return null
      }
    } else if (f.type === 'datetime') {
      const v = editorForm[f.key]
      if (!v) payload[f.key] = null
      else {
        const d = new Date(String(v).replace(' ', 'T'))
        payload[f.key] = Number.isNaN(d.getTime()) ? String(v) : d.toISOString()
      }
    } else if (f.type === 'tags') {
      payload[f.key] = Array.isArray(editorForm[f.key]) ? editorForm[f.key] : tagsOf(editorForm[f.key])
    } else if (f.type === 'number') {
      payload[f.key] = editorForm[f.key] === '' || editorForm[f.key] === undefined ? null : editorForm[f.key]
    } else if (f.type === 'boolean') {
      payload[f.key] = Boolean(editorForm[f.key])
    } else {
      payload[f.key] = editorForm[f.key] === undefined ? '' : editorForm[f.key]
    }
  }
  return payload
}

async function saveEditor() {
  const payload = buildPayload()
  if (!payload) return
  // Settings are updated atomically as a key/value map; the dedicated
  // endpoint never accepts the generic row form ({value, description}).
  const requestPayload = resource.value === 'settings' && editorMode.value === 'edit'
    ? { values: { [String(editingId.value)]: payload.value } }
    : payload
  saving.value = true
  try {
    let result: any
    if (editorMode.value === 'create') result = await createResource(resource.value, requestPayload)
    else result = await updateResource(resource.value, editingId.value as any, requestPayload)
    editorVisible.value = false
    ElMessage.success(editorMode.value === 'create' ? '已创建，并写入操作审计' : '已保存，并写入操作审计')
    await load()
    inspectActionResult(result)
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    saving.value = false
  }
}

function jsonRows(f: FieldDef) {
  if (f.key === 'fields') return 18
  if (f.key === 'weights') return 12
  if (f.key === 'diversity') return 8
  if (f.key === 'value') return 4
  return 12
}

// ------------------------------------------------------------ custom operations
const resultVisible = ref(false)
const resultTitle = ref('操作结果')
const resultJson = ref('')
const resultSummary = ref<Row>({})
function showJson(title: string, obj: any, summary: Row = {}) {
  resultTitle.value = title
  resultJson.value = JSON.stringify(obj, null, 2)
  resultSummary.value = summary
  resultVisible.value = true
}
function inspectActionResult(result: any) {
  if (!result || typeof result !== 'object') return
  if (result.reindex) {
    showReindex(result.reindex, '知识向量化与检索验证')
  } else if (result.sync) {
    ElMessage.info(`商品索引已同步：${result.sync.chunks ?? result.sync.indexed ?? result.sync.total ?? '完成'}`)
  }
}
function showReindex(data: any, title = '知识向量化与检索验证') {
  const v = data?.verification || {}
  const summary: Row = {
    title: resource.value === 'knowledge' ? '重建分块' : '索引结果',
    chunks: data?.chunks ?? '—', embedding: data?.embedding?.model || data?.embedding?.provider || '未配置', 
    embedding_dim: data?.embedding?.dimension ?? data?.embedding?.dimensions ?? '—',
    rebuild: data?.index?.cache_invalidated ? '已刷新语义索引缓存' : (data?.index ? '已重建' : '—'),
    verify: v.performed ? (v.hit ? '检索命中' : '未命中') : (v.reason || '未执行'),
    hit: v.performed ? (v.hit ? '是' : '否') : '—', mode: v.mode || '—',
    returned: v.returned ?? '—', query: v.query || '—',
    top: (v.top || []).map((t: any) => `${t.doc_uid} · ${t.title}`).join('；') || '—',
  }
  showJson(title, data, summary)
}

async function revectorize(row: Row) {
  try {
    await ElMessageBox.confirm(
      `将删除「${row.title}」的旧分块并重新向量化，随后执行一次检索验证。是否继续？`,
      '重建知识索引', { type: 'warning', confirmButtonText: '重新向量化', cancelButtonText: '取消' }
    )
    const res = await revectorizeKnowledge(row.id)
    showReindex(res)
    await load()
  } catch (e: any) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(e?.message || '重新向量化失败')
  }
}

async function publishQuestionnaireRow(row: Row) {
  try {
    await ElMessageBox.confirm(
      `发布 ${row.version_tag} 后，旧版本将归档；用户端新的发质检测将使用此版本。是否继续？`,
      '发布问卷版本', { type: 'warning', confirmButtonText: '确认发布', cancelButtonText: '取消' }
    )
    const res = await publishQuestionnaire(row.id)
    ElMessage.success(`已发布 ${res.version_tag || row.version_tag}，新检测将使用最新问卷`)
    showJson('问卷发布回执', res, { version_tag: res.version_tag || row.version_tag, active_public_version: res.active_public_version || res.version_tag || row.version_tag, status: res.status || 'published' })
    await load()
  } catch (e: any) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(e?.message || '发布失败')
  }
}

async function cloneQuestionnaireRow(row: Row) {
  try {
    await ElMessageBox.confirm(
      `将以 ${row.version_tag} 为基准创建一份新的草稿，当前生效版本保持不变。是否继续？`,
      '创建下一问卷草稿', { type: 'info', confirmButtonText: '创建草稿', cancelButtonText: '取消' }
    )
    const res = await cloneQuestionnaire(row.id)
    ElMessage.success(`已创建草稿 ${res.version_tag}，请编辑并发布`)
    await load()
  } catch (e: any) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(e?.message || '克隆问卷失败')
  }
}

// points
const pointVisible = ref(false)
const pointRow = ref<Row>({})
const pointForm = reactive({ amount: 10, note: '' })
const pointSubmitting = ref(false)
const ledgerVisible = ref(false)
const ledgerLoading = ref(false)
const ledgerRows = ref<Row[]>([])
const ledgerTotal = ref(0)
const ledgerTitle = ref('')
function openPoints(row: Row) {
  pointRow.value = row
  pointForm.amount = 10
  pointForm.note = ''
  pointVisible.value = true
}
async function submitPoints() {
  if (!Number.isInteger(pointForm.amount) || pointForm.amount === 0) {
    ElMessage.warning('调整数量必须是非零整数，可为负数扣减')
    return
  }
  if (Number(pointRow.value.balance || 0) + pointForm.amount < 0) {
    ElMessage.warning('调整后余额不能为负')
    return
  }
  pointSubmitting.value = true
  try {
    const res = await adjustPoints(String(pointRow.value.user_id), pointForm.amount, pointForm.note.trim() || '管理员调整')
    ElMessage.success(`已调整 ${res.amount > 0 ? '+' : ''}${res.amount} 蜜豆，调整后余额 ${res.balance}`)
    pointVisible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(e?.message || '蜜豆调整失败')
  } finally {
    pointSubmitting.value = false
  }
}
async function openLedger(row: Row) {
  ledgerTitle.value = `${row.nickname || row.username || shortId(row.user_id)} · 蜜豆流水`
  ledgerRows.value = []
  ledgerVisible.value = true
  ledgerLoading.value = true
  try {
    const res = await pointLedger(String(row.user_id), 1, 50)
    ledgerRows.value = res.items || []
    ledgerTotal.value = Number(res.total || 0)
  } catch (e: any) {
    ElMessage.error(e?.message || '流水加载失败')
  } finally {
    ledgerLoading.value = false
  }
}

// content review
const reviewVisible = ref(false)
const reviewRow = ref<Row>({})
const reviewForm = reactive({ action: 'approve', note: '' })
const reviewSubmitting = ref(false)
const reviewActions = computed<Option[]>(() => {
  const s = String(reviewRow.value.status || '')
  if (s === 'pending_review' || s === 'draft') return [{ label: '审核通过', value: 'approve' }, { label: '驳回', value: 'reject' }]
  if (s === 'approved') return [{ label: '发布上线', value: 'publish' }, { label: '驳回', value: 'reject' }]
  if (s === 'rejected') return [{ label: '重新通过', value: 'approve' }]
  if (s === 'published') return [{ label: '下线', value: 'offline' }]
  if (s === 'offline') return [{ label: '重新发布', value: 'publish' }]
  return [{ label: '审核通过', value: 'approve' }, { label: '驳回', value: 'reject' }, { label: '发布上线', value: 'publish' }, { label: '下线', value: 'offline' }]
})
function openReview(row: Row) {
  reviewRow.value = row
  reviewForm.action = reviewActions.value[0]?.value || 'approve'
  reviewForm.note = ''
  reviewVisible.value = true
}
async function submitReview() {
  reviewSubmitting.value = true
  try {
    const res = await reviewContent(String(reviewRow.value.id), reviewForm.action, reviewForm.note.trim())
    ElMessage.success(`内容已变更为「${statusLabel(res.status)}」`)
    reviewVisible.value = false
    await load()
  } catch (e: any) {
    ElMessage.error(e?.message || '审核操作失败')
  } finally {
    reviewSubmitting.value = false
  }
}

// common delete
async function removeRow(row: Row) {
  const key = rowKey(row)
  const name = row.title || row.name || row.display_name || row.inci_name || row.code || key
  try {
    await ElMessageBox.confirm(`删除「${name}」后不可恢复，同时会记录审计日志。是否继续？`, '删除确认', {
      type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger',
    })
    await deleteResource(resource.value, key)
    ElMessage.success('已删除并记录审计')
    if (rows.value.length === 1 && page.value > 1) page.value -= 1
    await load()
  } catch (e: any) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(e?.message || '删除失败')
  }
}

const actionWidth = computed(() => {
  let w = 132
  if (resource.value === 'knowledge' || resource.value === 'questionnaires') w = 248
  if (resource.value === 'points') w = 162
  if (resource.value === 'content') w = 228
  return w
})

function isActionableRow(row: Row): boolean {
  if (resource.value === 'questionnaires') return row.status === 'draft' && !row.is_current
  return true
}

function canEditRow(row: Row): boolean {
  if (!canEdit.value) return false
  if (resource.value === 'questionnaires') return row.status === 'draft' && !row.is_current
  return true
}

function detailText(f: FieldDef, v: any) {
  if (v === null || v === undefined || v === '') return '—'
  if (f.type === 'json') return pretty(v)
  if (f.type === 'select' || f.type === 'text') return displayText(f, v)
  return String(v)
}
</script>

<template>
  <div v-if="def" class="page resource-page">
    <header class="page-head">
      <div>
        <div class="eyebrow">OPERATIONS / {{ no }} · {{ resource.toUpperCase() }}</div>
        <h1>{{ def.label }}</h1>
        <p>{{ def.description }} <span class="head-divider">/</span> 共 <b>{{ total }}</b> 条记录</p>
      </div>
      <div class="head-actions">
        <el-button plain @click="load"><el-icon><Refresh /></el-icon>刷新</el-button>
        <el-button v-if="canCreate" type="primary" class="btn-forest" @click="openCreate"><el-icon><Plus /></el-icon>{{ createLabel }}</el-button>
      </div>
    </header>

    <section class="data-card">
      <div class="toolbar">
        <el-input v-if="def.search?.length" v-model="q" class="toolbar-search" clearable placeholder="输入关键词搜索…" @keyup.enter="search" @clear="search">
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <div class="toolbar-filters">
          <template v-for="ff in filterFields" :key="ff.key">
            <el-input
              v-if="!filterHasOptions(ff)" v-model="filters[ff.key]" clearable :placeholder="`按${ff.label}筛选`"
              class="toolbar-filter" @keyup.enter="search" @clear="search"
            />
            <el-select
              v-else v-model="filters[ff.key]" clearable filterable allow-create
              :placeholder="`全部${ff.label}`" class="toolbar-filter" @change="search"
            >
              <el-option v-for="o in statusOptions(resource, ff.key)" :key="String(o.value)" :label="o.label" :value="o.value" />
            </el-select>
          </template>
        </div>
        <div class="toolbar-actions">
          <el-button v-if="def.search?.length || filterFields.length" plain @click="resetFilters">重置</el-button>
          <el-button v-if="def.search?.length || filterFields.length" type="primary" class="btn-forest" @click="search">查询</el-button>
        </div>
      </div>

      <div v-if="resource === 'audit'" class="table-note"><el-icon><Lock /></el-icon> 审计日志为只读记录，每次管理员登录与关键写操作都会留痕；接口与请求标识可用于问题追溯。</div>
      <div v-if="resource === 'knowledge'" class="table-note"><el-icon><InfoFilled /></el-icon> 编辑保存后系统会自动重建该文档的分块、Embedding 与索引并执行检索验证；仅审核通过且启用的知识会进入检索召回。</div>
      <div v-if="resource === 'reco'" class="table-note"><el-icon><InfoFilled /></el-icon> 保存推荐策略会生成新的规则版本，后续新推荐任务按最新规则版本执行；权重修改请保持各维均为非负数字。</div>
      <div v-if="resource === 'content'" class="table-note"><el-icon><MagicStick /></el-icon> 小蜜生成的营销草稿默认处于「待审核」；只有人工审核通过后才能发布，已发布内容可随时下线。</div>

      <el-alert v-if="loadError" :title="loadError" type="error" show-icon :closable="false" class="load-alert">
        <template #default><el-button size="small" text type="primary" @click="load">重新加载</el-button></template>
      </el-alert>

      <el-table v-loading="loading" :data="rows" :empty-text="emptyText" row-class-name="data-row">
        <el-table-column
          v-for="f in columns" :key="f.key" :prop="f.key" :label="f.label"
          :min-width="columnMinWidth(f)" show-overflow-tooltip
        >
          <template #default="{ row }">
            <template v-if="f.type === 'boolean'">
              <span class="bool-cell" :class="row[f.key] ? 'is-true' : 'is-false'"><i></i>{{ row[f.key] ? '是' : '否' }}</span>
            </template>
            <template v-else-if="f.type === 'tags'">
              <div class="tag-cell">
                <span v-for="t in tagsOf(row[f.key]).slice(0, 2)" :key="t" class="mini-tag">{{ t }}</span>
                <span v-if="tagsOf(row[f.key]).length > 2" class="mini-more">+{{ tagsOf(row[f.key]).length - 2 }}</span>
                <span v-if="!tagsOf(row[f.key]).length" class="muted">—</span>
              </div>
            </template>
            <template v-else-if="f.type === 'select'">
              <span class="op-pill" :class="isPositiveStatus(row[f.key]) ? 'is-good' : isNegativeStatus(row[f.key]) ? 'is-warn' : 'is-neutral'">
                {{ statusSelectValue(f, row[f.key]) }}
              </span>
            </template>
            <template v-else-if="f.type === 'datetime'">
              <span class="datetime-cell">{{ row[f.key] ? fmtDateTime(row[f.key]) : '—' }}</span>
            </template>
            <template v-else-if="f.type === 'date'">
              <span>{{ row[f.key] ? fmtDate(row[f.key]) : '—' }}</span>
            </template>
            <template v-else-if="f.type === 'json'">
              <code class="json-chip" :title="pretty(row[f.key])">{{ compact(row[f.key]) }}</code>
            </template>
            <template v-else-if="isMoneyColumn(f)">
              <span class="money-cell">{{ cents(row[f.key]) }}</span>
            </template>
            <template v-else-if="f.key === 'name' || f.key === 'title' || f.key === 'display_name'">
              <span class="primary-cell">{{ compact(row[f.key]) }}</span>
            </template>
            <template v-else-if="f.key === 'id' || f.key === 'analysis_id' || f.key === 'user_id' || f.key === 'resource_id' || f.key === 'request_id'">
              <code class="id-cell" :title="String(row[f.key] ?? '')">{{ shortId(row[f.key], f.key === 'request_id' ? 10 : 12) }}</code>
            </template>
            <template v-else-if="f.type === 'textarea'">
              <span class="content-cell">{{ compact(row[f.key]) }}</span>
            </template>
            <template v-else>
              <span>{{ displayText(f, row[f.key]) }}</span>
            </template>
          </template>
        </el-table-column>

        <el-table-column label="操作" :width="actionWidth" fixed="right" align="left">
          <template #default="{ row }">
            <div class="row-actions">
              <el-button link type="primary" size="small" @click="openDetail(row)">详情</el-button>
              <template v-if="resource === 'knowledge'">
              <el-button v-if="canEditRow(row)" link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
              <el-button v-if="canEdit" link type="success" size="small" @click="revectorize(row)">重建索引</el-button>
              <el-button v-if="canDelete" link type="danger" size="small" @click="removeRow(row)">删除</el-button>
            </template>
            <template v-else-if="resource === 'questionnaires'">
                <el-button v-if="canEditRow(row)" link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
                <el-button v-if="isActionableRow(row) && canEdit" link type="success" size="small" @click="publishQuestionnaireRow(row)">发布版本</el-button>
                <el-button v-if="canCreate && row.status !== 'draft'" link type="primary" size="small" @click="cloneQuestionnaireRow(row)">克隆为新草稿</el-button>
                <el-button v-if="isActionableRow(row) && canDelete" link type="danger" size="small" @click="removeRow(row)">删除</el-button>
              </template>
              <template v-else-if="resource === 'points'">
                <el-button v-if="canAdjust" link type="primary" size="small" @click="openPoints(row)">调整蜜豆</el-button>
                <el-button link type="primary" size="small" @click="openLedger(row)">流水</el-button>
              </template>
              <template v-else-if="resource === 'content'">
                <el-button v-if="canEdit" link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
                <el-button v-if="canEdit" link type="success" size="small" @click="openReview(row)">审核</el-button>
                <el-button v-if="canDelete" link type="danger" size="small" @click="removeRow(row)">删除</el-button>
              </template>
              <template v-else>
                <el-button v-if="canEdit" link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
                <el-button v-if="canDelete" link type="danger" size="small" @click="removeRow(row)">删除</el-button>
              </template>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-row">
        <span class="pagination-info">第 {{ total ? ((page - 1) * pageSize + 1) : 0 }}–{{ Math.min(page * pageSize, total) }} 条，共 {{ total }} 条</span>
        <el-pagination
          :current-page="page" :page-size="pageSize" :total="total" :page-sizes="[10, 20, 50, 100]"
          layout="sizes, prev, pager, next, jumper" background @current-change="onPage" @size-change="onSize"
        />
      </div>
    </section>

    <!-- detail drawer -->
    <el-drawer v-model="detailVisible" :title="`${def.label} · 详情`" size="580px" class="detail-drawer">
      <div class="detail-top">
        <span class="eyebrow">RECORD #{{ shortId(rowKey(detailRow), 14) }}</span>
        <el-button v-if="canEditRow(detailRow)" type="primary" plain size="small" @click="detailVisible = false; openEdit(detailRow)">编辑此记录</el-button>
      </div>
      <el-descriptions :column="2" border>
        <el-descriptions-item v-for="f in def.fields" :key="f.key" :label="f.label" :span="detailSpan(f)">
          <pre v-if="f.type === 'json'" class="detail-pre">{{ pretty(detailRow[f.key]) }}</pre>
          <div v-else-if="f.type === 'textarea'" class="detail-text">{{ detailRow[f.key] || '—' }}</div>
          <div v-else-if="f.type === 'tags'" class="tag-cell wrap">
            <span v-for="t in tagsOf(detailRow[f.key])" :key="t" class="mini-tag">{{ t }}</span>
            <span v-if="!tagsOf(detailRow[f.key]).length" class="muted">—</span>
          </div>
          <span v-else>{{ detailText(f, detailRow[f.key]) }}</span>
        </el-descriptions-item>
      </el-descriptions>
    </el-drawer>

    <!-- create / edit -->
    <el-dialog v-model="editorVisible" :title="editorTitle" width="780px" top="6vh" destroy-on-close class="editor-dialog">
      <div class="editor-hint">
        <el-icon><InfoFilled /></el-icon>
        <span>带 <b>*</b> 为必填项；JSON 会自动校验格式，标签字段输入后按回车即可添加。保存会立即写入数据库并记录审计。</span>
      </div>
      <el-form label-position="top" class="editor-form" @submit.prevent>
        <div class="editor-grid">
          <el-form-item
            v-for="f in editFields" :key="f.key" :label="f.label" :required="f.required"
            :class="{ 'is-wide': f.type === 'textarea' || f.type === 'json' }"
          >
            <el-input-number
              v-if="f.type === 'number'" v-model="editorForm[f.key]" :step="inputStep(f)" :precision="inputPrecision(f)"
              controls-position="right" class="full-control"
            />
            <el-switch v-else-if="f.type === 'boolean'" v-model="editorForm[f.key]" active-text="是" inactive-text="否" inline-prompt />
            <el-date-picker
              v-else-if="f.type === 'datetime'" v-model="editorForm[f.key]" type="datetime" value-format="YYYY-MM-DD HH:mm:ss"
              placeholder="选择日期与时间" class="full-control"
            />
            <el-date-picker
              v-else-if="f.type === 'date'" v-model="editorForm[f.key]" type="date" value-format="YYYY-MM-DD"
              placeholder="选择日期" class="full-control"
            />
            <el-select
              v-else-if="f.type === 'select'" v-model="editorForm[f.key]" filterable :allow-create="optionsFor(f).length === 0" default-first-option clearable
              placeholder="请选择或输入" class="full-control"
            >
              <el-option v-for="o in optionsFor(f)" :key="String(o.value)" :label="o.label" :value="o.value" />
            </el-select>
            <el-select
              v-else-if="f.type === 'tags'" v-model="editorForm[f.key]" multiple filterable allow-create default-first-option
              placeholder="选择或输入后回车添加" class="full-control tag-select"
            >
              <el-option v-for="o in optionsFor(f)" :key="String(o.value)" :label="o.label" :value="o.value" />
            </el-select>
            <el-input
              v-else-if="f.type === 'json'" v-model="jsonDrafts[f.key]" type="textarea" :rows="jsonRows(f)"
              class="code-input" spellcheck="false" placeholder="请输入合法 JSON"
            />
            <el-input
              v-else-if="f.type === 'textarea'" v-model="editorForm[f.key]" type="textarea"
              :rows="f.key === 'body' || f.key === 'content' || f.key === 'prompt_override' ? 7 : 3"
              :placeholder="`请输入${f.label}`"
            />
            <el-input v-else v-model="editorForm[f.key]" clearable :placeholder="isMoneyField(f) ? '按「分」填写，例如 6900 表示 ¥69.00' : `请输入${f.label}`" />
            <div v-if="isMoneyField(f)" class="field-help">录入单位为分（100 = ¥1.00），列表与用户端将显示为人民币价格。</div>
            <div v-if="f.key === 'weights'" class="field-help">权重维度：price_fit / scalp_fit / safety_fit / hair_type_fit / efficacy_match / ingredient_pref / evidence_quality / feedback_affinity / semantic_relevance。</div>
            <div v-if="f.key === 'fields'" class="field-help">数组元素格式：{`{"key":"字段标识","label":"展示名称","type":"single|multi|textarea","enabled":true,"required":true}`}；发布后新检测实时读取该版本。</div>
            <div v-if="f.key === 'value'" class="field-help">value 为 JSON 值：预算金额可填 50，品牌列表可填 []，阈值可填 80。</div>
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="editorVisible = false">取消</el-button>
          <el-button type="primary" class="btn-forest" :loading="saving" @click="saveEditor">{{ editorMode === 'create' ? '创建并保存' : '保存修改' }}</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- knowledge / action receipt -->
    <el-dialog v-model="resultVisible" :title="resultTitle" width="700px" class="result-dialog">
      <div v-if="resultSummary && Object.keys(resultSummary).length" class="receipt-summary">
        <div v-for="(v, k) in resultSummary" :key="k" class="receipt-item">
          <span>{{ k }}</span><b>{{ v }}</b>
        </div>
      </div>
      <pre class="result-pre">{{ resultJson }}</pre>
      <template #footer><el-button @click="resultVisible = false">关闭</el-button></template>
    </el-dialog>

    <!-- points adjust -->
    <el-dialog v-model="pointVisible" title="调整蜜豆积分" width="500px">
      <div class="point-user">
        <div class="avatar-dot">{{ (pointRow.nickname || pointRow.username || '用').slice(0, 1) }}</div>
        <div><b>{{ pointRow.nickname || pointRow.username || '用户' }}</b><span>{{ pointRow.username }} · 当前余额 <b class="honey-num">{{ pointRow.balance }}</b> 蜜豆</span></div>
      </div>
      <el-form label-position="top">
        <el-form-item label="调整数量（正数发放，负数扣减）" required>
          <el-input-number v-model="pointForm.amount" :step="10" :precision="0" controls-position="right" class="full-control" />
          <div class="quick-amounts">
            <el-button v-for="a in [10, 50, 100, -10, -50]" :key="a" size="small" plain @click="pointForm.amount = a">{{ a > 0 ? '+' : '' }}{{ a }}</el-button>
          </div>
        </el-form-item>
        <el-form-item label="调整原因（写入流水与审计）">
          <el-input v-model="pointForm.note" type="textarea" :rows="2" maxlength="200" show-word-limit placeholder="例如：活动补发 / 数据修正" />
        </el-form-item>
        <div class="balance-preview">调整后预计余额：<b class="honey-num">{{ Number(pointRow.balance || 0) + Number(pointForm.amount || 0) }}</b></div>
      </el-form>
      <template #footer>
        <el-button @click="pointVisible = false">取消</el-button>
        <el-button type="primary" class="btn-forest" :loading="pointSubmitting" @click="submitPoints">确认调整</el-button>
      </template>
    </el-dialog>

    <!-- points ledger -->
    <el-dialog v-model="ledgerVisible" :title="ledgerTitle" width="760px">
      <el-table v-loading="ledgerLoading" :data="ledgerRows" empty-text="暂无积分流水" max-height="440">
        <el-table-column label="时间" width="170"><template #default="{ row }">{{ fmtDateTime(row.created_at) }}</template></el-table-column>
        <el-table-column prop="title" label="说明" min-width="190" show-overflow-tooltip />
        <el-table-column label="变动" width="100"><template #default="{ row }"><b :class="Number(row.amount) >= 0 ? 'delta-plus' : 'delta-minus'">{{ Number(row.amount) > 0 ? '+' : '' }}{{ row.amount }}</b></template></el-table-column>
        <el-table-column prop="balance_after" label="变动后余额" width="110" />
        <el-table-column prop="entry_type" label="类型" width="120" />
      </el-table>
      <div class="pagination-info" style="margin-top: 12px">共 {{ ledgerTotal }} 条流水</div>
      <template #footer><el-button @click="ledgerVisible = false">关闭</el-button></template>
    </el-dialog>

    <!-- content review -->
    <el-dialog v-model="reviewVisible" title="内容审核" width="540px">
      <div class="review-preview">
        <span class="eyebrow">当前状态 · {{ statusLabel(reviewRow.status) }} / 来源 · {{ reviewRow.source === 'assistant' ? '小蜜 AI 草稿' : (reviewRow.source || '管理员') }}</span>
        <h3>{{ reviewRow.title }}</h3>
        <p v-if="reviewRow.summary">{{ reviewRow.summary }}</p>
      </div>
      <el-form label-position="top">
        <el-form-item label="审核动作" required>
          <el-radio-group v-model="reviewForm.action" class="review-actions">
            <el-radio-button v-for="a in reviewActions" :key="a.value" :value="a.value">{{ a.label }}</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="审核意见">
          <el-input v-model="reviewForm.note" type="textarea" :rows="3" maxlength="1000" show-word-limit placeholder="驳回时建议写明原因；发布时会保留审核人与审核意见" />
        </el-form-item>
        <el-alert v-if="reviewForm.action === 'publish'" type="warning" :closable="false" show-icon title="AI 生成内容必须经人工审核通过后才能发布；若当前为待审核，请先执行「审核通过」。" />
      </el-form>
      <template #footer>
        <el-button @click="reviewVisible = false">取消</el-button>
        <el-button type="primary" class="btn-forest" :loading="reviewSubmitting" @click="submitReview">确认执行</el-button>
      </template>
    </el-dialog>
  </div>

  <div v-else class="page">
    <el-skeleton :rows="9" animated />
  </div>
</template>

<style scoped lang="scss">
.resource-page { animation: rise .35s ease both; }
.head-actions { display: flex; gap: 10px; align-items: center; }
.head-divider { margin: 0 8px; color: var(--line-strong, #c8c3b4); }
.data-card {
  background: #fff; border: 1px solid var(--line, #e3ded0); border-radius: 18px; overflow: hidden;
  box-shadow: 0 12px 28px rgba(16, 35, 28, .05);
}
.toolbar { padding: 16px 18px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; border-bottom: 1px solid #efebdf; background: #fdfcf8; }
.toolbar-search { width: 270px; }
.toolbar-filters { display: flex; flex-wrap: wrap; gap: 8px; flex: 1; }
.toolbar-filter { width: 142px; }
.toolbar-actions { display: flex; gap: 8px; }
.table-note {
  display: flex; gap: 8px; align-items: flex-start; margin: 14px 18px 0; padding: 10px 13px; border-radius: 10px;
  background: #f7f5ec; border: 1px solid #eee7d4; color: #756949; font-size: 12.5px; line-height: 1.6;
  .el-icon { margin-top: 3px; color: #a37a2e; flex-shrink: 0; }
}
.load-alert { margin: 14px 18px 0; width: auto; }
.data-card :deep(.el-table) { --el-table-border-color: #efece3; --el-table-header-bg-color: #fbfaf6; --el-table-row-hover-bg-color: #fbf8ef; background: transparent; font-size: 13px; }
.data-card :deep(.el-table th.el-table__cell) { padding: 13px 0; color: #7c7c70; font-weight: 600; font-size: 12px; letter-spacing: .02em; background: #fbfaf6; }
.data-card :deep(.el-table td.el-table__cell) { padding: 12px 0; vertical-align: middle; }
.data-card :deep(.el-table .cell) { padding-left: 14px; padding-right: 14px; }
.data-card :deep(.el-table__inner-wrapper::before) { display: none; }
.data-card :deep(.el-table-fixed-column--right) { background: #fff; }
.data-card :deep(.el-table__row:hover .el-table-fixed-column--right) { background: #fbf8ef; }
.primary-cell { font-weight: 600; color: #1b3329; }
.id-cell { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11.5px; color: #5d7067; background: #f4f5ef; padding: 2px 6px; border-radius: 5px; }
.json-chip { display: inline-block; max-width: 100%; overflow: hidden; text-overflow: ellipsis; vertical-align: middle; white-space: nowrap; font-family: ui-monospace, monospace; font-size: 11.5px; color: #5a6a62; background: #f4f5ef; padding: 2px 6px; border-radius: 5px; }
.datetime-cell { font-variant-numeric: tabular-nums; color: #58685f; font-size: 12.5px; }
.money-cell { font-weight: 650; color: #183c2c; font-variant-numeric: tabular-nums; }
.content-cell { color: #4c5a53; }
.muted { color: #b3b7ae; }
.bool-cell { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; color: #7b827c; i { width: 6px; height: 6px; border-radius: 50%; background: #b8beb6; } &.is-true { color: #246148; i { background: #3e9c6f; box-shadow: 0 0 0 3px rgba(62,156,111,.12); } } }
.tag-cell { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; &.wrap { row-gap: 5px; } }
.mini-tag { display: inline-block; padding: 2px 7px; border-radius: 5px; background: #f0f1ea; color: #5e6d64; font-size: 11.5px; line-height: 1.5; }
.mini-more { color: #9a8a68; font-size: 11.5px; }
.op-pill {
  display: inline-flex; align-items: center; padding: 3px 9px; border-radius: 20px; font-size: 12px; line-height: 1.4; white-space: nowrap;
  &.is-good { background: #e9f4ed; color: #1e724f; }
  &.is-warn { background: #fbefe1; color: #a36121; }
  &.is-neutral { background: #eef1f4; color: #536878; }
}
.row-actions { display: flex; flex-wrap: wrap; gap: 2px 8px; align-items: center; }
.row-actions :deep(.el-button + .el-button) { margin-left: 0; }
.pagination-row { display: flex; justify-content: space-between; align-items: center; padding: 14px 18px; border-top: 1px solid #f0ecdf; flex-wrap: wrap; gap: 10px; }
.pagination-info { color: #8c8b7e; font-size: 12.5px; }
.pagination-row :deep(.el-pagination) { --el-pagination-button-bg-color: #f4f2ea; --el-pagination-hover-color: #a26e1b; }
.pagination-row :deep(.el-pagination.is-background .el-pager li.is-active) { background: #1d4434; color: #fff; }
.detail-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.detail-pre { margin: 0; font-family: ui-monospace, monospace; font-size: 11.5px; white-space: pre-wrap; word-break: break-word; line-height: 1.6; max-height: 320px; overflow-y: auto; color: #415249; }
.detail-text { white-space: pre-wrap; word-break: break-word; line-height: 1.7; max-height: 300px; overflow-y: auto; color: #35463e; }
.detail-drawer :deep(.el-descriptions__label) { width: 132px; background: #faf8f1; color: #817b6a; font-weight: 500; font-size: 12.5px; }
.detail-drawer :deep(.el-descriptions__content) { color: #1d332a; font-size: 13px; word-break: break-word; }
.editor-hint { display: flex; gap: 8px; align-items: flex-start; background: #f8f5e9; border: 1px solid #eee4ca; border-radius: 10px; padding: 10px 12px; color: #77653f; font-size: 12.5px; line-height: 1.6; margin-bottom: 16px; b { color: #b67b1e; } .el-icon { margin-top: 3px; flex-shrink: 0; } }
.editor-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 2px 18px; max-height: 62vh; overflow-y: auto; padding: 2px 6px 2px 2px; }
.editor-grid .el-form-item { margin-bottom: 15px; }
.editor-grid .is-wide { grid-column: 1 / -1; }
.full-control { width: 100%; }
.code-input :deep(textarea) { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12.5px; line-height: 1.6; background: #fbfbf7; color: #264236; }
.field-help { font-size: 11.5px; color: #969386; line-height: 1.55; margin-top: 5px; }
.receipt-summary { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 14px; }
.receipt-item { background: #f7f6ef; border: 1px solid #ece9db; border-radius: 9px; padding: 9px 11px; display: flex; flex-direction: column; gap: 4px; span { color: #8d8877; font-size: 11.5px; text-transform: uppercase; letter-spacing: .04em; } b { color: #254535; font-size: 13px; word-break: break-word; } }
.result-pre { background: #13251e; color: #cfe3d5; border-radius: 12px; padding: 16px; font-size: 12px; line-height: 1.65; max-height: 310px; overflow: auto; margin: 0; font-family: ui-monospace, monospace; }
.point-user { display: flex; align-items: center; gap: 11px; background: #f7f6ef; border-radius: 12px; padding: 12px; margin-bottom: 16px; b { display: block; color: #1b382d; font-size: 14px; } span { display: block; color: #7f8275; font-size: 12px; margin-top: 3px; } }
.avatar-dot { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; background: #1f4a38; color: #f2cf88; font-weight: 700; }
.honey-num { color: #b0761d !important; font-family: Georgia, serif; font-size: 18px; }
.quick-amounts { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; }
.balance-preview { background: #f8f5ea; border-radius: 10px; padding: 10px 13px; color: #776b4d; font-size: 13px; }
.delta-plus { color: #1e7a52; }
.delta-minus { color: #b14e34; }
.review-preview { background: #f8f6ef; border: 1px solid #ece6d5; border-radius: 12px; padding: 14px; margin-bottom: 16px; h3 { margin: 7px 0 6px; color: #1a352a; font-size: 16px; } p { margin: 0; color: #6c7167; font-size: 13px; line-height: 1.7; white-space: pre-wrap; } }
.review-actions { display: flex; flex-wrap: wrap; }
@media (max-width: 900px) {
  .page-head { flex-direction: column; align-items: flex-start; gap: 12px; }
  .toolbar-search { width: 100%; }
  .toolbar-filter { width: calc(50% - 4px); }
  .editor-grid { grid-template-columns: 1fr; }
  .receipt-summary { grid-template-columns: 1fr; }
}
@keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
</style>
