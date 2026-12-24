import { NavLink } from 'react-router-dom'
import type { UserRole } from '../../types/index.ts'
import {
  NAV_ITEMS_BY_ROLE,
  ROLE_SECTION_LABEL,
  type NavIconName,
} from './navigation.ts'

interface AppSidebarProps {
  role: UserRole
  isMobileOpen: boolean
  onCloseMobile: () => void
}

function NavIcon({ name }: { name: NavIconName }) {
  switch (name) {
    case 'dashboard':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <rect x="3" y="3" width="8" height="8" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
          <rect x="13" y="3" width="8" height="5" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
          <rect x="13" y="10" width="8" height="11" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
          <rect x="3" y="13" width="8" height="8" rx="1.5" stroke="currentColor" strokeWidth="1.8" />
        </svg>
      )
    case 'analytics':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <path d="M4 19H20" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M7 16V11" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M12 16V7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M17 16V13" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      )
    case 'model':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <circle cx="12" cy="12" r="8" stroke="currentColor" strokeWidth="1.8" />
          <path d="M12 8V12L15 14" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )
    case 'history':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <path d="M4 12A8 8 0 1 0 6.3 6.3L4 8.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M4 4V8.5H8.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M12 8V12L14.5 13.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )
    case 'users':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <circle cx="9" cy="8.5" r="3" stroke="currentColor" strokeWidth="1.8" />
          <path d="M3.5 18.5C3.5 15.6 5.9 13.5 9 13.5C12.1 13.5 14.5 15.6 14.5 18.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <circle cx="17" cy="9.5" r="2.3" stroke="currentColor" strokeWidth="1.8" />
          <path d="M16.5 14C18.8 14.2 20.5 15.9 20.5 18.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      )
    case 'audit':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <path d="M12 3L19 6V11.5C19 16 16 19.5 12 21C8 19.5 5 16 5 11.5V6L12 3Z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
          <path d="M9.5 12L11.2 13.7L14.8 10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )
    case 'upload':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <path d="M12 15V4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M8 8L12 4L16 8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M4 15V18C4 19.1 4.9 20 6 20H18C19.1 20 20 19.1 20 18V15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      )
    case 'predict-single':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <circle cx="12" cy="8" r="3.5" stroke="currentColor" strokeWidth="1.8" />
          <path d="M5 19.5C5 16.2 8.1 14 12 14C15.9 14 19 16.2 19 19.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      )
    case 'predict-batch':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <rect x="4" y="4" width="16" height="4.5" rx="1.2" stroke="currentColor" strokeWidth="1.8" />
          <rect x="4" y="10.2" width="16" height="4.5" rx="1.2" stroke="currentColor" strokeWidth="1.8" />
          <rect x="4" y="16.4" width="16" height="3.6" rx="1.2" stroke="currentColor" strokeWidth="1.8" />
        </svg>
      )
    case 'results':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <rect x="4" y="4" width="16" height="16" rx="2" stroke="currentColor" strokeWidth="1.8" />
          <path d="M8 10H16" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M8 14H13" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      )
    case 'explain':
      return (
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
          <path d="M12 4V20" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M12 8H19" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M12 12H6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          <path d="M12 16H17" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      )
  }
}

export function AppSidebar({
  role,
  isMobileOpen,
  onCloseMobile,
}: AppSidebarProps) {
  const navItems = NAV_ITEMS_BY_ROLE[role]
  const sectionLabel = ROLE_SECTION_LABEL[role]

  return (
    <>
      {isMobileOpen && (
        <div
          className="app-sidebar-backdrop"
          aria-hidden="true"
          onClick={onCloseMobile}
        />
      )}

      <aside
        id="app-sidebar"
        className={`app-sidebar${isMobileOpen ? ' app-sidebar--open' : ''}`}
        aria-label="Primary navigation"
      >
        <div className="app-sidebar-brand">
          <div className="app-sidebar-brand-mark" aria-hidden="true">
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                d="M4 17L9 11L13 14L20 6"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M15 6H20V11"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>
          <div className="app-sidebar-brand-text">
            <span className="app-sidebar-app-name">Churn Prediction</span>
            <span className="app-sidebar-app-sub">Retention System</span>
          </div>
          <button
            type="button"
            className="app-sidebar-close"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
          >
            &times;
          </button>
        </div>

        <nav className="app-sidebar-nav" aria-label={sectionLabel}>
          <div className="app-sidebar-section-label">{sectionLabel}</div>
          <ul className="app-sidebar-list">
            {navItems.map((item) => (
              <li key={item.id}>
                <NavLink
                  to={item.path}
                  className={({ isActive }) =>
                    `app-sidebar-link${
                      isActive ? ' app-sidebar-link--active' : ''
                    }`
                  }
                  onClick={onCloseMobile}
                >
                  <span className="app-sidebar-icon">
                    <NavIcon name={item.icon} />
                  </span>
                  <span className="app-sidebar-label">{item.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className="app-sidebar-footer">
          <p>
            Decision-support tool only. Final retention actions remain with
            authorized staff.
          </p>
        </div>
      </aside>
    </>
  )
}
