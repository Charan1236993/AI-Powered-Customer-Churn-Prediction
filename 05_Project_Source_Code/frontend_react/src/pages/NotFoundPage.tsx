import { Link } from 'react-router-dom'
import { getDefaultRouteForRole } from '../components/layout/navigation.ts'
import { useAuth } from '../hooks/useAuth.ts'
import './PlaceholderPage.css'

export function NotFoundPage() {
  const { isAuthenticated, role } = useAuth()
  const targetRoute = isAuthenticated ? getDefaultRouteForRole(role) : '/login'
  const actionLabel = isAuthenticated
    ? 'Return to your workspace'
    : 'Go to sign in'

  const card = (
    <section className="status-card" aria-labelledby="not-found-heading">
      <div className="status-badge status-badge--notfound">Page Not Found</div>
      <h2 id="not-found-heading" className="status-title">
        The requested page does not exist
      </h2>
      <p className="status-description">
        The URL you entered is not a valid route in the Customer Churn
        Prediction System.
      </p>
      <Link to={targetRoute} className="status-action-link">
        {actionLabel}
      </Link>
    </section>
  )

  if (isAuthenticated) {
    return card
  }

  return <main className="status-page-standalone">{card}</main>
}
