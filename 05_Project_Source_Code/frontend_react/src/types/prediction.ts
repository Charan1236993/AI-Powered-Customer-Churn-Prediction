/**
 * Prediction, SHAP explainability, and prediction history contracts.
 * Verified against: backend/routes/predictions.py, backend/services/prediction_service.py,
 * ml/predict.py, ml/explainability.py, ml/preprocess.py, database/models.py
 */

import type { PaginatedMeta, PaginationParams } from './common.ts'
import type { BatchProcessingError, UploadStatus, UploadValidationError } from './customer.ts'

export type PredictedClass = 'Yes' | 'No'

export type PredictedLabel = 'Churn' | 'No Churn'

export type RiskCategory = 'Low' | 'Medium' | 'High'

export type ShapDirection =
  | 'increases_churn_risk'
  | 'decreases_churn_risk'
  | 'neutral'

export interface ShapFactor {
  feature: string
  encoded_feature: string
  /**
   * Numeric feature values return number, categorical values return string,
   * or null if a source column cannot be matched back to the raw row.
   */
  value: string | number | null
  shap_value: number
  direction: ShapDirection
}

export interface ShapExplanation {
  disclaimer: string
  factors: ShapFactor[]
}

export interface RiskThresholdsInfo {
  low_upper_bound: number
  high_lower_bound: number
  status: string
}

/**
 * Approved IBM Telco feature categories (ml/preprocess.py).
 */
export type Gender = 'Female' | 'Male'
export type YesNo = 'Yes' | 'No'
export type MultipleLines = 'No' | 'No phone service' | 'Yes'
export type InternetService = 'DSL' | 'Fiber optic' | 'No'
export type InternetDependentService = 'No' | 'No internet service' | 'Yes'
export type ContractType = 'Month-to-month' | 'One year' | 'Two year'
export type PaymentMethod =
  | 'Bank transfer (automatic)'
  | 'Credit card (automatic)'
  | 'Electronic check'
  | 'Mailed check'

/**
 * Canonical snake_case payload for POST /predict/single.
 * Note: The backend also accepts IBM Telco CamelCase keys (e.g., customerID,
 * SeniorCitizen, MonthlyCharges, TotalCharges) and parses numeric strings.
 * `total_charges` may be blank ('') only when `tenure === 0`.
 */
export interface SinglePredictionRequest {
  customer_reference: string
  gender: Gender
  senior_citizen: 0 | 1
  partner: YesNo
  dependents: YesNo
  tenure: number
  phone_service: YesNo
  multiple_lines: MultipleLines
  internet_service: InternetService
  online_security: InternetDependentService
  online_backup: InternetDependentService
  device_protection: InternetDependentService
  tech_support: InternetDependentService
  streaming_tv: InternetDependentService
  streaming_movies: InternetDependentService
  contract: ContractType
  paperless_billing: YesNo
  payment_method: PaymentMethod
  monthly_charges: number
  total_charges: number | ''
}

export interface SinglePredictionQuery {
  include_explanation?: boolean
  top_k?: number
}

/**
 * Shared prediction record returned by POST /predict/single and inside
 * POST /predict/batch -> `predictions[]`.
 */
export interface PredictionResult {
  prediction_id: number
  customer_id: number
  customer_reference: string
  predicted_class: PredictedClass
  predicted_label: PredictedLabel
  churn_probability: number
  risk_category: RiskCategory
  risk_thresholds: RiskThresholdsInfo
  explanation: ShapExplanation | null
  model_name: string
  model_version: string
  batch_id: number | null
  prediction_date: string
}

export interface SinglePredictionResponse extends PredictionResult {
  batch_id: null
}

export interface BatchPredictionRequest {
  upload_id: number
  include_explanation?: boolean
  top_k?: number
}

export interface BatchPredictionResultItem extends PredictionResult {
  batch_id: number
}

export interface BatchPredictionResponse {
  upload_id: number
  file_name: string
  upload_status: Extract<UploadStatus, 'COMPLETED' | 'PARTIAL_SUCCESS' | 'FAILED'>
  total_records: number
  valid_records: number
  invalid_records: number
  duplicate_count: number
  duplicate_references: string[]
  duplicate_rule_status: string
  successful_records: number
  failed_records: number
  validation_errors: UploadValidationError[]
  processing_errors: BatchProcessingError[]
  predictions: BatchPredictionResultItem[]
}

/**
 * Returned by GET /predictions/history.
 * Differs from PredictionResult: includes `user_id` & `user_full_name`,
 * omits `model_name` & `risk_thresholds`, and stores `[]` when no explanation
 * was generated or JSON decoding fails.
 */
export interface PredictionHistoryItem {
  prediction_id: number
  customer_id: number
  customer_reference: string
  user_id: number
  user_full_name: string
  predicted_class: PredictedClass
  predicted_label: PredictedLabel
  churn_probability: number
  risk_category: RiskCategory
  explanation: ShapExplanation | []
  model_version: string
  batch_id: number | null
  prediction_date: string
}

export interface PredictionHistoryQuery extends PaginationParams {
  customer_reference?: string
  risk_category?: RiskCategory
  batch_id?: number
  /** Manager-only filter; employees receive HTTP 403 for another user's ID. */
  user_id?: number
}

export interface PredictionHistoryResponse extends PaginatedMeta {
  predictions: PredictionHistoryItem[]
}
