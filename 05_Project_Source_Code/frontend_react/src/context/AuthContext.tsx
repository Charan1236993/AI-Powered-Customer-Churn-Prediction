/**
 * Centralized React Authentication Context (in-memory JWT lifecycle).
 *
 * Security notes:
 * - JWT access tokens live strictly in memory via api.ts token helpers
 *   (never stored in localStorage or sessionStorage).
 * - This context never decodes JWTs to infer roles or permissions; it uses
 *   the authenticated user profile returned by FastAPI, and the backend remains
 *   the authoritative security control on every request.
 * - Passwords and raw JWT tokens are never logged or persisted.
 */

import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import {
  clearAccessToken,
  getAccessToken,
  isApiError,
  login as loginRequest,
  logout as logoutRequest,
  setAccessToken,
  setUnauthorizedHandler,
} from '../services/index.ts'
import type {
  AuthenticatedUser,
  LoginRequest,
  UserRole,
} from '../types/index.ts'

export interface LogoutResult {
  revoked: boolean
  message: string
}

export interface AuthNotice {
  level: 'success' | 'warning'
  message: string
}

export interface AuthContextValue {
  user: AuthenticatedUser | null
  role: UserRole | null
  isAuthenticated: boolean
  isLoading: boolean
  authNotice: AuthNotice | null
  clearAuthNotice: () => void
  login: (credentials: LoginRequest) => Promise<AuthenticatedUser>
  logout: () => Promise<LogoutResult>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<AuthenticatedUser | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [authNotice, setAuthNotice] = useState<AuthNotice | null>(null)
  const isLoggingOutRef = useRef<boolean>(false)

  const clearLocalAuth = useCallback((notice?: AuthNotice) => {
    clearAccessToken()
    setUser(null)
    if (notice) {
      setAuthNotice(notice)
    }
  }, [])

  const clearAuthNotice = useCallback(() => {
    setAuthNotice(null)
  }, [])

  // Register HTTP 401 handler for protected APIs and clean up on unmount.
  useEffect(() => {
    const unregister = setUnauthorizedHandler(() => {
      if (isLoggingOutRef.current) {
        return
      }
      if (!getAccessToken()) {
        return
      }
      clearLocalAuth({
        level: 'warning',
        message:
          'Your session has expired or is no longer valid. Please sign in again.',
      })
    })
    return unregister
  }, [clearLocalAuth])

  const login = useCallback(
    async (credentials: LoginRequest): Promise<AuthenticatedUser> => {
      setIsLoading(true)
      setAuthNotice(null)
      try {
        const response = await loginRequest(credentials)
        setAccessToken(response.access_token)
        setUser(response.user)
        return response.user
      } catch (error: unknown) {
        // Ensure no stale token lingers if a login attempt fails.
        clearLocalAuth()
        throw error
      } finally {
        setIsLoading(false)
      }
    },
    [clearLocalAuth],
  )

  const logout = useCallback(async (): Promise<LogoutResult> => {
    if (isLoggingOutRef.current) {
      return {
        revoked: false,
        message: 'Logout is already in progress.',
      }
    }

    isLoggingOutRef.current = true
    setIsLoading(true)
    const tokenExists = getAccessToken() !== null
    let result: LogoutResult = {
      revoked: false,
      message: 'Local session cleared.',
    }

    try {
      if (tokenExists) {
        try {
          const response = await logoutRequest()
          if (response.revoked === true) {
            result = {
              revoked: true,
              message: 'You have been logged out securely.',
            }
          } else {
            result = {
              revoked: false,
              message:
                'Local session cleared, but server-side token revocation was not confirmed.',
            }
          }
        } catch (error: unknown) {
          const detail = isApiError(error)
            ? error.message
            : 'Unable to confirm server-side token revocation.'
          result = {
            revoked: false,
            message: `Local session cleared, but server-side logout failed: ${detail}`,
          }
        }
      }
      return result
    } finally {
      clearLocalAuth({
        level: result.revoked ? 'success' : 'warning',
        message: result.message,
      })
      isLoggingOutRef.current = false
      setIsLoading(false)
    }
  }, [clearLocalAuth])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      role: user?.role ?? null,
      isAuthenticated: user !== null && getAccessToken() !== null,
      isLoading,
      authNotice,
      clearAuthNotice,
      login,
      logout,
    }),
    [user, isLoading, authNotice, clearAuthNotice, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
