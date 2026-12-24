/**
 * User administration audit log contracts (GET /users/audit-logs).
 * Verified against: backend/routes/audit_logs.py, backend/services/audit_service.py,
 * database/models.py
 */

import type { PaginatedMeta, PaginationParams } from './common.ts'

export type AuditAction =
  | 'CREATE_USER'
  | 'UPDATE_USER'
  | 'ROLE_CHANGE'
  | 'PASSWORD_RESET'
  | 'DEACTIVATE_USER'

/**
 * Backend stores non-sensitive JSON objects per action type (e.g., `CREATE_USER`,
 * `UPDATE_USER`, `ROLE_CHANGE`, `PASSWORD_RESET`, `DEACTIVATE_USER`) and falls
 * back to the raw string only if JSON parsing fails.
 */
export interface AuditLog {
  audit_id: number
  actor_user_id: number
  actor_full_name: string
  actor_email: string
  target_user_id: number
  target_full_name: string
  target_email: string
  action: AuditAction
  details: Record<string, unknown> | string
  action_timestamp: string
}

export interface AuditLogQuery extends PaginationParams {
  actor_user_id?: number
  target_user_id?: number
  action?: AuditAction
}

export interface AuditLogResponse extends PaginatedMeta {
  audit_logs: AuditLog[]
}
