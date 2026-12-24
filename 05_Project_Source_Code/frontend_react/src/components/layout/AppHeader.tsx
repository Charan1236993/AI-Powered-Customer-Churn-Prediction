import { useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth.ts'
import type { AuthenticatedUser } from '../../types/index.ts'
import { getNavItemByPath, ROLE_SECTION_LABEL } from './navigation.ts'

interface AppHeaderProps {
  user: AuthenticatedUser
  isMobileNavOpen: boolean
  onToggleMobileNav: () => void
}

function getInitials(fullName: string): string {
  const parts = fullName
    .trim()
    .split(/\s+/)
    .filter((part) => part.length > 0)
  if (parts.length === 0) {
    return 'U'
  }
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase()
  }
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

export function AppHeader({
  user,
  isMobileNavOpen,
  onToggleMobileNav,
}: AppHeaderProps) {
  const { logout, isLoading } = useAuth()
  const location = useLocation()
  const activeItem = getNavItemByPath(location.pathname)
  const pageTitle = activeItem?.label ?? 'Customer Churn Prediction System'
  const sectionLabel = ROLE_SECTION_LABEL[user.role]

  const handleLogout = () => {
    void logout()
  }

  return (
    <header className="app-header">
      <div className="app-header-left">
        <button
          type="button"
          className="app-header-menu-btn"
          onClick={onToggleMobileNav}
          aria-label="Toggle navigation menu"
          aria-expanded={isMobileNavOpen}
          aria-controls="app-sidebar"
        >
          <svg
            viewBox="0 0 24 24"
            width="20"
            height="20"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M4 7H20M4 12H20M4 17H20"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </button>

        <img
          src="/mouritech-logo.png"
          alt="Mouri Tech"
          className="app-header-logo"
        />
        <span className="app-header-divider" aria-hidden="true" />

        <div className="app-header-title-group">
          <span className="app-header-section">{sectionLabel}</span>
          <h1 className="app-header-title">{pageTitle}</h1>
        </div>
      </div>

      <div className="app-header-right">
        <div className="app-header-user" aria-label="Signed-in user">
          <div className="app-header-avatar" aria-hidden="true">
            {getInitials(user.full_name)}
          </div>
          <div className="app-header-user-meta">
            <span className="app-header-user-name">{user.full_name}</span>
            <span
              className={`app-header-role-badge${
                user.role === 'MANAGER'
                  ? ' app-header-role-badge--manager'
                  : ' app-header-role-badge--employee'
              }`}
            >
              {user.role_display}
            </span>
          </div>
        </div>

        <button
          type="button"
          className="app-header-logout-btn"
          onClick={handleLogout}
          disabled={isLoading}
        >
          {isLoading ? 'Signing out...' : 'Sign out'}
        </button>
      </div>
    </header>
  )
}
