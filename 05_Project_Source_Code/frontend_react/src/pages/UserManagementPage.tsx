import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../hooks/useAuth.ts'
import {
  createUser,
  deactivateUser,
  getUsers,
  isApiError,
  updateUser,
} from '../services/index.ts'
import type {
  CreateUserRequest,
  UpdateUserRequest,
  UserPublic,
  UserRole,
} from '../types/index.ts'
import { formatDateTime, formatInteger } from '../utils/formatters.ts'
import './ManagerPages.css'
import './AdminPages.css'

const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; users: UserPublic[]; total: number }

interface FeedbackBanner {
  level: 'success' | 'error'
  message: string
}

interface CreateFormState {
  full_name: string
  email: string
  username: string
  password: string
  role: UserRole
}

interface EditFormState {
  full_name: string
  email: string
  username: string
  clearUsername: boolean
  role: UserRole
}

interface FormFieldErrors {
  full_name?: string
  email?: string
  password?: string
}

const INITIAL_CREATE_FORM: CreateFormState = {
  full_name: '',
  email: '',
  username: '',
  password: '',
  role: 'RETENTION_EMPLOYEE',
}

function getSafeAdminError(error: unknown, fallback: string): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'The request timed out. Please retry.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 403) {
      return 'Manager permission is required for user administration.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The server encountered an error while processing this request.'
    }
    return error.message
  }
  return fallback
}

