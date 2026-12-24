/**
 * Local Ollama AI assistant contracts (/ai/* endpoints served by FastAPI).
 *
 * Guardrail: AI responses are strictly informational explanations/summaries.
 * They never modify predicted_class, churn_probability, risk_category, or thresholds.
 */

import type {
  PredictedLabel,
  RiskCategory,
  ShapDirection,
} from './prediction.ts'

export interface AiStatusResponse {
  available: boolean
  primary_model: string
  fallback_model: string
  active_model: string | null
  installed_models: string[]
  disclaimer: string
  message: string
}

export interface AiExplanationFactorInput {
  feature: string
  value: string | number | null
  shap_value: number
  direction: ShapDirection
}

export interface AiExplainPredictionRequest {
  predicted_label: PredictedLabel
  churn_probability: number
  risk_category: RiskCategory
  factors: AiExplanationFactorInput[]
}

export interface AiBatchSummaryRequest {
  upload_status: 'COMPLETED' | 'PARTIAL_SUCCESS' | 'FAILED'
  total_records: number
  valid_records: number
  invalid_records: number
  duplicate_count: number
  successful_records: number
  failed_records: number
  predicted_churn_count: number
  predicted_no_churn_count: number
  low_risk_count: number
  medium_risk_count: number
  high_risk_count: number
}

export interface AiTextResponse {
  content: string
  model_used: string
  fallback_used: boolean
  generated_by: 'ollama_local'
  informational_only: true
  disclaimer: string
}
