import { useEffect, useState, type FormEvent } from 'react'
import { getAuditLogs, isApiError } from '../services/index.ts'
import type {
  AuditAction,
  AuditLog,
  AuditLogQuery,
} from '../types/index.ts'
import { formatDateTime, formatInteger } from '../utils/formatters.ts'
import './ManagerPages.css'
import './AdminPages.css'

const AUDIT_ACTIONS: readonly AuditAction[] = [
  'CREATE_USER',
  'UPDATE_USER',
  'ROLE_CHANGE',
  'PASSWORD_RESET',
  'DEACTIVATE_USER',
]

const PAGE_SIZE_OPTIONS = [25, 50, 100] as const

const REDACTED_KEYS = new Set([
  'password',
  'password_hash',
  'plain_password',
  'new_password',
  'old_password',
  'current_password',
  'token',
  'access_token',
  'refresh_token',
  'jwt',
  'secret',
  'jwt_secret_key',
  'authorization',
  'jti',
  'token_id',
])

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | {
      status: 'success'
      logs: AuditLog[]
      total: number
      limit: number
      offset: number
    }

interface FilterDraft {
  action: AuditAction | ''
  actorUserId: string
  targetUserId: string
  limit: number
}

const DEFAULT_FILTER_DRAFT: FilterDraft = {
  action: '',
  actorUserId: '',
  targetUserId: '',
  limit: 25,
}

function getSafeAuditError(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Loading audit records timed out. Please retry.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 403) {
      return 'Manager permission is required to view audit records.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The server encountered an error while loading audit records.'
    }
    return error.message
  }
  return 'An unexpected error occurred while loading audit records.'
}

function getActionPillClass(action: AuditAction): string {
  switch (action) {
    case 'CREATE_USER':
      return 'mgr-pill mgr-pill--action-create'
    case 'UPDATE_USER':
      return 'mgr-pill mgr-pill--action-update'
    case 'ROLE_CHANGE':
      return 'mgr-pill mgr-pill--action-role'
    case 'PASSWORD_RESET':
      return 'mgr-pill mgr-pill--action-reset'
    case 'DEACTIVATE_USER':
      return 'mgr-pill mgr-pill--action-deactivate'
  }
}

function sanitizeDetailsValue(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(sanitizeDetailsValue)
  }
  if (typeof value === 'object' && value !== null) {
    const cleaned: Record<string, unknown> = {}
    for (const [key, entryValue] of Object.entries(
      value as Record<string, unknown>,
    )) {
      cleaned[key] = REDACTED_KEYS.has(key.trim().toLowerCase())
        ? '[REDACTED]'
        : sanitizeDetailsValue(entryValue)
    }
    return cleaned
  }
  return value
}

function formatAuditDetails(details: Record<string, unknown> | string): string {
  if (typeof details === 'string') {
    return details
  }
  try {
    return JSON.stringify(sanitizeDetailsValue(details), null, 2)
  } catch {
    return 'Unable to display audit details.'
  }
}

function parsePositiveInt(raw: string): number | undefined | 'invalid' {
  const trimmed = raw.trim()
  if (trimmed.length === 0) {
    return undefined
  }
  if (!/^\d+$/.test(trimmed)) {
    return 'invalid'
  }
  const parsed = Number.parseInt(trimmed, 10)
  if (!Number.isSafeInteger(parsed) || parsed < 1) {
    return 'invalid'
  }
  return parsed
}