export function UserManagementPage() {
  const { user: currentUser } = useAuth()
  const [reloadCount, setReloadCount] = useState<number>(0)
  const [state, setState] = useState<LoadState>({ status: 'loading' })
  const [feedback, setFeedback] = useState<FeedbackBanner | null>(null)

  // Create form state
  const [showCreateForm, setShowCreateForm] = useState<boolean>(false)
  const [createForm, setCreateForm] = useState<CreateFormState>(INITIAL_CREATE_FORM)
  const [showCreatePassword, setShowCreatePassword] = useState<boolean>(false)
  const [createErrors, setCreateErrors] = useState<FormFieldErrors>({})
  const [isCreating, setIsCreating] = useState<boolean>(false)

  // Edit form state (no password-reset field per approved scope)
  const [editingUser, setEditingUser] = useState<UserPublic | null>(null)
  const [editForm, setEditForm] = useState<EditFormState | null>(null)
  const [editErrors, setEditErrors] = useState<FormFieldErrors>({})
  const [isUpdating, setIsUpdating] = useState<boolean>(false)

  // Deactivation confirmation modal state
  const [confirmDeactivateUser, setConfirmDeactivateUser] =
    useState<UserPublic | null>(null)
  const [isDeactivating, setIsDeactivating] = useState<boolean>(false)

  useEffect(() => {
    let active = true

    getUsers()
      .then((response) => {
        if (active) {
          setState({
            status: 'success',
            users: response.users,
            total: response.total,
          })
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setState({
            status: 'error',
            message: getSafeAdminError(
              error,
              'Failed to load user accounts.',
            ),
          })
        }
      })

    return () => {
      active = false
    }
  }, [reloadCount])

  // Allow dismissing the deactivation confirmation modal with Escape.
  useEffect(() => {
    if (!confirmDeactivateUser || isDeactivating) {
      return
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setConfirmDeactivateUser(null)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [confirmDeactivateUser, isDeactivating])

  const refreshUsers = () => {
    setState({ status: 'loading' })
    setReloadCount((count) => count + 1)
  }

  const openCreateForm = () => {
    setEditingUser(null)
    setEditForm(null)
    setEditErrors({})
    setCreateForm(INITIAL_CREATE_FORM)
    setCreateErrors({})
    setShowCreatePassword(false)
    setShowCreateForm(true)
    setFeedback(null)
  }

  const closeCreateForm = () => {
    setShowCreateForm(false)
    setCreateForm(INITIAL_CREATE_FORM)
    setCreateErrors({})
    setShowCreatePassword(false)
  }

  const openEditForm = (target: UserPublic) => {
    closeCreateForm()
    setEditingUser(target)
    setEditForm({
      full_name: target.full_name,
      email: target.email,
      username: target.username ?? '',
      clearUsername: false,
      role: target.role,
    })
    setEditErrors({})
    setFeedback(null)
  }

  const closeEditForm = () => {
    setEditingUser(null)
    setEditForm(null)
    setEditErrors({})
  }

  const validateProfileFields = (
    fullName: string,
    email: string,
  ): FormFieldErrors => {
    const errors: FormFieldErrors = {}
    if (fullName.trim().length === 0) {
      errors.full_name = 'Full name is required.'
    }
    const trimmedEmail = email.trim()
    if (trimmedEmail.length === 0 || !EMAIL_PATTERN.test(trimmedEmail)) {
      errors.email = 'Please enter a valid email address.'
    }
    return errors
  }

  const handleCreateSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (isCreating) {
      return
    }

    setFeedback(null)
    const errors = validateProfileFields(createForm.full_name, createForm.email)
    if (createForm.password.length === 0) {
      errors.password = 'Password is required.'
    }
    setCreateErrors(errors)
    if (errors.full_name || errors.email || errors.password) {
      return
    }

    const trimmedUsername = createForm.username.trim()
    const payload: CreateUserRequest = {
      full_name: createForm.full_name.trim(),
      email: createForm.email.trim(),
      password: createForm.password,
      role: createForm.role,
    }
    if (trimmedUsername.length > 0) {
      payload.username = trimmedUsername
    }

    setIsCreating(true)
    try {
      const created = await createUser(payload)
      closeCreateForm()
      setFeedback({
        level: 'success',
        message: `User account created for ${created.full_name} (${created.email}).`,
      })
      refreshUsers()
    } catch (error: unknown) {
      setFeedback({
        level: 'error',
        message: getSafeAdminError(error, 'Failed to create user account.'),
      })
    } finally {
      setIsCreating(false)
    }
  }

  const handleEditSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (isUpdating || !editingUser || !editForm) {
      return
    }

    setFeedback(null)
    const errors = validateProfileFields(editForm.full_name, editForm.email)
    setEditErrors(errors)
    if (errors.full_name || errors.email) {
      return
    }

    const payload: UpdateUserRequest = {}
    const nextName = editForm.full_name.trim()
    const nextEmail = editForm.email.trim().toLowerCase()

    if (nextName !== editingUser.full_name) {
      payload.full_name = nextName
    }
    if (nextEmail !== editingUser.email.toLowerCase()) {
      payload.email = editForm.email.trim()
    }
    if (editForm.role !== editingUser.role) {
      payload.role = editForm.role
    }

    // Preserve backend `model_fields_set` username semantics:
    // - Omit `username` if unchanged.
    // - Send `username: null` to explicitly clear it.
    if (editForm.clearUsername) {
      if (editingUser.username !== null) {
        payload.username = null
      }
    } else {
      const trimmedUsername = editForm.username.trim()
      const currentUsername = editingUser.username ?? ''
      if (trimmedUsername !== currentUsername) {
        payload.username = trimmedUsername.length > 0 ? trimmedUsername : null
      }
    }

    if (Object.keys(payload).length === 0) {
      setFeedback({
        level: 'error',
        message: 'No changes detected to update.',
      })
      return
    }

    setIsUpdating(true)
    try {
      const updated = await updateUser(editingUser.user_id, payload)
      closeEditForm()
      setFeedback({
        level: 'success',
        message: `Updated user account for ${updated.full_name} (${updated.email}).`,
      })
      refreshUsers()
    } catch (error: unknown) {
      setFeedback({
        level: 'error',
        message: getSafeAdminError(error, 'Failed to update user account.'),
      })
    } finally {
      setIsUpdating(false)
    }
  }

  const handleConfirmDeactivate = async () => {
    if (!confirmDeactivateUser || isDeactivating) {
      return
    }

    setIsDeactivating(true)
    setFeedback(null)
    try {
      const deactivated = await deactivateUser(confirmDeactivateUser.user_id)
      setConfirmDeactivateUser(null)
      if (editingUser?.user_id === deactivated.user_id) {
        closeEditForm()
      }
      setFeedback({
        level: 'success',
        message: `Deactivated account for ${deactivated.full_name} (${deactivated.email}).`,
      })
      refreshUsers()
    } catch (error: unknown) {
      setConfirmDeactivateUser(null)
      setFeedback({
        level: 'error',
        message: getSafeAdminError(
          error,
          'Failed to deactivate user account.',
        ),
      })
    } finally {
      setIsDeactivating(false)
    }
  }

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Manage registered Manager and Retention Employee accounts. Password
            hashes and credentials are never returned by the backend.
          </p>
        </div>
        <div className="admin-actions-row">
          <button
            type="button"
            className="mgr-btn"
            onClick={refreshUsers}
            disabled={state.status === 'loading'}
          >
            {state.status === 'loading' ? 'Refreshing...' : 'Refresh'}
          </button>
          <button
            type="button"
            className="mgr-btn mgr-btn--primary"
            onClick={openCreateForm}
            disabled={showCreateForm}
          >
            Create User
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`admin-banner ${
            feedback.level === 'success'
              ? 'admin-banner--success'
              : 'admin-banner--error'
          }`}
          role={feedback.level === 'error' ? 'alert' : 'status'}
          aria-live={feedback.level === 'error' ? 'assertive' : 'polite'}
        >
          <span>{feedback.message}</span>
          <button
            type="button"
            className="admin-banner-dismiss"
            onClick={() => setFeedback(null)}
            aria-label="Dismiss message"
          >
            &times;
          </button>
        </div>
      )}

      {/* Create User Form */}
      {showCreateForm && (
        <section className="mgr-panel" aria-labelledby="create-user-heading">
          <div className="mgr-panel-header">
            <div>
              <h2 id="create-user-heading" className="mgr-panel-title">
                Create User Account
              </h2>
              <p className="mgr-panel-note">
                New accounts are created as Active and recorded in Audit Logs.
              </p>
            </div>
          </div>

          <form onSubmit={handleCreateSubmit} noValidate aria-busy={isCreating}>
            <div className="admin-form-grid">
              <div className="admin-field">
                <label className="admin-label" htmlFor="create-full-name">
                  Full name
                </label>
                <input
                  id="create-full-name"
                  type="text"
                  className={`admin-input${
                    createErrors.full_name ? ' admin-input--invalid' : ''
                  }`}
                  value={createForm.full_name}
                  onChange={(event) => {
                    setCreateForm((prev) => ({
                      ...prev,
                      full_name: event.target.value,
                    }))
                    if (createErrors.full_name) {
                      setCreateErrors((prev) => ({
                        ...prev,
                        full_name: undefined,
                      }))
                    }
                  }}
                  disabled={isCreating}
                  required
                />
                {createErrors.full_name && (
                  <p className="admin-field-error" role="alert">
                    {createErrors.full_name}
                  </p>
                )}
              </div>

              <div className="admin-field">
                <label className="admin-label" htmlFor="create-email">
                  Email address
                </label>
                <input
                  id="create-email"
                  type="email"
                  className={`admin-input${
                    createErrors.email ? ' admin-input--invalid' : ''
                  }`}
                  value={createForm.email}
                  onChange={(event) => {
                    setCreateForm((prev) => ({
                      ...prev,
                      email: event.target.value,
                    }))
                    if (createErrors.email) {
                      setCreateErrors((prev) => ({
                        ...prev,
                        email: undefined,
                      }))
                    }
                  }}
                  autoComplete="off"
                  disabled={isCreating}
                  required
                />
                {createErrors.email && (
                  <p className="admin-field-error" role="alert">
                    {createErrors.email}
                  </p>
                )}
              </div>

              <div className="admin-field">
                <label className="admin-label" htmlFor="create-username">
                  Username (optional)
                </label>
                <input
                  id="create-username"
                  type="text"
                  className="admin-input"
                  value={createForm.username}
                  onChange={(event) =>
                    setCreateForm((prev) => ({
                      ...prev,
                      username: event.target.value,
                    }))
                  }
                  autoComplete="off"
                  disabled={isCreating}
                />
                <span className="admin-hint">
                  Leave blank to create an account without a username.
                </span>
              </div>

              <div className="admin-field">
                <label className="admin-label" htmlFor="create-role">
                  Role
                </label>
                <select
                  id="create-role"
                  className="admin-select"
                  value={createForm.role}
                  onChange={(event) =>
                    setCreateForm((prev) => ({
                      ...prev,
                      role: event.target.value as UserRole,
                    }))
                  }
                  disabled={isCreating}
                >
                  <option value="RETENTION_EMPLOYEE">
                    Customer Retention Employee
                  </option>
                  <option value="MANAGER">Manager</option>
                </select>
              </div>

              <div className="admin-field admin-field--full">
                <label className="admin-label" htmlFor="create-password">
                  Initial password
                </label>
                <div className="admin-password-wrap">
                  <input
                    id="create-password"
                    type={showCreatePassword ? 'text' : 'password'}
                    className={`admin-input${
                      createErrors.password ? ' admin-input--invalid' : ''
                    }`}
                    value={createForm.password}
                    onChange={(event) => {
                      setCreateForm((prev) => ({
                        ...prev,
                        password: event.target.value,
                      }))
                      if (createErrors.password) {
                        setCreateErrors((prev) => ({
                          ...prev,
                          password: undefined,
                        }))
                      }
                    }}
                    autoComplete="new-password"
                    disabled={isCreating}
                    required
                  />
                  <button
                    type="button"
                    className="admin-password-toggle"
                    onClick={() => setShowCreatePassword((prev) => !prev)}
                    aria-label={
                      showCreatePassword ? 'Hide password' : 'Show password'
                    }
                    aria-pressed={showCreatePassword}
                    disabled={isCreating}
                  >
                    {showCreatePassword ? 'Hide' : 'Show'}
                  </button>
                </div>
                <span className="admin-hint">
                  Password policy is enforced by the backend upon submission.
                </span>
                {createErrors.password && (
                  <p className="admin-field-error" role="alert">
                    {createErrors.password}
                  </p>
                )}
              </div>
            </div>

            <div className="admin-form-footer">
              <button
                type="button"
                className="mgr-btn"
                onClick={closeCreateForm}
                disabled={isCreating}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="mgr-btn mgr-btn--primary"
                disabled={isCreating}
              >
                {isCreating ? 'Creating...' : 'Create Account'}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* Edit User Form (no password-reset control per Step 10 scope) */}
      {editingUser && editForm && (
        <section className="mgr-panel" aria-labelledby="edit-user-heading">
          <div className="mgr-panel-header">
            <div>
              <h2 id="edit-user-heading" className="mgr-panel-title">
                Edit User: {editingUser.full_name}
              </h2>
              <p className="mgr-panel-note">
                Only modified fields are sent. Leave username unchanged to keep
                its existing value, or check &ldquo;Clear username&rdquo; to
                remove it explicitly.
              </p>
            </div>
          </div>

          <form onSubmit={handleEditSubmit} noValidate aria-busy={isUpdating}>
            <div className="admin-form-grid">
              <div className="admin-field">
                <label className="admin-label" htmlFor="edit-full-name">
                  Full name
                </label>
                <input
                  id="edit-full-name"
                  type="text"
                  className={`admin-input${
                    editErrors.full_name ? ' admin-input--invalid' : ''
                  }`}
                  value={editForm.full_name}
                  onChange={(event) => {
                    setEditForm((prev) =>
                      prev ? { ...prev, full_name: event.target.value } : prev,
                    )
                    if (editErrors.full_name) {
                      setEditErrors((prev) => ({
                        ...prev,
                        full_name: undefined,
                      }))
                    }
                  }}
                  disabled={isUpdating}
                  required
                />
                {editErrors.full_name && (
                  <p className="admin-field-error" role="alert">
                    {editErrors.full_name}
                  </p>
                )}
              </div>

              <div className="admin-field">
                <label className="admin-label" htmlFor="edit-email">
                  Email address
                </label>
                <input
                  id="edit-email"
                  type="email"
                  className={`admin-input${
                    editErrors.email ? ' admin-input--invalid' : ''
                  }`}
                  value={editForm.email}
                  onChange={(event) => {
                    setEditForm((prev) =>
                      prev ? { ...prev, email: event.target.value } : prev,
                    )
                    if (editErrors.email) {
                      setEditErrors((prev) => ({
                        ...prev,
                        email: undefined,
                      }))
                    }
                  }}
                  disabled={isUpdating}
                  required
                />
                {editErrors.email && (
                  <p className="admin-field-error" role="alert">
                    {editErrors.email}
                  </p>
                )}
              </div>

              <div className="admin-field">
                <label className="admin-label" htmlFor="edit-username">
                  Username
                </label>
                <input
                  id="edit-username"
                  type="text"
                  className="admin-input"
                  value={editForm.clearUsername ? '' : editForm.username}
                  onChange={(event) =>
                    setEditForm((prev) =>
                      prev
                        ? {
                            ...prev,
                            username: event.target.value,
                            clearUsername: false,
                          }
                        : prev,
                    )
                  }
                  disabled={isUpdating || editForm.clearUsername}
                />
                {editingUser.username !== null && (
                  <label className="admin-checkbox-row">
                    <input
                      type="checkbox"
                      checked={editForm.clearUsername}
                      onChange={(event) =>
                        setEditForm((prev) =>
                          prev
                            ? { ...prev, clearUsername: event.target.checked }
                            : prev,
                        )
                      }
                      disabled={isUpdating}
                    />
                    <span>Clear existing username (sends null)</span>
                  </label>
                )}
              </div>

              <div className="admin-field">
                <label className="admin-label" htmlFor="edit-role">
                  Role
                </label>
                <select
                  id="edit-role"
                  className="admin-select"
                  value={editForm.role}
                  onChange={(event) =>
                    setEditForm((prev) =>
                      prev
                        ? { ...prev, role: event.target.value as UserRole }
                        : prev,
                    )
                  }
                  disabled={isUpdating}
                >
                  <option value="RETENTION_EMPLOYEE">
                    Customer Retention Employee
                  </option>
                  <option value="MANAGER">Manager</option>
                </select>
                <span className="admin-hint">
                  Backend prevents demoting the last active Manager account.
                </span>
              </div>
            </div>

            <div className="admin-form-footer">
              <button
                type="button"
                className="mgr-btn"
                onClick={closeEditForm}
                disabled={isUpdating}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="mgr-btn mgr-btn--primary"
                disabled={isUpdating}
              >
                {isUpdating ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* Loading / Error / Data Table */}
      {state.status === 'loading' && (
        <div className="mgr-state-card" role="status" aria-live="polite">
          <div className="mgr-spinner" aria-hidden="true" />
          <p className="mgr-state-title">Loading user accounts...</p>
          <p className="mgr-state-message">
            Fetching registered accounts from the FastAPI backend.
          </p>
        </div>
      )}

      {state.status === 'error' && (
        <div
          className="mgr-state-card mgr-state-card--error"
          role="alert"
          aria-live="assertive"
        >
          <p className="mgr-state-title">Unable to load user accounts</p>
          <p className="mgr-state-message">{state.message}</p>
          <button
            type="button"
            className="mgr-btn mgr-btn--primary"
            onClick={refreshUsers}
          >
            Retry
          </button>
        </div>
      )}

      {state.status === 'success' && state.users.length === 0 && (
        <div className="mgr-state-card">
          <p className="mgr-state-title">No user accounts found</p>
          <p className="mgr-state-message">
            The backend returned zero registered user accounts.
          </p>
          <button
            type="button"
            className="mgr-btn mgr-btn--primary"
            onClick={refreshUsers}
          >
            Refresh
          </button>
        </div>
      )}

      {state.status === 'success' && state.users.length > 0 && (
        <section className="mgr-panel">
          <div className="mgr-panel-header">
            <div>
              <h2 className="mgr-panel-title">Registered Users</h2>
              <p className="mgr-panel-note">
                Showing {formatInteger(state.total)} account
                {state.total === 1 ? '' : 's'}. Backend enforces self-deactivation
                and last-active-Manager protections.
              </p>
            </div>
          </div>

          <div className="mgr-table-scroll">
            <table className="mgr-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>User</th>
                  <th>Username</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Updated</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {state.users.map((account) => {
                  const isSelf = currentUser?.user_id === account.user_id
                  const disableDeactivate = !account.is_active || isSelf
                  return (
                    <tr key={account.user_id}>
                      <td className="mgr-code">#{account.user_id}</td>
                      <td>
                        <div className="admin-user-cell">
                          <span className="admin-user-name-line">
                            <strong>{account.full_name}</strong>
                            {isSelf && (
                              <span className="mgr-pill mgr-pill--you">
                                You
                              </span>
                            )}
                          </span>
                          <span className="admin-cell-sub">
                            {account.email}
                          </span>
                        </div>
                      </td>
                      <td>
                        {account.username ? (
                          <span className="mgr-code">{account.username}</span>
                        ) : (
                          <span className="admin-cell-sub">—</span>
                        )}
                      </td>
                      <td>
                        <span
                          className={`mgr-pill ${
                            account.role === 'MANAGER'
                              ? 'mgr-pill--role-manager'
                              : 'mgr-pill--role-employee'
                          }`}
                        >
                          {account.role_display}
                        </span>
                      </td>
                      <td>
                        <span
                          className={`mgr-pill ${
                            account.is_active
                              ? 'mgr-pill--active'
                              : 'mgr-pill--inactive'
                          }`}
                        >
                          {account.account_status}
                        </span>
                      </td>
                      <td>{formatDateTime(account.updated_at)}</td>
                      <td>
                        <div className="admin-row-actions">
                          <button
                            type="button"
                            className="mgr-btn admin-btn-sm"
                            onClick={() => openEditForm(account)}
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            className="mgr-btn admin-btn-sm admin-btn--danger"
                            onClick={() => setConfirmDeactivateUser(account)}
                            disabled={disableDeactivate}
                            title={
                              isSelf
                                ? 'You cannot deactivate your own account.'
                                : !account.is_active
                                  ? 'Account is already inactive.'
                                  : undefined
                            }
                          >
                            Deactivate
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Deactivation Confirmation Modal */}
      {confirmDeactivateUser && (
        <div
          className="admin-modal-backdrop"
          role="presentation"
          onClick={() => {
            if (!isDeactivating) {
              setConfirmDeactivateUser(null)
            }
          }}
        >
          <div
            className="admin-modal"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="deactivate-modal-title"
            aria-describedby="deactivate-modal-desc"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="deactivate-modal-title" className="admin-modal-title">
              Confirm account deactivation
            </h2>
            <p id="deactivate-modal-desc" className="admin-modal-body">
              Deactivating this account blocks future logins and revokes access
              on the user&rsquo;s next protected API request. This action is
              recorded in Audit Logs.
            </p>
            <div className="admin-modal-target">
              <strong>{confirmDeactivateUser.full_name}</strong>
              <span>{confirmDeactivateUser.email}</span>
              <span className="admin-cell-sub">
                Role: {confirmDeactivateUser.role_display}
              </span>
            </div>
            <div className="admin-modal-actions">
              <button
                type="button"
                className="mgr-btn"
                onClick={() => setConfirmDeactivateUser(null)}
                disabled={isDeactivating}
              >
                Cancel
              </button>
              <button
                type="button"
                className="mgr-btn admin-btn--danger-solid"
                onClick={handleConfirmDeactivate}
                disabled={isDeactivating}
              >
                {isDeactivating ? 'Deactivating...' : 'Confirm Deactivate'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default UserManagementPage
