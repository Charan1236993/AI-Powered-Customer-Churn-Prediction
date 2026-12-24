import {
  ROLE_SECTION_LABEL,
  type NavItem,
} from '../components/layout/navigation.ts'
import type { UserRole } from '../types/index.ts'
import './PlaceholderPage.css'

interface PlaceholderPageProps {
  item: NavItem
  role: UserRole
}

export function PlaceholderPage({ item, role }: PlaceholderPageProps) {
  const sectionLabel = ROLE_SECTION_LABEL[role]

  return (
    <section className="placeholder-card" aria-labelledby="placeholder-heading">
      <div className="placeholder-badge">Temporary Placeholder Page</div>
      <h2 id="placeholder-heading" className="placeholder-title">
        {item.label}
      </h2>
      <p className="placeholder-description">{item.description}</p>

      <dl className="placeholder-meta">
        <div>
          <dt>Workspace Section</dt>
          <dd>{sectionLabel}</dd>
        </div>
        <div>
          <dt>Route</dt>
          <dd>
            <code>{item.path}</code>
          </dd>
        </div>
        <div>
          <dt>Status</dt>
          <dd>Scheduled for a subsequent implementation step</dd>
        </div>
      </dl>

      <p className="placeholder-note">
        This placeholder confirms layout, navigation, and route protection only.
        No backend data or analytics are loaded in this step.
      </p>
    </section>
  )
}