export function AuditLogsPage() {
  const [draft, setDraft] = useState<FilterDraft>(DEFAULT_FILTER_DRAFT)
  const [filterError, setFilterError] = useState<string | null>(null)
  const [activeQuery, setActiveQuery] = useState<AuditLogQuery>({
    limit: DEFAULT_FILTER_DRAFT.limit,
    offset: 0,
  })
  const [reloadCount, setReloadCount] = useState<number>(0)
  const [state, setState] = useState<LoadState>({ status: 'loading' })

  useEffect(() => {
    let active = true

    getAuditLogs(activeQuery)
      .then((response) => {
        if (active) {
          setState({
            status: 'success',
            logs: response.audit_logs,
            total: response.total,
            limit: response.limit,
            offset: response.offset,
          })
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setState({
            status: 'error',
            message: getSafeAuditError(error),
          })
        }
      })

    return () => {
      active = false
    }
  }, [activeQuery, reloadCount])

  const triggerReload = () => {
    setState({ status: 'loading' })
    setReloadCount((count) => count + 1)
  }

  const handleApplyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFilterError(null)

    const parsedActor = parsePositiveInt(draft.actorUserId)
    if (parsedActor === 'invalid') {
      setFilterError('Actor user ID must be a positive integer.')
      return
    }
    const parsedTarget = parsePositiveInt(draft.targetUserId)
    if (parsedTarget === 'invalid') {
      setFilterError('Target user ID must be a positive integer.')
      return
    }

    const nextQuery: AuditLogQuery = {
      limit: draft.limit,
      offset: 0,
    }
    if (draft.action !== '') {
      nextQuery.action = draft.action
    }
    if (parsedActor !== undefined) {
      nextQuery.actor_user_id = parsedActor
    }
    if (parsedTarget !== undefined) {
      nextQuery.target_user_id = parsedTarget
    }

    setState({ status: 'loading' })
    setActiveQuery(nextQuery)
  }

  const handleClearFilters = () => {
    setFilterError(null)
    setDraft(DEFAULT_FILTER_DRAFT)
    setState({ status: 'loading' })
    setActiveQuery({ limit: DEFAULT_FILTER_DRAFT.limit, offset: 0 })
  }

  const handlePageChange = (newOffset: number) => {
    setState({ status: 'loading' })
    setActiveQuery((prev) => ({
      ...prev,
      offset: Math.max(0, newOffset),
    }))
  }

  const hasActiveFilters =
    activeQuery.action !== undefined ||
    activeQuery.actor_user_id !== undefined ||
    activeQuery.target_user_id !== undefined

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Read-only record of user administration actions recorded by the
            backend. Passwords, password hashes, tokens, and secrets are never
            stored in audit records.
          </p>
        </div>
        <button
          type="button"
          className="mgr-btn"
          onClick={triggerReload}
          disabled={state.status === 'loading'}
        >
          {state.status === 'loading' ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {/* Filters supported by GET /users/audit-logs */}
      <section className="mgr-panel" aria-label="Audit record filters">
        <form onSubmit={handleApplyFilters} noValidate>
          <div className="admin-filter-grid">
            <div className="admin-field">
              <label className="admin-label" htmlFor="audit-action-filter">
                Action
              </label>
              <select
                id="audit-action-filter"
                className="admin-select"
                value={draft.action}
                onChange={(event) =>
                  setDraft((prev) => ({
                    ...prev,
                    action: event.target.value as AuditAction | '',
                  }))
                }
              >
                <option value="">All actions</option>
                {AUDIT_ACTIONS.map((action) => (
                  <option key={action} value={action}>
                    {action}
                  </option>
                ))}
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="audit-actor-filter">
                Actor User ID
              </label>
              <input
                id="audit-actor-filter"
                type="text"
                inputMode="numeric"
                className="admin-input"
                placeholder="e.g. 1"
                value={draft.actorUserId}
                onChange={(event) =>
                  setDraft((prev) => ({
                    ...prev,
                    actorUserId: event.target.value,
                  }))
                }
              />
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="audit-target-filter">
                Target User ID
              </label>
              <input
                id="audit-target-filter"
                type="text"
                inputMode="numeric"
                className="admin-input"
                placeholder="e.g. 2"
                value={draft.targetUserId}
                onChange={(event) =>
                  setDraft((prev) => ({
                    ...prev,
                    targetUserId: event.target.value,
                  }))
                }
              />
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="audit-limit-filter">
                Rows per page
              </label>
              <select
                id="audit-limit-filter"
                className="admin-select"
                value={draft.limit}
                onChange={(event) =>
                  setDraft((prev) => ({
                    ...prev,
                    limit: Number.parseInt(event.target.value, 10),
                  }))
                }
              >
                {PAGE_SIZE_OPTIONS.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </div>

            <div className="admin-filter-actions">
              <button type="submit" className="mgr-btn mgr-btn--primary">
                Apply Filters
              </button>
              <button
                type="button"
                className="mgr-btn"
                onClick={handleClearFilters}
              >
                Clear
              </button>
            </div>
          </div>

          {filterError && (
            <p
              className="admin-field-error"
              role="alert"
              style={{ marginTop: '10px' }}
            >
              {filterError}
            </p>
          )}
        </form>
      </section>

      {state.status === 'loading' && (
        <div className="mgr-state-card" role="status" aria-live="polite">
          <div className="mgr-spinner" aria-hidden="true" />
          <p className="mgr-state-title">Loading audit records...</p>
          <p className="mgr-state-message">
            Fetching audit logs from the FastAPI backend.
          </p>
        </div>
      )}

      {state.status === 'error' && (
        <div
          className="mgr-state-card mgr-state-card--error"
          role="alert"
          aria-live="assertive"
        >
          <p className="mgr-state-title">Unable to load audit records</p>
          <p className="mgr-state-message">{state.message}</p>
          <button
            type="button"
            className="mgr-btn mgr-btn--primary"
            onClick={triggerReload}
          >
            Retry
          </button>
        </div>
      )}

      {state.status === 'success' && state.logs.length === 0 && (
        <div className="mgr-state-card">
          <p className="mgr-state-title">No audit records found</p>
          <p className="mgr-state-message">
            {hasActiveFilters
              ? 'No audit records match the selected filters.'
              : 'No user administration audit records have been recorded yet.'}
          </p>
          <div className="admin-actions-row">
            {hasActiveFilters && (
              <button
                type="button"
                className="mgr-btn"
                onClick={handleClearFilters}
              >
                Clear Filters
              </button>
            )}
            <button
              type="button"
              className="mgr-btn mgr-btn--primary"
              onClick={triggerReload}
            >
              Refresh
            </button>
          </div>
        </div>
      )}

      {state.status === 'success' && state.logs.length > 0 && (
        <section className="mgr-panel">
          <div className="mgr-panel-header">
            <div>
              <h2 className="mgr-panel-title">Audit Log Entries</h2>
              <p className="mgr-panel-note">
                Showing {formatInteger(state.offset + 1)}–
                {formatInteger(state.offset + state.logs.length)} of{' '}
                {formatInteger(state.total)} matching record
                {state.total === 1 ? '' : 's'}.
              </p>
            </div>
          </div>

          <div className="mgr-table-scroll">
            <table className="mgr-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Timestamp</th>
                  <th>Action</th>
                  <th>Actor</th>
                  <th>Target User</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {state.logs.map((entry) => (
                  <tr key={entry.audit_id}>
                    <td className="mgr-code">#{entry.audit_id}</td>
                    <td>{formatDateTime(entry.action_timestamp)}</td>
                    <td>
                      <span className={getActionPillClass(entry.action)}>
                        {entry.action}
                      </span>
                    </td>
                    <td>
                      <div className="admin-user-cell">
                        <strong>{entry.actor_full_name}</strong>
                        <span className="admin-cell-sub">
                          {entry.actor_email} · #{entry.actor_user_id}
                        </span>
                      </div>
                    </td>
                    <td>
                      <div className="admin-user-cell">
                        <strong>{entry.target_full_name}</strong>
                        <span className="admin-cell-sub">
                          {entry.target_email} · #{entry.target_user_id}
                        </span>
                      </div>
                    </td>
                    <td>
                      <pre className="admin-audit-details">
                        {formatAuditDetails(entry.details)}
                      </pre>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="admin-pagination">
            <span>
              Page {formatInteger(Math.floor(state.offset / state.limit) + 1)}{' '}
              of{' '}
              {formatInteger(Math.max(1, Math.ceil(state.total / state.limit)))}
            </span>
            <div className="admin-pagination-controls">
              <button
                type="button"
                className="mgr-btn admin-btn-sm"
                onClick={() => handlePageChange(state.offset - state.limit)}
                disabled={state.offset === 0}
              >
                Previous
              </button>
              <button
                type="button"
                className="mgr-btn admin-btn-sm"
                onClick={() => handlePageChange(state.offset + state.limit)}
                disabled={state.offset + state.limit >= state.total}
              >
                Next
              </button>
            </div>
          </div>
        </section>
      )}
    </div>
  )
}

export default AuditLogsPage
