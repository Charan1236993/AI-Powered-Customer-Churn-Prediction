import type { ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth.ts'
import type { UserRole } from '../../types/index.ts'
import { resolvePostLoginPath } from '../layout/navigation.ts'
import { AccessDeniedPage } from '../../pages/AccessDeniedPage.tsx'

interface ProtectedRouteProps {
  allowedRoles?: readonly UserRole[]
  children?: ReactNode
}

/**
 * Navigation-level route guard.
 *
 * Security note:
 * Frontend role checks improve user experience only. FastAPI remains the
 * authoritative security and authorization control for every protected API.
 */
export function ProtectedRoute({
  allowedRoles,
  children,
}: ProtectedRouteProps) {
  const { isAuthenticated, role } = useAuth()
  const location = useLocation()

  if (!isAuthenticated || role === null) {
    const requestedPath = `${location.pathname}${location.search}`
    return <Navigate to="/login" state={{ from: requestedPath }} replace />
  }

  if (allowedRoles && !allowedRoles.includes(role)) {
    return <AccessDeniedPage />
  }

  return children ? <>{children}</> : <Outlet />
}

interface PublicOnlyRouteProps {
  children: ReactNode
}

/**
 * Prevents authenticated users from accessing public-only routes such as /login.
 * Redirects safely to a preserved destination (if allowed for their role) or
 * their role's default workspace.
 */
export function PublicOnlyRoute({ children }: PublicOnlyRouteProps) {
  const { isAuthenticated, role } = useAuth()
  const location = useLocation()

  if (isAuthenticated && role !== null) {
    const targetPath = resolvePostLoginPath(location.state, role)
    return <Navigate to={targetPath} replace />
  }

  return <>{children}</>
}
