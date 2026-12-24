/**
 * Offline model evaluation metrics API service (GET /model/metrics).
 */

import type { ModelMetricsResponse } from '../types/index.ts'
import { apiClient } from './api.ts'

export async function getModelMetrics(): Promise<ModelMetricsResponse> {
  const response = await apiClient.get<ModelMetricsResponse>('/model/metrics')
  return response.data
}
