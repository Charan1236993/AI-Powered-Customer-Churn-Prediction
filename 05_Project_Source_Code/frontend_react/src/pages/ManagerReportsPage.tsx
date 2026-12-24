import { useEffect, useState } from 'react'
import { AiInsightPanel } from '../components/common/index.ts'
import {
  generateManagerSummaryWithAi,
  getDashboardSummary,
  getModelMetrics,
  isApiError,
} from '../services/index.ts'
import type {
  DashboardSummaryResponse,
  GroupedChurnBreakdownItem,
  ModelMetricsResponse,
} from '../types/index.ts'
import {
  formatDateLabel,
  formatDateTime,
  formatDecimal,
  formatInteger,
  formatPercentage,
  formatPercentFromRatio,
} from '../utils/formatters.ts'
import './ManagerPages.css'

interface ReportsState {
  status: 'loading' | 'ready'
  dashboard: DashboardSummaryResponse | null
  dashboardError: string | null
  models: ModelMetricsResponse | null
  modelsError: string | null
}

function safeError(error: unknown, fallback: string): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Request timed out. Please retry.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service.'
    }
    if (error.status === 403) {
      return 'Manager permission is required.'
    }
    return error.message
  }
  return fallback
}

function SegmentReportTable({
  label,
  rows,
}: {
  label: string
  rows: GroupedChurnBreakdownItem[]
}) {
  return (
    <section className="mgr-panel">
      <div className="mgr-panel-header">
        <h3 className="mgr-panel-title">{label}</h3>
      </div>
      {rows.length === 0 ? (
        <p className="mgr-panel-note">No segment records available.</p>
      ) : (
        <div className="mgr-table-scroll">
          <table className="mgr-table mgr-table--compact">
            <thead>
              <tr>
                <th>Category</th>
                <th className="mgr-num">Total</th>
                <th className="mgr-num">Churn</th>
                <th className="mgr-num">No Churn</th>
                <th className="mgr-num">Churn %</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.category}>
                  <td>{row.category}</td>
                  <td className="mgr-num">{formatInteger(row.total)}</td>
                  <td className="mgr-num">{formatInteger(row.churn_count)}</td>
                  <td className="mgr-num">
                    {formatInteger(row.no_churn_count)}
                  </td>
                  <td className="mgr-num">
                    {formatPercentage(row.churn_percentage, 2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export function ManagerReportsPage() {
  const [reloadCount, setReloadCount] = useState<number>(0)
  const [state, setState] = useState<ReportsState>({
    status: 'loading',
    dashboard: null,
    dashboardError: null,
    models: null,
    modelsError: null,
  })

  useEffect(() => {
    let active = true

    Promise.allSettled([getDashboardSummary(), getModelMetrics()]).then(
      ([dashRes, modelRes]) => {
        if (!active) {
          return
        }
        setState({
          status: 'ready',
          dashboard:
            dashRes.status === 'fulfilled' ? dashRes.value : null,
          dashboardError:
            dashRes.status === 'rejected'
              ? safeError(dashRes.reason, 'Failed to load live analytics.')
              : null,
          models: modelRes.status === 'fulfilled' ? modelRes.value : null,
          modelsError:
            modelRes.status === 'rejected'
              ? safeError(modelRes.reason, 'Failed to load model evaluation.')
              : null,
        })
      },
    )

    return () => {
      active = false
    }
  }, [reloadCount])

  const handleRefresh = () => {
    setState({
      status: 'loading',
      dashboard: null,
      dashboardError: null,
      models: null,
      modelsError: null,
    })
    setReloadCount((c) => c + 1)
  }

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Consolidated management report combining live prediction analytics
            and offline model evaluation records from existing endpoints.
          </p>
        </div>
        <button
          type="button"
          className="mgr-btn"
          onClick={handleRefresh}
          disabled={state.status === 'loading'}
        >
          {state.status === 'loading' ? 'Refreshing...' : 'Refresh Report'}
        </button>
      </div>

      {state.status === 'loading' && (
        <div className="mgr-state-card" role="status" aria-live="polite">
          <div className="mgr-spinner" aria-hidden="true" />
          <p className="mgr-state-title">Compiling management report...</p>
        </div>
      )}

      {state.status === 'ready' && (
        <>
          <AiInsightPanel
            title="Executive Briefing (Local Ollama)"
            description="Generates a plain-English summary strictly from authorized aggregate dashboard KPIs — zero customer identifiers are sent."
            buttonLabel="Generate Management Summary"
            onGenerate={generateManagerSummaryWithAi}
          />

          {/* Section 1: Live Prediction Analytics */}
          {state.dashboardError ? (
            <div className="admin-banner admin-banner--error" role="alert">
              <span>Live analytics unavailable: {state.dashboardError}</span>
            </div>
          ) : state.dashboard ? (
            <>
              <section className="mgr-panel">
                <div className="mgr-panel-header">
                  <div>
                    <h2 className="mgr-panel-title">
                      Executive Live Prediction Summary
                    </h2>
                    <p className="mgr-panel-note">
                      Live operational prediction counts (distinct from offline
                      model evaluation metrics below).
                    </p>
                  </div>
                  <span className="mgr-pill mgr-pill--pending">
                    Risk Thresholds: {state.dashboard.risk_thresholds.status}
                  </span>
                </div>

                <div className="mgr-summary-strip">
                  <div className="mgr-mini-stat">
                    <span className="mgr-mini-stat-label">Customers</span>
                    <span className="mgr-mini-stat-value">
                      {formatInteger(state.dashboard.total_customers)}
                    </span>
                  </div>
                  <div className="mgr-mini-stat">
                    <span className="mgr-mini-stat-label">Predictions</span>
                    <span className="mgr-mini-stat-value">
                      {formatInteger(state.dashboard.total_predictions)}
                    </span>
                  </div>
                  <div className="mgr-mini-stat">
                    <span className="mgr-mini-stat-label">Churn</span>
                    <span className="mgr-mini-stat-value">
                      {formatInteger(state.dashboard.churn_count)}
                    </span>
                  </div>
                  <div className="mgr-mini-stat">
                    <span className="mgr-mini-stat-label">No Churn</span>
                    <span className="mgr-mini-stat-value">
                      {formatInteger(state.dashboard.no_churn_count)}
                    </span>
                  </div>
                  <div className="mgr-mini-stat">
                    <span className="mgr-mini-stat-label">Churn Rate</span>
                    <span className="mgr-mini-stat-value">
                      {formatPercentage(state.dashboard.churn_percentage)}
                    </span>
                  </div>
                  <div className="mgr-mini-stat">
                    <span className="mgr-mini-stat-label">
                      Low / Med / High
                    </span>
                    <span
                      className="mgr-mini-stat-value"
                      style={{ fontSize: '0.95rem' }}
                    >
                      {formatInteger(state.dashboard.risk_distribution.Low)} /{' '}
                      {formatInteger(state.dashboard.risk_distribution.Medium)}{' '}
                      / {formatInteger(state.dashboard.risk_distribution.High)}
                    </span>
                  </div>
                </div>

                <p className="mgr-panel-note" style={{ marginTop: '12px' }}>
                  Thresholds configured: Low &lt;{' '}
                  {formatDecimal(
                    state.dashboard.risk_thresholds.low_upper_bound,
                    2,
                  )}
                  , High &ge;{' '}
                  {formatDecimal(
                    state.dashboard.risk_thresholds.high_lower_bound,
                    2,
                  )}
                  . Uploads: {formatInteger(state.dashboard.upload_summary.total_uploads)}{' '}
                  total (
                  {formatInteger(
                    state.dashboard.upload_summary.completed_uploads,
                  )}{' '}
                  completed,{' '}
                  {formatInteger(
                    state.dashboard.upload_summary.partial_success_uploads,
                  )}{' '}
                  partial,{' '}
                  {formatInteger(
                    state.dashboard.upload_summary.failed_uploads,
                  )}{' '}
                  failed,{' '}
                  {formatInteger(
                    state.dashboard.upload_summary.validation_failed_uploads,
                  )}{' '}
                  validation failed).
                </p>
              </section>

              <div className="mgr-grid-2">
                <SegmentReportTable
                  label="Contract Analysis"
                  rows={state.dashboard.analytics.contract_analysis}
                />
                <SegmentReportTable
                  label="Tenure Analysis"
                  rows={state.dashboard.analytics.tenure_analysis}
                />
                <SegmentReportTable
                  label="Internet Service Analysis"
                  rows={state.dashboard.analytics.internet_service_analysis}
                />
                <SegmentReportTable
                  label="Payment Method Analysis"
                  rows={state.dashboard.analytics.payment_method_analysis}
                />
              </div>

              <section className="mgr-panel">
                <div className="mgr-panel-header">
                  <h2 className="mgr-panel-title">Daily Churn Trend Table</h2>
                </div>
                {state.dashboard.analytics.churn_trends.length === 0 ? (
                  <p className="mgr-panel-note">No trend data available.</p>
                ) : (
                  <div className="mgr-table-scroll">
                    <table className="mgr-table mgr-table--compact">
                      <thead>
                        <tr>
                          <th>Date</th>
                          <th className="mgr-num">Total</th>
                          <th className="mgr-num">Churn</th>
                          <th className="mgr-num">No Churn</th>
                          <th className="mgr-num">Churn Rate</th>
                        </tr>
                      </thead>
                      <tbody>
                        {state.dashboard.analytics.churn_trends.map((pt) => (
                          <tr key={pt.date}>
                            <td>{formatDateLabel(pt.date)}</td>
                            <td className="mgr-num">
                              {formatInteger(pt.total)}
                            </td>
                            <td className="mgr-num">
                              {formatInteger(pt.churn_count)}
                            </td>
                            <td className="mgr-num">
                              {formatInteger(pt.no_churn_count)}
                            </td>
                            <td className="mgr-num">
                              {formatPercentFromRatio(pt.churn_rate)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            </>
          ) : null}

          {/* Section 2: Offline Model Evaluation Report */}
          {state.modelsError ? (
            <div className="admin-banner admin-banner--error" role="alert">
              <span>Offline model metrics unavailable: {state.modelsError}</span>
            </div>
          ) : state.models ? (
            <section className="mgr-panel">
              <div className="mgr-panel-header">
                <div>
                  <h2 className="mgr-panel-title">
                    Offline Model Evaluation Comparison
                  </h2>
                  <p className="mgr-panel-note">{state.models.note}</p>
                </div>
                <span className="mgr-pill mgr-pill--pending">
                  ML Acceptance:{' '}
                  {state.models.ml_acceptance_thresholds_status}
                </span>
              </div>
              {state.models.models.length === 0 ? (
                <p className="mgr-panel-note">No model metrics stored.</p>
              ) : (
                <div className="mgr-table-scroll">
                  <table className="mgr-table">
                    <thead>
                      <tr>
                        <th>Model</th>
                        <th>Version</th>
                        <th className="mgr-num">Accuracy</th>
                        <th className="mgr-num">Precision</th>
                        <th className="mgr-num">Recall</th>
                        <th className="mgr-num">F1</th>
                        <th className="mgr-num">ROC-AUC</th>
                        <th>Evaluated</th>
                      </tr>
                    </thead>
                    <tbody>
                      {state.models.models.map((m) => (
                        <tr key={m.metric_id}>
                          <td>
                            <strong>{m.model_name}</strong>{' '}
                            {m.is_selected && (
                              <span className="mgr-pill mgr-pill--selected">
                                Selected
                              </span>
                            )}
                          </td>
                          <td>v{m.model_version}</td>
                          <td className="mgr-num">
                            {formatPercentFromRatio(m.accuracy)}
                          </td>
                          <td className="mgr-num">
                            {formatPercentFromRatio(m.precision)}
                          </td>
                          <td className="mgr-num">
                            {formatPercentFromRatio(m.recall)}
                          </td>
                          <td className="mgr-num">
                            {formatPercentFromRatio(m.f1_score)}
                          </td>
                          <td className="mgr-num">
                            {formatPercentFromRatio(m.roc_auc)}
                          </td>
                          <td>{formatDateTime(m.evaluation_date)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ) : null}
        </>
      )}
    </div>
  )
}

export default ManagerReportsPage
