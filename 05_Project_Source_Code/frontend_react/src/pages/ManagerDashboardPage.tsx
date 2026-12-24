import { useEffect, useState } from 'react'
import { getDashboardSummary, isApiError } from '../services/index.ts'
import type {
  DashboardSummaryResponse,
  GroupedChurnBreakdownItem,
  RiskCategory,
} from '../types/index.ts'
import {
  clampPercentage,
  formatDateLabel,
  formatDateTime,
  formatDecimal,
  formatInteger,
  formatPercentage,
  formatPercentFromRatio,
} from '../utils/formatters.ts'
import './ManagerPages.css'

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; data: DashboardSummaryResponse }

function getSafeErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Loading the dashboard timed out. Please retry.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 403) {
      return 'Manager permission is required to view dashboard summary data.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The server encountered an error while loading dashboard summary data.'
    }
    return error.message
  }
  return 'An unexpected error occurred while loading the dashboard.'
}

function getRiskPillClass(risk: RiskCategory): string {
  if (risk === 'High') {
    return 'mgr-pill mgr-pill--risk-high'
  }
  if (risk === 'Medium') {
    return 'mgr-pill mgr-pill--risk-medium'
  }
  return 'mgr-pill mgr-pill--risk-low'
}

interface BreakdownTableProps {
  title: string
  rows: GroupedChurnBreakdownItem[]
}

