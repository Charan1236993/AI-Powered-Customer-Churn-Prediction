import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth.ts'
import { AppHeader } from './AppHeader.tsx'
import { AppSidebar } from './AppSidebar.tsx'
import './AppLayout.css'

interface AppLayoutProps {
  children?: ReactNode
}

export function AppLayout({ children }: AppLayoutProps) {
  const { user, isAuthenticated } = useAuth()
  const location = useLocation()
  const [mobileOpenPath, setMobileOpenPath] = useState<string | null>(null)
  const isMobileNavOpen = mobileOpenPath === location.pathname

  const closeMobileNav = useCallback(() => {
    setMobileOpenPath(null)
  }, [])

  const toggleMobileNav = useCallback(() => {
    setMobileOpenPath((prev) =>
      prev === location.pathname ? null : location.pathname,
    )
  }, [location.pathname])

  // Allow keyboard users to dismiss mobile navigation with Escape.
  useEffect(() => {
    if (!isMobileNavOpen) {
      return
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMobileOpenPath(null)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
    }
  }, [isMobileNavOpen])

  if (!isAuthenticated || !user) {
    const requestedPath = `${location.pathname}${location.search}`
    return (
      <Navigate to="/login" state={{ from: requestedPath }} replace />
    )
  }

  return (
    <div className="app-shell">
      <a href="#main-content" className="app-skip-link">
        Skip to main content
      </a>

      <AppSidebar
        role={user.role}
        isMobileOpen={isMobileNavOpen}
        onCloseMobile={closeMobileNav}
      />

      <div className="app-shell-body">
        <AppHeader
          user={user}
          isMobileNavOpen={isMobileNavOpen}
          onToggleMobileNav={toggleMobileNav}
        />

        <main id="main-content" className="app-main" tabIndex={-1}>
          {children ?? <Outlet />}
        </main>
      </div>
    </div>
  )
}
