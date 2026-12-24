/**
 * Offline model evaluation metrics contracts (GET /model/metrics).
 * Verified against: backend/routes/model.py, backend/services/prediction_service.py
 */

export interface ModelMetricItem {
  metric_id: number
  model_name: string
  model_version: string
  accuracy: number
  precision: number
  recall: number
  f1_score: number
  roc_auc: number
  /**
   * Normally a 2x2 matrix `[[TN, FP], [FN, TP]]`; falls back to raw string
   * only if stored JSON cannot be parsed by the backend.
   */
  confusion_matrix: number[][] | string
  evaluation_dataset: string
  evaluation_method: string
  evaluation_date: string
  is_selected: boolean
}

export interface ModelMetricsResponse {
  models: ModelMetricItem[]
  selected_model: string | null
  ml_acceptance_thresholds_status: string
  note: string
}
