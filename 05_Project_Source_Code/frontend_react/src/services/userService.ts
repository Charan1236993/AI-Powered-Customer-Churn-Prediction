/**
 * Manager-only User Administration API service:
 * - GET   /users
 * - POST  /users
 * - PATCH /users/{user_id}
 * - PATCH /users/{user_id}/deactivate
 */

import type {
  CreateUserRequest,
  UpdateUserRequest,
  UserListResponse,
  UserPublic,
} from '../types/index.ts'
import { apiClient } from './api.ts'

export async function getUsers(): Promise<UserListResponse> {
  const response = await apiClient.get<UserListResponse>('/users')
  return response.data
}

export async function createUser(
  payload: CreateUserRequest,
): Promise<UserPublic> {
  const response = await apiClient.post<UserPublic>('/users', payload)
  return response.data
}

/**
 * Preserves backend `model_fields_set` semantics:
 * - Omit `username` to leave the existing username unchanged.
 * - Pass `username: null` to explicitly clear the username.
 */
export async function updateUser(
  userId: number,
  payload: UpdateUserRequest,
): Promise<UserPublic> {
  const response = await apiClient.patch<UserPublic>(
    `/users/${userId}`,
    payload,
  )
  return response.data
}

export async function deactivateUser(userId: number): Promise<UserPublic> {
  const response = await apiClient.patch<UserPublic>(
    `/users/${userId}/deactivate`,
  )
  return response.data
}
