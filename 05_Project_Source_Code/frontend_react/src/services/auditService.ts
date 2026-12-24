/**
 * Manager-only User Administration Audit Logs API service (GET /users/audit-logs).
 */

import type { AuditLogQuery, AuditLogResponse } from '../types/index.ts'
import { apiClient, cleanQueryParams } from './api.ts'

export async function getAuditLogs(
  query?: AuditLogQuery,
): Promise<AuditLogResponse> {
  const response = await apiClient.get<AuditLogResponse>('/users/audit-logs', {
    params: cleanQueryParams(query),
  })
  return response.data
}
