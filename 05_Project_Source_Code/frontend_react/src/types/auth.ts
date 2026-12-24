/**
 * Authentication API contracts (POST /auth/login, POST /auth/logout).
 * Verified against: backend/routes/auth.py, backend/authentication.py, database/models.py
 */

import type { UserPublic } from './user.ts'

export type AuthenticatedUser = UserPublic

/**
 * Backend accepts `identifier` as primary login field, with optional
 * `email` or `username` aliases. At least one non-blank value is required.
 */
export interface LoginRequest {
  identifier?: string | null
  email?: string | null
  username?: string | null
  password: string
}

export interface LoginResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  expires_at: string
  user: AuthenticatedUser
}

export interface LogoutResponse {
  revoked: boolean
  message: string
}
