import { Link } from 'react-router-dom'
import { getDefaultRouteForRole } from '../components/layout/navigation.ts'
import { useAuth } from '../hooks/useAuth.ts'
import './PlaceholderPage.css'

export function AccessDeniedPage() {
  const { role } = useAuth()
  const fallbackRoute = getDefaultRouteForRole(role)

  return (
    <section className="status-card" aria-labelledby="access-denied-heading">
      <div className="status-badge status-badge--denied">Access Restricted</div>
      <h2 id="access-denied-heading" className="status-title">
        You do not have permission to view this page
      </h2>
      <p className="status-description">
        Your current role does not include access to this route. Navigation
        restrictions are provided for user experience; the FastAPI backend
        remains the authoritative authorization control.
      </p>
      <Link to={fallbackRoute} className="status-action-link">
        Return to your workspace
      </Link>
    </section>
  )
}
