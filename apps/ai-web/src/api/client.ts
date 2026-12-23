import type {
  AIStatus,
  AnalysisSnapshot,
  ApiErrorPayload,
  Questionnaire,
  ReportResponse,
} from '@/types'

export const API_BASE = '/api/v1'

export class ApiError extends Error {
  code: string
  status: number
  details: Record<string, unknown>

  constructor(code: string, message: string, status = 0, details: Record<string, unknown> = {}) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
    this.details = details
  }
}

function apiErrorFromPayload(status: number, payload: unknown): ApiError {
  const data = (payload ?? {}) as ApiErrorPayload
  const err = data.error
  if (err) {
    return new ApiError(err.code || `HTTP_${status}`, err.message || '请求失败', status, err.details || {})
  }
  return new ApiError(`HTTP_${status}`, `请求失败（HTTP ${status}）`, status)
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  data?: unknown
}

function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    uni.request({
      url: `${API_BASE}${path}`,
      method: options.method || 'GET',
      data: options.data as any,
      header: { 'Content-Type': 'application/json' },
      timeout: 30000,
      success: (res) => {
        const status = res.statusCode ?? 0
        if (status >= 200 && status < 300) {
          resolve(res.data as T)
        } else {
          reject(apiErrorFromPayload(status, res.data))
        }
      },
      fail: () => {
        reject(new ApiError('NETWORK_ERROR', '无法连接分析服务，请确认后端服务已启动并已配置代理。', 0))
      },
    })
  })
}

export const api = {
  health(): Promise<Record<string, unknown>> {
    return request('/health')
  },
  aiStatus(): Promise<AIStatus> {
    return request<AIStatus>('/ai/status')
  },
  createAnalysis(nickname = ''): Promise<AnalysisSnapshot> {
    return request<AnalysisSnapshot>('/analyses', { method: 'POST', data: { nickname } })
  },
  getAnalysis(id: string): Promise<AnalysisSnapshot> {
    return request<AnalysisSnapshot>(`/analyses/${id}`)
  },
  deletePhoto(analysisId: string, photoId: string): Promise<AnalysisSnapshot> {
    return request<AnalysisSnapshot>(`/analyses/${analysisId}/photos/${photoId}`, { method: 'DELETE' })
  },
  submitQuestionnaire(analysisId: string, payload: Questionnaire): Promise<AnalysisSnapshot> {
    return request<AnalysisSnapshot>(`/analyses/${analysisId}/questionnaire`, {
      method: 'PUT',
      data: payload,
    })
  },
  startAnalysis(analysisId: string): Promise<AnalysisSnapshot> {
    return request<AnalysisSnapshot>(`/analyses/${analysisId}/start`, { method: 'POST', data: {} })
  },
  retryAnalysis(analysisId: string): Promise<AnalysisSnapshot> {
    return request<AnalysisSnapshot>(`/analyses/${analysisId}/retry`, { method: 'POST', data: {} })
  },
  getReport(analysisId: string): Promise<ReportResponse> {
    return request<ReportResponse>(`/analyses/${analysisId}/report`)
  },
}

export function uploadPhoto(
  analysisId: string,
  viewType: string,
  filePath: string,
): Promise<AnalysisSnapshot> {
  return new Promise<AnalysisSnapshot>((resolve, reject) => {
    uni.uploadFile({
      url: `${API_BASE}/analyses/${analysisId}/photos?view_type=${encodeURIComponent(viewType)}`,
      filePath,
      name: 'file',
      timeout: 45000,
      success: (res) => {
        const status = res.statusCode ?? 0
        let payload: unknown = null
        try {
          payload = typeof res.data === 'string' ? JSON.parse(res.data) : res.data
        } catch (e) {
          reject(new ApiError('BAD_RESPONSE', '服务端返回了无法解析的响应', status))
          return
        }
        if (status >= 200 && status < 300) {
          resolve(payload as AnalysisSnapshot)
        } else {
          reject(apiErrorFromPayload(status, payload))
        }
      },
      fail: () => {
        reject(new ApiError('NETWORK_ERROR', '照片上传失败，请检查网络或服务状态后重试。', 0))
      },
    })
  })
}

export function photoFileUrl(analysisId: string, photoId: string): string {
  return `${API_BASE}/analyses/${analysisId}/photos/${photoId}/file`
}

export function reportExportUrl(analysisId: string, format: 'md' | 'json' = 'md'): string {
  return `${API_BASE}/analyses/${analysisId}/report/export?format=${format}`
}

export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'VALIDATION_ERROR') {
      const issues = (error.details as { issues?: { field: string; message: string }[] }).issues
      if (issues && issues.length) {
        return `提交内容有误：${issues.slice(0, 2).map((i) => `${i.field || '字段'} ${i.message}`).join('；')}`
      }
    }
    return error.message
  }
  if (error instanceof Error) return error.message
  return '操作失败，请稍后重试'
}
