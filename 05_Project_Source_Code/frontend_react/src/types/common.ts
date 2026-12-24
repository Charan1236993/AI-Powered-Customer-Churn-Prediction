/**
 * Shared API error, validation, and pagination types derived from FastAPI routes.
 */

export interface FastApiValidationErrorItem {
  loc: Array<string | number>
  msg: string
  type: string
  input?: unknown
  ctx?: Record<string, unknown>
}

/**
 * Standard FastAPI error body:
 * - Application errors return `{ detail: string }`
 * - Schema validation (HTTP 422) returns `{ detail: FastApiValidationErrorItem[] }`
 */
export interface ApiErrorResponse {
  detail: string | FastApiValidationErrorItem[]
}

export interface PaginationParams {
  limit?: number
  offset?: number
}

export interface PaginatedMeta {
  total: number
  limit: number
  offset: number
}
