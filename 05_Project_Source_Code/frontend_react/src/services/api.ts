/**
 * Centralized Axios HTTP client, in-memory JWT token holder, and error normalizer.
 *
 * Security notes:
 * - Access tokens are kept strictly in memory (never in localStorage or sessionStorage).
 * - AuthContext (future step) supplies/clears the token via setAccessToken / clearAccessToken
 *   to avoid circular dependencies.
 * - No automatic retries and no automatic redirects are performed here.
 * - Passwords, tokens, and internal server stack traces are never logged or exposed.
 */

import axios, {
  AxiosError,
  AxiosHeaders,
  type InternalAxiosRequestConfig,
} from 'axios'
import type { ApiErrorResponse, FastApiValidationErrorItem } from '../types/index.ts'

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() || '/api'

export const DEFAULT_TIMEOUT_MS = 30_000
export const LONG_TIMEOUT_MS = 120_000

export type ApiErrorCode =
  | 'NETWORK_ERROR'
  | 'TIMEOUT'
  | 'HTTP_ERROR'
  | 'UNKNOWN_ERROR'

export interface ApiError {
  status: number | null
  message: string
  code: ApiErrorCode
  isNetworkError: boolean
  isTimeout: boolean
  validationErrors?: FastApiValidationErrorItem[]
}

export type UnauthorizedHandler = () => void

let inMemoryAccessToken: string | null = null
let unauthorizedHandler: UnauthorizedHandler | null = null

export function setAccessToken(token: string | null): void {
  const trimmed = token?.trim() ?? ''
  inMemoryAccessToken = trimmed.length > 0 ? trimmed : null
}

export function clearAccessToken(): void {
  inMemoryAccessToken = null
}

export function getAccessToken(): string | null {
  return inMemoryAccessToken
}

/**
 * Register a callback invoked when a protected API returns HTTP 401.
 * Returns a cleanup function so the owner (e.g. AuthProvider) can unregister
 * safely on unmount without introducing circular imports or redirects in api.ts.
 */
export function setUnauthorizedHandler(
  handler: UnauthorizedHandler | null,
): () => void {
  unauthorizedHandler = handler
  return () => {
    if (unauthorizedHandler === handler) {
      unauthorizedHandler = null
    }
  }
}

export function isApiError(error: unknown): error is ApiError {
  if (typeof error !== 'object' || error === null) {
    return false
  }
  const candidate = error as Partial<ApiError>
  return (
    typeof candidate.message === 'string' &&
    typeof candidate.code === 'string' &&
    typeof candidate.isNetworkError === 'boolean' &&
    typeof candidate.isTimeout === 'boolean'
  )
}

function isLoginRequest(url: string | undefined): boolean {
  if (!url) {
    return false
  }
  const normalized = url.split('?')[0].replace(/\/+$/, '')
  return normalized === '/auth/login' || normalized.endsWith('/auth/login')
}

function isLogoutRequest(url: string | undefined): boolean {
  if (!url) {
    return false
  }
  const normalized = url.split('?')[0].replace(/\/+$/, '')
  return normalized === '/auth/logout' || normalized.endsWith('/auth/logout')
}

function formatValidationErrors(items: FastApiValidationErrorItem[]): string {
  const messages = items.slice(0, 3).map((item) => {
    const location = item.loc
      .filter((segment) => segment !== 'body')
      .map(String)
      .join('.')
    return location ? `${location}: ${item.msg}` : item.msg
  })
  return messages.length > 0
    ? messages.join('; ')
    : 'Request validation failed. Please review your input.'
}

function defaultMessageForStatus(status: number): string {
  switch (status) {
    case 400:
      return 'Invalid request. Please check your input and try again.'
    case 401:
      return 'Authentication required or session expired.'
    case 403:
      return 'You do not have permission to perform this action.'
    case 404:
      return 'The requested resource was not found.'
    case 422:
      return 'Submitted data failed validation. Please review your input.'
    case 500:
      return 'An internal server error occurred. Please try again later.'
    default:
      return `Request failed with HTTP status ${status}.`
  }
}

function isValidationErrorItem(value: unknown): value is FastApiValidationErrorItem {
  if (typeof value !== 'object' || value === null) {
    return false
  }
  const record = value as Record<string, unknown>
  return (
    Array.isArray(record.loc) &&
    typeof record.msg === 'string' &&
    typeof record.type === 'string'
  )
}

export function normalizeApiError(error: unknown): ApiError {
  if (isApiError(error)) {
    return error
  }

  if (error instanceof AxiosError) {
    if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
      return {
        status: null,
        message: 'The request timed out. Please try again.',
        code: 'TIMEOUT',
        isNetworkError: true,
        isTimeout: true,
      }
    }

    if (!error.response) {
      return {
        status: null,
        message:
          'Unable to reach the backend API service. Ensure the FastAPI server is running.',
        code: 'NETWORK_ERROR',
        isNetworkError: true,
        isTimeout: false,
      }
    }

    const { status } = error.response
    const data = error.response.data as Partial<ApiErrorResponse> | undefined

    if (typeof data?.detail === 'string' && data.detail.trim().length > 0) {
      return {
        status,
        message: data.detail.trim(),
        code: 'HTTP_ERROR',
        isNetworkError: false,
        isTimeout: false,
      }
    }

    if (Array.isArray(data?.detail)) {
      const validItems = data.detail.filter(isValidationErrorItem)
      if (validItems.length > 0) {
        return {
          status,
          message: formatValidationErrors(validItems),
          code: 'HTTP_ERROR',
          isNetworkError: false,
          isTimeout: false,
          validationErrors: validItems,
        }
      }
    }

    return {
      status,
      message: defaultMessageForStatus(status),
      code: 'HTTP_ERROR',
      isNetworkError: false,
      isTimeout: false,
    }
  }

  return {
    status: null,
    message: 'An unexpected client error occurred.',
    code: 'UNKNOWN_ERROR',
    isNetworkError: false,
    isTimeout: false,
  }
}

/**
 * Drop undefined, null, and blank string query parameters before sending.
 */
export function cleanQueryParams<T extends object>(
  params?: T,
): Record<string, string | number | boolean> | undefined {
  if (!params) {
    return undefined
  }
  const cleaned: Record<string, string | number | boolean> = {}
  for (const [key, value] of Object.entries(params as Record<string, unknown>)) {
    if (value === undefined || value === null || value === '') {
      continue
    }
    if (
      typeof value === 'string' ||
      typeof value === 'number' ||
      typeof value === 'boolean'
    ) {
      cleaned[key] = value
    }
  }
  return Object.keys(cleaned).length > 0 ? cleaned : undefined
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: DEFAULT_TIMEOUT_MS,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
})

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const headers = AxiosHeaders.from(config.headers)

  // Never attach a Bearer token to the public login endpoint.
  if (inMemoryAccessToken && !isLoginRequest(config.url)) {
    headers.set('Authorization', `Bearer ${inMemoryAccessToken}`)
  } else {
    headers.delete('Authorization')
  }

  // Let the browser generate the multipart boundary automatically for FormData.
  if (typeof FormData !== 'undefined' && config.data instanceof FormData) {
    headers.delete('Content-Type')
  }

  config.headers = headers
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (
      error instanceof AxiosError &&
      error.response?.status === 401 &&
      !isLoginRequest(error.config?.url) &&
      !isLogoutRequest(error.config?.url)
    ) {
      unauthorizedHandler?.()
    }
    return Promise.reject(normalizeApiError(error))
  },
)
