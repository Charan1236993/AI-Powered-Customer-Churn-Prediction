import type { UserRole } from '../../types/index.ts'

export type NavIconName =
  | 'dashboard'
  | 'analytics'
  | 'model'
  | 'history'
  | 'users'
  | 'audit'
  | 'upload'
  | 'predict-single'
  | 'predict-batch'
  | 'results'
  | 'explain'

export interface NavItem {
  id: string
  label: string
  path: string
  description: string
  icon: NavIconName
}

export const MANAGER_NAV_ITEMS: readonly NavItem[] = [
  {
    id: 'manager-dashboard',
    label: 'Dashboard',
    path: '/manager/dashboard',
    description: 'Overview of churn predictions, risk distribution, and recent activity.',
    icon: 'dashboard',
  },
  {
    id: 'manager-reports',
    label: 'Reports & Analytics',
    path: '/manager/reports',
    description: 'Customer churn analytics across contract, tenure, service, and payment segments.',
    icon: 'analytics',
  },
  {
    id: 'manager-model-metrics',
    label: 'Model Metrics',
    path: '/manager/model-metrics',
    description: 'Evaluation metrics and comparison for trained churn prediction models.',
    icon: 'model',
  },
  {
    id: 'manager-predictions',
    label: 'Prediction History',
    path: '/manager/predictions',
    description: 'Authorized application-wide history of customer churn predictions.',
    icon: 'history',
  },
  {
    id: 'manager-users',
    label: 'User Management',
    path: '/manager/users',
    description: 'Create, update, and deactivate user accounts with role controls.',
    icon: 'users',
  },
  {
    id: 'manager-audit-logs',
    label: 'Audit Records',
    path: '/manager/audit-logs',
    description: 'Review account administration and security audit records.',
    icon: 'audit',
  },
] as const

export const EMPLOYEE_NAV_ITEMS: readonly NavItem[] = [
  {
    id: 'employee-upload',
    label: 'Customer Upload',
    path: '/employee/upload',
    description: 'Upload and validate CSV or XLSX customer datasets for batch scoring.',
    icon: 'upload',
  },
  {
    id: 'employee-predict-single',
    label: 'Single Prediction',
    path: '/employee/predict-single',
    description: 'Run a churn risk prediction for an individual customer record.',
    icon: 'predict-single',
  },
  {
    id: 'employee-predict-batch',
    label: 'Batch Prediction',
    path: '/employee/predict-batch',
    description: 'Execute batch churn predictions using a validated upload identifier.',
    icon: 'predict-batch',
  },
  {
    id: 'employee-results',
    label: 'Prediction Results',
    path: '/employee/results',
    description: 'Inspect predicted churn classes, probabilities, and risk categories.',
    icon: 'results',
  },
  {
    id: 'employee-explanations',
    label: 'SHAP Explanations',
    path: '/employee/explanations',
    description: 'Review contributing SHAP factors (non-causal model explanations).',
    icon: 'explain',
  },
  {
    id: 'employee-predictions',
    label: 'Own Prediction History',
    path: '/employee/predictions',
    description: 'View your own authorized customer churn prediction history.',
    icon: 'history',
  },
] as const

export const NAV_ITEMS_BY_ROLE: Record<UserRole, readonly NavItem[]> = {
  MANAGER: MANAGER_NAV_ITEMS,
  RETENTION_EMPLOYEE: EMPLOYEE_NAV_ITEMS,
}

export const ALL_NAV_ITEMS: readonly NavItem[] = [
  ...MANAGER_NAV_ITEMS,
  ...EMPLOYEE_NAV_ITEMS,
]

export const ROLE_SECTION_LABEL: Record<UserRole, string> = {
  MANAGER: 'Management Workspace',
  RETENTION_EMPLOYEE: 'Retention Operations',
}

export function getDefaultRouteForRole(role: UserRole | null): string {
  if (role === 'MANAGER') {
    return '/manager/dashboard'
  }
  if (role === 'RETENTION_EMPLOYEE') {
    return '/employee/upload'
  }
  return '/login'
}

export function getNavItemByPath(pathname: string): NavItem | undefined {
  const normalized = pathname.replace(/\/+$/, '') || '/'
  return ALL_NAV_ITEMS.find((item) => item.path === normalized)
}

export function isSafeInternalPath(path: string): boolean {
  if (!path.startsWith('/') || path.startsWith('//')) {
    return false
  }
  if (path === '/login' || path.startsWith('/login?') || path.startsWith('/login/')) {
    return false
  }
  return true
}

export function canRoleAccessPath(role: UserRole, pathname: string): boolean {
  const pathOnly = pathname.split('?')[0].split('#')[0].replace(/\/+$/, '') || '/'
  if (pathOnly.startsWith('/manager/')) {
    return role === 'MANAGER'
  }
  if (pathOnly.startsWith('/employee/')) {
    return role === 'RETENTION_EMPLOYEE'
  }
  return false
}

export interface RedirectLocationState {
  from?: string
}

export function resolvePostLoginPath(state: unknown, role: UserRole): string {
  if (typeof state === 'object' && state !== null) {
    const candidate = (state as RedirectLocationState).from
    if (
      typeof candidate === 'string' &&
      isSafeInternalPath(candidate) &&
      canRoleAccessPath(role, candidate)
    ) {
      return candidate
    }
  }
  return getDefaultRouteForRole(role)
}
