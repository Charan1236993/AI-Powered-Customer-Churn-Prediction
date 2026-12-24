/**
 * Prediction and prediction-history API service:
 * - POST /predict/single
 * - POST /predict/batch
 * - GET  /predictions/history
 */

import type {
  BatchPredictionRequest,
  BatchPredictionResponse,
  PredictionHistoryQuery,
  PredictionHistoryResponse,
  SinglePredictionQuery,
  SinglePredictionRequest,
  SinglePredictionResponse,
} from '../types/index.ts'
import { apiClient, cleanQueryParams, LONG_TIMEOUT_MS } from './api.ts'

export async function predictSingle(
  customerData: SinglePredictionRequest,
  query?: SinglePredictionQuery,
): Promise<SinglePredictionResponse> {
  const response = await apiClient.post<SinglePredictionResponse>(
    '/predict/single',
    customerData,
    { params: cleanQueryParams(query) },
  )
  return response.data
}

export async function predictBatch(
  payload: BatchPredictionRequest,
): Promise<BatchPredictionResponse> {
  const response = await apiClient.post<BatchPredictionResponse>(
    '/predict/batch',
    payload,
    { timeout: LONG_TIMEOUT_MS },
  )
  return response.data
}

export async function getPredictionHistory(
  query?: PredictionHistoryQuery,
): Promise<PredictionHistoryResponse> {
  const response = await apiClient.get<PredictionHistoryResponse>(
    '/predictions/history',
    { params: cleanQueryParams(query) },
  )
  return response.data
}
