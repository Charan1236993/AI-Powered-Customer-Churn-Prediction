/**
 * Local Ollama AI assistance service (proxied exclusively through FastAPI).
 * React never calls Ollama directly.
 */

import type {
  AiBatchSummaryRequest,
  AiExplainPredictionRequest,
  AiStatusResponse,
  AiTextResponse,
} from '../types/index.ts'
import { apiClient, LONG_TIMEOUT_MS } from './api.ts'

export async function getAiStatus(): Promise<AiStatusResponse> {
  const response = await apiClient.get<AiStatusResponse>('/ai/status')
  return response.data
}

export async function explainPredictionWithAi(
  payload: AiExplainPredictionRequest,
): Promise<AiTextResponse> {
  const response = await apiClient.post<AiTextResponse>(
    '/ai/explain',
    payload,
    { timeout: LONG_TIMEOUT_MS },
  )
  return response.data
}

export async function summarizeBatchWithAi(
  payload: AiBatchSummaryRequest,
): Promise<AiTextResponse> {
  const response = await apiClient.post<AiTextResponse>(
    '/ai/batch-summary',
    payload,
    { timeout: LONG_TIMEOUT_MS },
  )
  return response.data
}

export async function generateManagerSummaryWithAi(): Promise<AiTextResponse> {
  const response = await apiClient.post<AiTextResponse>(
    '/ai/manager-summary',
    undefined,
    { timeout: LONG_TIMEOUT_MS },
  )
  return response.data
}
