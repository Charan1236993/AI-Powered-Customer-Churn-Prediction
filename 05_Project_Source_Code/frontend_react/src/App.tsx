import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute, PublicOnlyRoute } from './components/common/index.ts'
import {
  AppLayout,
  EMPLOYEE_NAV_ITEMS,
  getDefaultRouteForRole,
  MANAGER_NAV_ITEMS,
} from './components/layout/index.ts'
import { PredictionWorkspaceProvider } from './context/PredictionWorkspaceContext.tsx'
import { useAuth } from './hooks/useAuth.ts'
import { AuditLogsPage } from './pages/AuditLogsPage.tsx'
import { BatchPredictionPage } from './pages/BatchPredictionPage.tsx'
import { CustomerUploadPage } from './pages/CustomerUploadPage.tsx'
import { EmployeeHistoryPage } from './pages/EmployeeHistoryPage.tsx'
import { LoginPage } from './pages/LoginPage.tsx'
import { ManagerDashboardPage } from './pages/ManagerDashboardPage.tsx'
import { ManagerHistoryPage } from './pages/ManagerHistoryPage.tsx'
import { ManagerReportsPage } from './pages/ManagerReportsPage.tsx'
import { ModelMetricsPage } from './pages/ModelMetricsPage.tsx'
import { NotFoundPage } from './pages/NotFoundPage.tsx'
import { PlaceholderPage } from './pages/PlaceholderPage.tsx'
import { PredictionResultsPage } from './pages/PredictionResultsPage.tsx'
import { ShapExplanationsPage } from './pages/ShapExplanationsPage.tsx'
import { SinglePredictionPage } from './pages/SinglePredictionPage.tsx'
import { UserManagementPage } from './pages/UserManagementPage.tsx'
import './App.css'

function RoleHomeRedirect() {
  const { role } = useAuth()
  return <Navigate to={getDefaultRouteForRole(role)} replace />
}

function UnknownRouteHandler() {
  const { isAuthenticated } = useAuth()
  if (isAuthenticated) {
    return (
      <PredictionWorkspaceProvider>
        <AppLayout>
          <NotFoundPage />
        </AppLayout>
      </PredictionWorkspaceProvider>
    )
  }
  return <NotFoundPage />
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/login"
          element={
            <PublicOnlyRoute>
              <LoginPage />
            </PublicOnlyRoute>
          }
        />

        <Route element={<ProtectedRoute />}>
          <Route
            element={
              <PredictionWorkspaceProvider>
                <AppLayout />
              </PredictionWorkspaceProvider>
            }
          >
            <Route index element={<RoleHomeRedirect />} />

            <Route
              path="manager"
              element={<ProtectedRoute allowedRoles={['MANAGER']} />}
            >
              <Route
                index
                element={<Navigate to="/manager/dashboard" replace />}
              />
              {MANAGER_NAV_ITEMS.map((item) => {
                const routePath = item.path.replace('/manager/', '')
                let pageElement = <PlaceholderPage item={item} role="MANAGER" />
                if (item.path === '/manager/dashboard') {
                  pageElement = <ManagerDashboardPage />
                } else if (item.path === '/manager/reports') {
                  pageElement = <ManagerReportsPage />
                } else if (item.path === '/manager/model-metrics') {
                  pageElement = <ModelMetricsPage />
                } else if (item.path === '/manager/predictions') {
                  pageElement = <ManagerHistoryPage />
                } else if (item.path === '/manager/users') {
                  pageElement = <UserManagementPage />
                } else if (item.path === '/manager/audit-logs') {
                  pageElement = <AuditLogsPage />
                }
                return (
                  <Route
                    key={item.id}
                    path={routePath}
                    element={pageElement}
                  />
                )
              })}
            </Route>

            <Route
              path="employee"
              element={
                <ProtectedRoute allowedRoles={['RETENTION_EMPLOYEE']} />
              }
            >
              <Route
                index
                element={<Navigate to="/employee/upload" replace />}
              />
              {EMPLOYEE_NAV_ITEMS.map((item) => {
                const routePath = item.path.replace('/employee/', '')
                let pageElement = (
                  <PlaceholderPage item={item} role="RETENTION_EMPLOYEE" />
                )
                if (item.path === '/employee/upload') {
                  pageElement = <CustomerUploadPage />
                } else if (item.path === '/employee/predict-single') {
                  pageElement = <SinglePredictionPage />
                } else if (item.path === '/employee/predict-batch') {
                  pageElement = <BatchPredictionPage />
                } else if (item.path === '/employee/results') {
                  pageElement = <PredictionResultsPage />
                } else if (item.path === '/employee/explanations') {
                  pageElement = <ShapExplanationsPage />
                } else if (item.path === '/employee/predictions') {
                  pageElement = <EmployeeHistoryPage />
                }
                return (
                  <Route
                    key={item.id}
                    path={routePath}
                    element={pageElement}
                  />
                )
              })}
            </Route>
          </Route>
        </Route>

        <Route path="*" element={<UnknownRouteHandler />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
