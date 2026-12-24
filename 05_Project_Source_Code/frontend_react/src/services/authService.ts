/**
 * Authentication API service (POST /auth/login, POST /auth/logout).
 */

import type {
  LoginRequest,
  LoginResponse,
  LogoutResponse,
} from '../types/index.ts'
import { apiClient } from './api.ts'

export async function login(payload: LoginRequest): Promise<LoginResponse> {
  const response = await apiClient.post<LoginResponse>('/auth/login', payload)
  return response.data
}

export async function logout(): Promise<LogoutResponse> {
  const response = await apiClient.post<LogoutResponse>('/auth/logout')
  return response.data
}