function BreakdownTable({ title, rows }: BreakdownTableProps) {
  return (
    <section className="mgr-panel">
      <div className="mgr-panel-header">
        <h3 className="mgr-panel-title">{title}</h3>
      </div>

      {rows.length === 0 ? (
        <p className="mgr-panel-note">No breakdown data available.</p>
      ) : (
        <div className="mgr-table-scroll">
          <table className="mgr-table mgr-table--compact">
            <thead>
              <tr>
                <th>Segment</th>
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
                    <span className="mgr-inline-bar">
                      <span className="mgr-inline-bar-track" aria-hidden="true">
                        <span
                          className="mgr-inline-bar-fill"
                          style={{
                            width: `${clampPercentage(row.churn_percentage)}%`,
                          }}
                        />
                      </span>
                      <span>{formatPercentage(row.churn_percentage, 1)}</span>
                    </span>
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

export function ManagerDashboardPage() {
  const [reloadCount, setReloadCount] = useState<number>(0)
  const [state, setState] = useState<LoadState>({ status: 'loading' })

  useEffect(() => {
    let active = true

    getDashboardSummary()
      .then((data) => {
        if (active) {
          setState({ status: 'success', data })
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setState({ status: 'error', message: getSafeErrorMessage(error) })
        }
      })

    return () => {
      active = false
    }
  }, [reloadCount])

  const handleRetry = () => {
    setState({ status: 'loading' })
    setReloadCount((count) => count + 1)
  }

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Live prediction KPIs, risk distribution, segment breakdowns, and
            recent prediction activity from the backend service.
          </p>
        </div>
        <button
          type="button"
          className="mgr-btn"
          onClick={handleRetry}
          disabled={state.status === 'loading'}
        >
          {state.status === 'loading' ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {state.status === 'loading' && (
        <div className="mgr-state-card" role="status" aria-live="polite">
          <div className="mgr-spinner" aria-hidden="true" />
          <p className="mgr-state-title">Loading dashboard summary...</p>
          <p className="mgr-state-message">
            Fetching the latest metrics from the FastAPI backend.
          </p>
        </div>
      )}

      {state.status === 'error' && (
        <div
          className="mgr-state-card mgr-state-card--error"
          role="alert"
          aria-live="assertive"
        >
          <p className="mgr-state-title">Unable to load dashboard summary</p>
          <p className="mgr-state-message">{state.message}</p>
          <button
            type="button"
            className="mgr-btn mgr-btn--primary"
            onClick={handleRetry}
          >
            Retry
          </button>
        </div>
      )}

      {state.status === 'success' && (
        <DashboardContent data={state.data} onRefresh={handleRetry} />
      )}
    </div>
  )
}

interface DashboardContentProps {
  data: DashboardSummaryResponse
  onRefresh: () => void
}

function DashboardContent({ data, onRefresh }: DashboardContentProps) {
  const {
    total_customers: totalCustomers,
    total_distinct_customer_references: distinctCustomerRefs,
    total_predictions: totalPredictions,
    churn_count: churnCount,
    no_churn_count: noChurnCount,
    churn_percentage: churnPercentage,
    risk_distribution: riskDistribution,
    risk_thresholds: riskThresholds,
    analytics,
    recent_predictions: recentPredictions,
    upload_summary: uploadSummary,
    selected_model: selectedModel,
  } = data

  const hasNoData =
    totalCustomers === 0 &&
    totalPredictions === 0 &&
    uploadSummary.total_uploads === 0

  if (hasNoData) {
    return (
      <>
        <div className="mgr-state-card">
          <p className="mgr-state-title">No prediction data available yet</p>
          <p className="mgr-state-message">
            No customer records, predictions, or batch uploads have been
            recorded in the database yet.
          </p>
          <button
            type="button"
            className="mgr-btn mgr-btn--primary"
            onClick={onRefresh}
          >
            Refresh
          </button>
        </div>

        <div className="mgr-notice-banner">
          <span>
            <strong>Risk Thresholds:</strong> Low &lt;{' '}
            {formatDecimal(riskThresholds.low_upper_bound, 2)}, Medium{' '}
            {formatDecimal(riskThresholds.low_upper_bound, 2)}–
            {formatDecimal(riskThresholds.high_lower_bound, 2)}, High &ge;{' '}
            {formatDecimal(riskThresholds.high_lower_bound, 2)}
          </span>
          <span className="mgr-pill mgr-pill--pending">
            {riskThresholds.status}
          </span>
        </div>
      </>
    )
  }

  const churnShare =
    totalPredictions > 0
      ? (analytics.churn_distribution.Churn / totalPredictions) * 100
      : 0
  const noChurnShare =
    totalPredictions > 0
      ? (analytics.churn_distribution['No Churn'] / totalPredictions) * 100
      : 0
  const lowShare =
    totalPredictions > 0 ? (riskDistribution.Low / totalPredictions) * 100 : 0
  const mediumShare =
    totalPredictions > 0
      ? (riskDistribution.Medium / totalPredictions) * 100
      : 0
  const highShare =
    totalPredictions > 0 ? (riskDistribution.High / totalPredictions) * 100 : 0

  return (
    <>
      {/* KPI cards */}
      <section className="mgr-kpi-grid" aria-label="Key prediction metrics">
        <div className="mgr-kpi-card mgr-kpi-card--accent-blue">
          <span className="mgr-kpi-label">Total Customers</span>
          <span className="mgr-kpi-value">{formatInteger(totalCustomers)}</span>
          <span className="mgr-kpi-meta">
            {formatInteger(distinctCustomerRefs)} distinct references
          </span>
        </div>

        <div className="mgr-kpi-card mgr-kpi-card--accent-blue">
          <span className="mgr-kpi-label">Total Predictions</span>
          <span className="mgr-kpi-value">
            {formatInteger(totalPredictions)}
          </span>
          <span className="mgr-kpi-meta">Saved prediction records</span>
        </div>

        <div className="mgr-kpi-card mgr-kpi-card--accent-red">
          <span className="mgr-kpi-label">Predicted Churn</span>
          <span className="mgr-kpi-value">{formatInteger(churnCount)}</span>
          <span className="mgr-kpi-meta">
            {formatPercentage(churnPercentage)} churn rate
          </span>
        </div>

        <div className="mgr-kpi-card mgr-kpi-card--accent-green">
          <span className="mgr-kpi-label">Predicted No Churn</span>
          <span className="mgr-kpi-value">{formatInteger(noChurnCount)}</span>
          <span className="mgr-kpi-meta">
            {formatPercentage(noChurnShare)} of predictions
          </span>
        </div>
      </section>

      {/* Churn & Risk Distribution */}
      <div className="mgr-grid-2">
        <section className="mgr-panel">
          <div className="mgr-panel-header">
            <h2 className="mgr-panel-title">Churn Distribution</h2>
          </div>
          <div className="mgr-bar-list">
            <div className="mgr-bar-item">
              <div className="mgr-bar-label-row">
                <span className="mgr-bar-name">Churn</span>
                <span className="mgr-bar-value">
                  {formatInteger(analytics.churn_distribution.Churn)} (
                  {formatPercentage(churnShare)})
                </span>
              </div>
              <div className="mgr-bar-track" aria-hidden="true">
                <div
                  className="mgr-bar-fill mgr-bar-fill--red"
                  style={{ width: `${clampPercentage(churnShare)}%` }}
                />
              </div>
            </div>

            <div className="mgr-bar-item">
              <div className="mgr-bar-label-row">
                <span className="mgr-bar-name">No Churn</span>
                <span className="mgr-bar-value">
                  {formatInteger(analytics.churn_distribution['No Churn'])} (
                  {formatPercentage(noChurnShare)})
                </span>
              </div>
              <div className="mgr-bar-track" aria-hidden="true">
                <div
                  className="mgr-bar-fill mgr-bar-fill--green"
                  style={{ width: `${clampPercentage(noChurnShare)}%` }}
                />
              </div>
            </div>
          </div>
        </section>

        <section className="mgr-panel">
          <div className="mgr-panel-header">
            <div>
              <h2 className="mgr-panel-title">Risk Distribution</h2>
              <p className="mgr-panel-note">
                Low &lt; {formatDecimal(riskThresholds.low_upper_bound, 2)} ·
                Medium {formatDecimal(riskThresholds.low_upper_bound, 2)}–
                {formatDecimal(riskThresholds.high_lower_bound, 2)} · High &ge;{' '}
                {formatDecimal(riskThresholds.high_lower_bound, 2)}
              </p>
            </div>
            <span className="mgr-pill mgr-pill--pending">
              {riskThresholds.status}
            </span>
          </div>

          <div className="mgr-bar-list">
            <div className="mgr-bar-item">
              <div className="mgr-bar-label-row">
                <span className="mgr-bar-name">Low Risk</span>
                <span className="mgr-bar-value">
                  {formatInteger(riskDistribution.Low)} (
                  {formatPercentage(lowShare)})
                </span>
              </div>
              <div className="mgr-bar-track" aria-hidden="true">
                <div
                  className="mgr-bar-fill mgr-bar-fill--green"
                  style={{ width: `${clampPercentage(lowShare)}%` }}
                />
              </div>
            </div>

            <div className="mgr-bar-item">
              <div className="mgr-bar-label-row">
                <span className="mgr-bar-name">Medium Risk</span>
                <span className="mgr-bar-value">
                  {formatInteger(riskDistribution.Medium)} (
                  {formatPercentage(mediumShare)})
                </span>
              </div>
              <div className="mgr-bar-track" aria-hidden="true">
                <div
                  className="mgr-bar-fill mgr-bar-fill--amber"
                  style={{ width: `${clampPercentage(mediumShare)}%` }}
                />
              </div>
            </div>

            <div className="mgr-bar-item">
              <div className="mgr-bar-label-row">
                <span className="mgr-bar-name">High Risk</span>
                <span className="mgr-bar-value">
                  {formatInteger(riskDistribution.High)} (
                  {formatPercentage(highShare)})
                </span>
              </div>
              <div className="mgr-bar-track" aria-hidden="true">
                <div
                  className="mgr-bar-fill mgr-bar-fill--red"
                  style={{ width: `${clampPercentage(highShare)}%` }}
                />
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* Selected model snapshot & Upload summary */}
      <div className="mgr-grid-2">
        <section className="mgr-panel">
          <div className="mgr-panel-header">
            <h2 className="mgr-panel-title">Upload Summary</h2>
          </div>
          <div className="mgr-summary-strip">
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Total Uploads</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(uploadSummary.total_uploads)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Completed</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(uploadSummary.completed_uploads)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Partial Success</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(uploadSummary.partial_success_uploads)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Failed</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(uploadSummary.failed_uploads)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Validation Failed</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(uploadSummary.validation_failed_uploads)}
              </span>
            </div>
          </div>
        </section>

        <section className="mgr-panel">
          <div className="mgr-panel-header">
            <div>
              <h2 className="mgr-panel-title">Selected Model Snapshot</h2>
              {selectedModel && (
                <p className="mgr-panel-note">
                  {selectedModel.model_name} (v{selectedModel.model_version}) ·
                  Evaluated {formatDateTime(selectedModel.evaluation_date)}
                </p>
              )}
            </div>
            {selectedModel && (
              <span className="mgr-pill mgr-pill--selected">Selected</span>
            )}
          </div>

          {selectedModel === null ? (
            <p className="mgr-panel-note">No selected model record returned.</p>
          ) : (
            <>
              <div className="mgr-summary-strip">
                <div className="mgr-mini-stat">
                  <span className="mgr-mini-stat-label">Offline Recall</span>
                  <span className="mgr-mini-stat-value">
                    {formatPercentFromRatio(selectedModel.offline_recall)}
                  </span>
                </div>
                <div className="mgr-mini-stat">
                  <span className="mgr-mini-stat-label">Offline F1</span>
                  <span className="mgr-mini-stat-value">
                    {formatPercentFromRatio(selectedModel.offline_f1_score)}
                  </span>
                </div>
                <div className="mgr-mini-stat">
                  <span className="mgr-mini-stat-label">Offline ROC-AUC</span>
                  <span className="mgr-mini-stat-value">
                    {formatPercentFromRatio(selectedModel.offline_roc_auc)}
                  </span>
                </div>
              </div>
              <p className="mgr-panel-note">{selectedModel.note}</p>
            </>
          )}
        </section>
      </div>

      {/* Churn trends */}
      <section className="mgr-panel">
        <div className="mgr-panel-header">
          <h2 className="mgr-panel-title">Churn Prediction Trends</h2>
        </div>
        {analytics.churn_trends.length === 0 ? (
          <p className="mgr-panel-note">No trend data available yet.</p>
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
                {analytics.churn_trends.map((point) => (
                  <tr key={point.date}>
                    <td>{formatDateLabel(point.date)}</td>
                    <td className="mgr-num">{formatInteger(point.total)}</td>
                    <td className="mgr-num">
                      {formatInteger(point.churn_count)}
                    </td>
                    <td className="mgr-num">
                      {formatInteger(point.no_churn_count)}
                    </td>
                    <td className="mgr-num">
                      {formatPercentFromRatio(point.churn_rate)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Segment breakdowns */}
      <div className="mgr-grid-2">
        <BreakdownTable
          title="Contract Breakdown"
          rows={analytics.contract_analysis}
        />
        <BreakdownTable
          title="Tenure Breakdown"
          rows={analytics.tenure_analysis}
        />
        <BreakdownTable
          title="Internet Service Breakdown"
          rows={analytics.internet_service_analysis}
        />
        <BreakdownTable
          title="Payment Method Breakdown"
          rows={analytics.payment_method_analysis}
        />
      </div>

      {/* Aggregated SHAP factors */}
      <section className="mgr-panel">
        <div className="mgr-panel-header">
          <div>
            <h2 className="mgr-panel-title">
              Aggregated Contributing Factors (SHAP)
            </h2>
            <p className="mgr-panel-note">
              {analytics.explainability_disclaimer}
            </p>
          </div>
        </div>
        {analytics.important_churn_factors.length === 0 ? (
          <p className="mgr-panel-note">
            No aggregated explanation factors available.
          </p>
        ) : (
          <div className="mgr-table-scroll">
            <table className="mgr-table mgr-table--compact">
              <thead>
                <tr>
                  <th>Feature</th>
                  <th className="mgr-num">Mean |SHAP|</th>
                  <th className="mgr-num">Mean SHAP</th>
                  <th className="mgr-num">Occurrences</th>
                </tr>
              </thead>
              <tbody>
                {analytics.important_churn_factors.map((factor) => (
                  <tr key={factor.feature}>
                    <td>
                      <span className="mgr-code">{factor.feature}</span>
                    </td>
                    <td className="mgr-num">
                      {formatDecimal(factor.mean_abs_shap)}
                    </td>
                    <td className="mgr-num">
                      {factor.mean_shap >= 0 ? '+' : ''}
                      {formatDecimal(factor.mean_shap)}
                    </td>
                    <td className="mgr-num">
                      {formatInteger(factor.occurrences)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Recent predictions */}
      <section className="mgr-panel">
        <div className="mgr-panel-header">
          <div>
            <h2 className="mgr-panel-title">Recent Predictions</h2>
            <p className="mgr-panel-note">
              Latest records returned by the dashboard summary endpoint.
            </p>
          </div>
        </div>

        {recentPredictions.length === 0 ? (
          <p className="mgr-panel-note">No recent predictions recorded.</p>
        ) : (
          <div className="mgr-table-scroll">
            <table className="mgr-table">
              <thead>
                <tr>
                  <th>Customer Ref</th>
                  <th>Prediction</th>
                  <th className="mgr-num">Probability</th>
                  <th>Risk</th>
                  <th>Model</th>
                  <th>Batch</th>
                  <th>Date</th>
                </tr>
              </thead>
              <tbody>
                {recentPredictions.map((item) => (
                  <tr key={item.prediction_id}>
                    <td>
                      <span className="mgr-code">
                        {item.customer_reference}
                      </span>
                    </td>
                    <td>
                      <span
                        className={`mgr-pill ${
                          item.predicted_label === 'Churn'
                            ? 'mgr-pill--churn'
                            : 'mgr-pill--no-churn'
                        }`}
                      >
                        {item.predicted_label}
                      </span>
                    </td>
                    <td className="mgr-num">
                      {formatPercentFromRatio(item.churn_probability)}
                    </td>
                    <td>
                      <span className={getRiskPillClass(item.risk_category)}>
                        {item.risk_category}
                      </span>
                    </td>
                    <td>v{item.model_version}</td>
                    <td>
                      {item.batch_id !== null ? `#${item.batch_id}` : 'Single'}
                    </td>
                    <td>{formatDateTime(item.prediction_date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}

export default ManagerDashboardPage
