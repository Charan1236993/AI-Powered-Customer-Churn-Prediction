/**
 * Standardized user roles and User Administration API contracts.
 * Verified against: database/models.py, backend/routes/users.py, backend/services/user_service.py
 */

export type UserRole = 'MANAGER' | 'RETENTION_EMPLOYEE'

export type UserRoleDisplay = 'Manager' | 'Customer Retention Employee'

export type AccountStatus = 'Active' | 'Inactive'

export interface UserPublic {
  user_id: number
  full_name: string
  username: string | null
  email: string
  role: UserRole
  role_display: UserRoleDisplay
  is_active: boolean
  account_status: AccountStatus
  created_at: string
  updated_at: string
  created_by: number | null
  updated_by: number | null
}

export interface CreateUserRequest {
  full_name: string
  email: string
  username?: string | null
  password: string
  role: UserRole
}

/**
 * PATCH /users/{user_id} payload.
 *
 * Important backend semantics (`model_fields_set` in backend/routes/users.py):
 * - Omitting `username` leaves the existing username unchanged.
 * - Sending `username: null` (or blank string) explicitly clears the username.
 */
export interface UpdateUserRequest {
  full_name?: string
  email?: string
  username?: string | null
  role?: UserRole
  password?: string
}

export interface UserListResponse {
  users: UserPublic[]
  total: number
}
