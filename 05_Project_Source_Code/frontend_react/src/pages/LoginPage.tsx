import {
  useRef,
  useState,
  type FormEvent,
} from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { resolvePostLoginPath } from '../components/layout/navigation.ts'
import { useAuth } from '../hooks/useAuth.ts'
import { isApiError } from '../services/index.ts'
import type { LoginRequest } from '../types/index.ts'
import './LoginPage.css'

interface FieldErrors {
  identifier?: string
  password?: string
}

function getSafeLoginErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'The sign-in request timed out. Please check your connection and try again.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the authentication service. Please verify the backend server is running and try again.'
    }
    if (error.status === 401) {
      return 'Invalid email address, username, or password. Please try again.'
    }
    if (error.status === 403) {
      return 'This account is deactivated. Please contact your Manager for assistance.'
    }
    if (error.status === 400 || error.status === 422) {
      return 'Please enter a valid email address or username and password.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The authentication service encountered an unexpected error. Please try again later.'
    }
  }
  return 'Unable to sign in right now. Please try again.'
}

export function LoginPage() {
  const { login, isLoading, authNotice, clearAuthNotice } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [identifier, setIdentifier] = useState<string>('')
  const [password, setPassword] = useState<string>('')
  const [showPassword, setShowPassword] = useState<boolean>(false)
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)

  const identifierInputRef = useRef<HTMLInputElement>(null)
  const passwordInputRef = useRef<HTMLInputElement>(null)

  const validate = (): FieldErrors => {
    const errors: FieldErrors = {}
    if (identifier.trim().length === 0) {
      errors.identifier = 'Please enter your email address or username.'
    }
    if (password.length === 0) {
      errors.password = 'Please enter your password.'
    }
    return errors
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (isLoading) {
      return
    }

    setFormError(null)
    const validationErrors = validate()
    setFieldErrors(validationErrors)

    if (validationErrors.identifier) {
      identifierInputRef.current?.focus()
      return
    }
    if (validationErrors.password) {
      passwordInputRef.current?.focus()
      return
    }

    const credentials: LoginRequest = {
      identifier: identifier.trim(),
      password,
    }

    try {
      const authenticatedUser = await login(credentials)
      setPassword('')
      const destination = resolvePostLoginPath(
        location.state,
        authenticatedUser.role,
      )
      navigate(destination, { replace: true })
    } catch (error: unknown) {
      setFormError(getSafeLoginErrorMessage(error))
    }
  }

  const handleIdentifierChange = (value: string) => {
    setIdentifier(value)
    if (fieldErrors.identifier) {
      setFieldErrors((prev) => ({ ...prev, identifier: undefined }))
    }
    if (formError) {
      setFormError(null)
    }
  }

  const handlePasswordChange = (value: string) => {
    setPassword(value)
    if (fieldErrors.password) {
      setFieldErrors((prev) => ({ ...prev, password: undefined }))
    }
    if (formError) {
      setFormError(null)
    }
  }

  return (
    <div className="login-page">
      <aside className="login-brand-panel" aria-label="Application overview">
        <div className="login-brand-header">
          <div className="login-logo-badge">
            <img
              src="/mouritech-logo.png"
              alt="Mouri Tech"
              className="login-logo-img"
            />
          </div>
          <span className="login-brand-label">Customer Retention Platform</span>
        </div>

        <div className="login-brand-content">
          <h1 className="login-brand-title">
            Customer Churn Prediction System
          </h1>
          <p className="login-brand-subtitle">
            Enterprise analytics workspace supporting customer churn risk
            assessment, explainable contributing factors, and authorized
            retention operations.
          </p>

          <ul className="login-feature-list">
            <li>
              <span className="login-feature-dot" aria-hidden="true" />
              Role-based access enforced by the backend service
            </li>
            <li>
              <span className="login-feature-dot" aria-hidden="true" />
              In-memory session tokens with server-side revocation
            </li>
            <li>
              <span className="login-feature-dot" aria-hidden="true" />
              Decision-support insights for human retention teams
            </li>
          </ul>
        </div>

        <p className="login-brand-footer">
          Authorized internal use only. Final retention decisions remain with
          authorized staff.
        </p>
      </aside>

      <main className="login-form-panel">
        <div className="login-card">
          <div className="login-mobile-brand">
            <img
              src="/mouritech-logo.png"
              alt="Mouri Tech"
              className="login-logo-img--mobile"
            />
            <span>Customer Churn Prediction System</span>
          </div>

          <header className="login-card-header">
            <h2 className="login-heading">Sign in</h2>
            <p className="login-description">
              Enter your email address or username and password to access your
              authorized workspace.
            </p>
          </header>

          {authNotice && (
            <div
              className={`login-alert ${
                authNotice.level === 'success'
                  ? 'login-alert--success'
                  : 'login-alert--warning'
              }`}
              role="status"
              aria-live="polite"
            >
              <span>{authNotice.message}</span>
              <button
                type="button"
                className="login-alert-dismiss"
                onClick={clearAuthNotice}
                aria-label="Dismiss notification"
              >
                &times;
              </button>
            </div>
          )}

          {formError && (
            <div
              className="login-alert login-alert--error"
              role="alert"
              aria-live="assertive"
            >
              <span>{formError}</span>
            </div>
          )}

          <form
            className="login-form"
            onSubmit={handleSubmit}
            noValidate
            aria-busy={isLoading}
          >
            <div className="login-field">
              <label className="login-label" htmlFor="login-identifier">
                Email or username
              </label>
              <input
                ref={identifierInputRef}
                id="login-identifier"
                name="identifier"
                type="text"
                className={`login-input${
                  fieldErrors.identifier ? ' login-input--invalid' : ''
                }`}
                value={identifier}
                onChange={(event) => handleIdentifierChange(event.target.value)}
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                placeholder="name@company.com or username"
                disabled={isLoading}
                required
                aria-required="true"
                aria-invalid={Boolean(fieldErrors.identifier)}
                aria-describedby={
                  fieldErrors.identifier ? 'login-identifier-error' : undefined
                }
              />
              {fieldErrors.identifier && (
                <p
                  id="login-identifier-error"
                  className="login-field-error"
                  role="alert"
                >
                  {fieldErrors.identifier}
                </p>
              )}
            </div>

            <div className="login-field">
              <label className="login-label" htmlFor="login-password">
                Password
              </label>
              <div className="login-password-wrapper">
                <input
                  ref={passwordInputRef}
                  id="login-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  className={`login-input login-input--password${
                    fieldErrors.password ? ' login-input--invalid' : ''
                  }`}
                  value={password}
                  onChange={(event) => handlePasswordChange(event.target.value)}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  disabled={isLoading}
                  required
                  aria-required="true"
                  aria-invalid={Boolean(fieldErrors.password)}
                  aria-describedby={
                    fieldErrors.password ? 'login-password-error' : undefined
                  }
                />
                <button
                  type="button"
                  className="login-password-toggle"
                  onClick={() => setShowPassword((prev) => !prev)}
                  disabled={isLoading}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                >
                  {showPassword ? 'Hide' : 'Show'}
                </button>
              </div>
              {fieldErrors.password && (
                <p
                  id="login-password-error"
                  className="login-field-error"
                  role="alert"
                >
                  {fieldErrors.password}
                </p>
              )}
            </div>

            <button
              type="submit"
              className="login-submit"
              disabled={isLoading}
            >
              {isLoading ? (
                <>
                  <span className="login-spinner" aria-hidden="true" />
                  <span>Signing in...</span>
                </>
              ) : (
                <span>Sign in</span>
              )}
            </button>
          </form>

          <p className="login-card-note">
            No public registration is available. Contact your Manager if you
            need account access or a password reset.
          </p>
        </div>
      </main>
    </div>
  )
}

export default LoginPage
