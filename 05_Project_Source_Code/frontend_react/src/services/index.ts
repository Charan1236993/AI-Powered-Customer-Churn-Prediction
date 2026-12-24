/**
 * Central barrel export for the Axios API client and backend service modules.
 */

export {
  API_BASE_URL,
  apiClient,
  cleanQueryParams,
  clearAccessToken,
  DEFAULT_TIMEOUT_MS,
  getAccessToken,
  isApiError,
  LONG_TIMEOUT_MS,
  normalizeApiError,
  setAccessToken,
  setUnauthorizedHandler,
} from './api.ts'
export type { ApiError, ApiErrorCode, UnauthorizedHandler } from './api.ts'

export { login, logout } from './authService.ts'
export { uploadCustomers } from './customerService.ts'
export {
  getPredictionHistory,
  predictBatch,
  predictSingle,
} from './predictionService.ts'
export { getDashboardSummary } from './dashboardService.ts'
export { getModelMetrics } from './modelService.ts'
export {
  createUser,
  deactivateUser,
  getUsers,
  updateUser,
} from './userService.ts'
export { getAuditLogs } from './auditService.ts'
export {
  explainPredictionWithAi,
  generateManagerSummaryWithAi,
  getAiStatus,
  summarizeBatchWithAi,
} from './aiService.ts'
