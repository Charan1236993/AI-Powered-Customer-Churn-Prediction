/**
 * Manager dashboard & embedded FR-010 analytics contracts (GET /dashboard/summary).
 * Verified against: backend/routes/dashboard.py, backend/services/prediction_service.py
 */

import type {
  PredictedClass,
  PredictedLabel,
  RiskCategory,
  RiskThresholdsInfo,
} from './prediction.ts'

export interface RiskDistribution {
  Low: number
  Medium: number
  High: number
}

export interface ChurnDistributionSummary {
  Churn: number
  'No Churn': number
}

export interface GroupedChurnBreakdownItem {
  category: string
  total: number
  churn_count: number
  no_churn_count: number
  churn_rate: number
  churn_percentage: number
}

export interface AggregatedChurnFactor {
  feature: string
  mean_abs_shap: number
  mean_shap: number
  occurrences: number
}

export interface ChurnTrendPoint {
  date: string
  total: number
  churn_count: number
  no_churn_count: number
  churn_rate: number
}

export interface DashboardAnalytics {
  churn_distribution: ChurnDistributionSummary
  contract_analysis: GroupedChurnBreakdownItem[]
  tenure_analysis: GroupedChurnBreakdownItem[]
  internet_service_analysis: GroupedChurnBreakdownItem[]
  payment_method_analysis: GroupedChurnBreakdownItem[]
  important_churn_factors: AggregatedChurnFactor[]
  explainability_disclaimer: string
  churn_trends: ChurnTrendPoint[]
}

export interface RecentPredictionSummary {
  prediction_id: number
  customer_id: number
  customer_reference: string
  user_id: number
  predicted_class: PredictedClass
  predicted_label: PredictedLabel
  churn_probability: number
  risk_category: RiskCategory
  model_version: string
  batch_id: number | null
  prediction_date: string
}

export interface UploadSummary {
  total_uploads: number
  completed_uploads: number
  partial_success_uploads: number
  failed_uploads: number
  validation_failed_uploads: number
}

export interface DashboardSelectedModel {
  model_name: string
  model_version: string
  offline_recall: number
  offline_f1_score: number
  offline_roc_auc: number
  evaluation_date: string
  note: string
}

export interface DashboardSummaryResponse {
  total_customers: number
  total_distinct_customer_references: number
  total_predictions: number
  churn_count: number
  no_churn_count: number
  churn_rate: number
  churn_percentage: number
  risk_distribution: RiskDistribution
  risk_thresholds: RiskThresholdsInfo
  analytics: DashboardAnalytics
  recent_predictions: RecentPredictionSummary[]
  upload_summary: UploadSummary
  selected_model: DashboardSelectedModel | null
}
