import { request } from '@/utils/request'

export interface AIProviderStatus {
  modality: string
  label: string
  configured: boolean
  model: string
  base_url: string
  fallback_configured: boolean
  fallback_model: string | null
}

export interface AIStatus {
  ready: boolean
  fully_configured: boolean
  missing_services: string[]
  degraded_services: string[]
  providers: AIProviderStatus[]
  modes: Record<string, string>
  infrastructure: { database: string; cache: string }
}

export interface AITotals {
  calls: number
  success_calls: number
  error_calls: number
  unconfigured_calls: number
  invalid_output_calls: number
  fallback_calls: number
  priced_calls: number
  usage_reported_calls: number
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  cost_cny: number
  avg_latency_ms: number
  success_rate: number
}

export interface AIStats {
  scope: string
  analysis_id: string | null
  totals: AITotals
  by_modality: Array<Record<string, unknown>>
  by_agent: Array<Record<string, unknown>>
  by_model: Array<Record<string, unknown>>
  recent_errors: Array<Record<string, unknown>>
}

export interface AICall {
  id: string
  request_id: string
  analysis_id: string | null
  agent: string
  step: string
  modality: string
  provider: string
  model: string
  attempt: number
  is_fallback: boolean
  status: string
  latency_ms: number | null
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
  cost_cny: number | null
  usage_reported: boolean
  pricing_configured: boolean
  error_code: string | null
  error_message: string | null
  created_at: string
}

export interface AICalls {
  items: AICall[]
  count: number
}

export function fetchAIStatusApi(): Promise<AIStatus> {
  return request<AIStatus>({ url: '/ai/status', method: 'GET' })
}

export function fetchAIStatsApi(): Promise<AIStats> {
  return request<AIStats>({ url: '/ai/stats', method: 'GET' })
}

export function fetchAICallsApi(limit = 100): Promise<AICalls> {
  return request<AICalls>({ url: '/ai/calls', method: 'GET', params: { limit } })
}
