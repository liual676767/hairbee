export type AnalysisState =
  | 'draft'
  | 'photos_ready'
  | 'ready'
  | 'blocked_config'
  | 'queued'
  | 'planning'
  | 'vision_analysis'
  | 'profile_building'
  | 'recommending'
  | 'content_generating'
  | 'completed'
  | 'completed_degraded'
  | 'failed'

export type StepStatus = 'pending' | 'current' | 'done' | 'failed' | 'blocked' | 'degraded'

export interface ProgressStep {
  key: string
  title: string
  subtitle: string
  agent: string | null
  status: StepStatus
  detail: string
}

export interface Progress {
  percent: number
  label: string
  mode: 'workflow' | 'running' | 'done' | 'degraded' | 'blocked' | 'failed'
  steps: ProgressStep[]
}

export interface QualityCheck {
  key: string
  label: string
  status: 'pass' | 'warn' | 'fail'
  message: string
}

export interface QualityIssue {
  code: string
  severity: 'warn' | 'fail'
  message: string
}

export interface PhotoQuality {
  version: string
  method: string
  is_ai_result: boolean
  status: 'pass' | 'warn' | 'fail'
  passed: boolean
  summary: string
  checks: QualityCheck[]
  issues: QualityIssue[]
  metrics: {
    width: number
    height: number
    min_side: number
    sharpness: number
    brightness: number
    contrast: number
    file_size: number
  }
}

export interface Photo {
  id: string
  view_type: string
  original_name: string
  content_type: string
  size_bytes: number
  width: number
  height: number
  quality_status: 'pass' | 'warn' | 'fail'
  quality_passed: boolean
  quality: PhotoQuality
  created_at: string
}

export interface Requirements {
  min_photos: number
  max_photos: number
  required_views: string[]
  allowed_views: string[]
  max_photo_bytes: number
  min_photo_side: number
}

export interface AnalysisSnapshot {
  id: string
  nickname: string
  state: AnalysisState
  state_label: string
  state_version: number
  progress: Progress
  photos: Photo[]
  photos_ready: boolean
  missing_views: string[]
  questionnaire_submitted: boolean
  requirements: Requirements
  missing_services: string[]
  missing_service_labels: string[]
  degraded_services: string[]
  error_code: string | null
  error_message: string | null
  current_agent: string | null
  report_id: string | null
  report_status: string | null
  created_at: string
  updated_at: string
  started_at: string | null
  completed_at: string | null
  can_start: boolean
  can_retry: boolean
}

export interface ProviderStatus {
  modality: 'text' | 'vision' | 'embedding'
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
  providers: ProviderStatus[]
  modes: Record<string, string>
  infrastructure: { database: string; cache: string }
}

export interface PhotoEvidence {
  photo_id: string
  view_type: string
  local_quality_status: string
  local_quality_issues: string[]
}

export interface PlanStage {
  key: 'vision' | 'profile' | 'recommendation' | 'content'
  objective: string
  focus: string[]
}

export interface OrchestratorOutput {
  case_summary: string
  priority_focus: string[]
  stage_guidance: PlanStage[]
  risk_alerts: string[]
  safety_notes: string[]
}

export interface VisionPhotoOutput {
  photo_id: string
  usable: boolean
  quality: 'good' | 'acceptable' | 'poor'
  view_matches: boolean
  observations: string[]
  signals: string[]
}

export interface VisionOutput {
  photos: VisionPhotoOutput[]
  overall_usable: boolean
  scalp_visibility: 'clear' | 'partial' | 'obstructed'
  hair_density_appearance: 'dense' | 'moderate' | 'sparse' | 'cannot_determine'
  hairline_appearance: string
  scalp_notes: string[]
  hair_shaft_notes: string[]
  visual_signals: string[]
  limitations: string[]
  confidence: number
}

export interface HairProfileOutput {
  summary: string
  hair_type_assessment: string
  scalp_type: string
  oiliness_score: number
  dandruff_level: string
  hair_loss_risk: string
  hair_quality: string
  professional_advice_needed: boolean
  key_findings: string[]
  contributing_factors: string[]
  information_gaps: string[]
  confidence: number
}

export interface RoutineStep {
  order: number
  timing: 'morning' | 'evening' | 'weekly' | 'as_needed'
  category: 'cleanse' | 'condition' | 'scalp_care' | 'treatment' | 'protect' | 'lifestyle'
  title: string
  frequency: string
  how_to: string[]
  cautions: string[]
}

export interface IngredientGuidance {
  goal: string
  look_for: string[]
  avoid_or_limit: string[]
  note: string
}

export interface RecommendationOutput {
  strategy_summary: string
  routine: RoutineStep[]
  ingredient_guidance: IngredientGuidance[]
  lifestyle_habits: string[]
  avoid_list: string[]
  professional_escalation: string[]
  knowledge_used: string[]
  confidence: number
}

export interface DailyPlanItem {
  day: number
  theme: string
  actions: string[]
  reminder: string
}

export interface MythBuster {
  myth: string
  truth: string
}

export interface ContentOutput {
  headline: string
  intro: string
  seven_day_plan: DailyPlanItem[]
  myth_busters: MythBuster[]
  key_takeaways: string[]
  share_caption: string
  confidence: number
}

export interface RetrievedSource {
  id: string
  title: string
  score: number
}

export interface Retrieval {
  mode: string
  degraded: boolean
  fallback_reason: string | null
  sources: RetrievedSource[]
  meta: Record<string, unknown>
}

export interface AgentTrace {
  agent: string
  status: string
  provider: string | null
  model: string | null
  latency_ms: number
  prompt_tokens: number | null
  completion_tokens: number | null
  total_tokens: number | null
  cost_cny: number
  pricing_configured: boolean
  repairs: number
  fallback: boolean
  error_code?: string
  error_message?: string
}

export interface ReportContent {
  schema_version: string
  title: string
  analysis_id: string
  subject: { nickname: string; generated_at: string }
  degraded: boolean
  degradation_notes: string[]
  plan: OrchestratorOutput
  vision: VisionOutput
  hair_profile: HairProfileOutput
  recommendations: RecommendationOutput
  content: ContentOutput | null
  retrieval: Retrieval
  ai_trace: { agents: AgentTrace[] }
  cost: { cny: number; total_tokens: number; calls: number; all_calls_priced: boolean }
  disclaimer: string
}

export interface ReportResponse {
  id: string
  analysis_id: string
  status: 'final' | 'degraded'
  version: number
  created_at: string
  content: ReportContent
  markdown: string
}

export interface Questionnaire {
  age_range: string
  gender: string
  hair_type: string
  scalp_oiliness: string
  wash_frequency: string
  dandruff: string
  scalp_itching: string
  scalp_sensitivity: string
  hair_loss: string
  hair_loss_duration: string
  thinning_areas: string[]
  chemical_treatment: string[]
  warning_signs: string[]
  sleep_hours: string
  stress_level: string
  diet_pattern: string
  care_goals: string[]
  routine_preference: string
  fragrance_preference: string
  special_conditions: string[]
  notes: string
}

export interface ApiErrorPayload {
  error?: {
    code?: string
    message?: string
    details?: Record<string, unknown>
  }
}
