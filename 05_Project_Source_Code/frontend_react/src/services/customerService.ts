/**
 * Customer dataset upload API service (POST /customers/upload).
 */

import type { UploadResponse } from '../types/index.ts'
import { apiClient, LONG_TIMEOUT_MS } from './api.ts'

export async function uploadCustomers(file: File): Promise<UploadResponse> {
  const formData = new FormData()
  formData.append('file', file)

  // Content-Type is intentionally cleared in apiClient's request interceptor so
  // the browser supplies the exact multipart/form-data boundary.
  const response = await apiClient.post<UploadResponse>(
    '/customers/upload',
    formData,
    { timeout: LONG_TIMEOUT_MS },
  )
  return response.data
}
