/**
 * Management dashboard summary API service (GET /dashboard/summary).
 */

import type { DashboardSummaryResponse } from '../types/index.ts'
import { apiClient } from './api.ts'

export async function getDashboardSummary(): Promise<DashboardSummaryResponse> {
  const response = await apiClient.get<DashboardSummaryResponse>(
    '/dashboard/summary',
  )
  return response.data
}
