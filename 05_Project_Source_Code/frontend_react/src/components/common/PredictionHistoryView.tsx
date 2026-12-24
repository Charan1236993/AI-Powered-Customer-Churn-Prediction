import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { usePredictionWorkspace } from '../../hooks/usePredictionWorkspace.ts'
import { getPredictionHistory, isApiError } from '../../services/index.ts'
import type {
  PredictionHistoryItem,
  PredictionHistoryQuery,
  RiskCategory,
  ShapExplanation,
} from '../../types/index.ts'
import {
  formatDateTime,
  formatInteger,
  formatPercentFromRatio,
} from '../../utils/formatters.ts'
import { ShapExplanationPanel } from './ShapExplanationPanel.tsx'

const PAGE_SIZE_OPTIONS = [25, 50, 100] as const

interface PredictionHistoryViewProps {
  scope: 'employee' | 'manager'
}

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | {
      status: 'success'
      items: PredictionHistoryItem[]
      total: number
      limit: number
      offset: number
    }

interface FilterDraft {
  customerReference: string
  riskCategory: RiskCategory | ''
  batchId: string
  userId: string
  limit: number
}

const DEFAULT_FILTER: FilterDraft = {
  customerReference: '',
  riskCategory: '',
  batchId: '',
  userId: '',
  limit: 25,
}

function isShapExplanation(
  value: ShapExplanation | [],
): value is ShapExplanation {
  return (
    !Array.isArray(value) &&
    typeof value === 'object' &&
    value !== null &&
    Array.isArray(value.factors)
  )
}

function parsePositiveInt(raw: string): number | undefined | 'invalid' {
  const trimmed = raw.trim()
  if (trimmed.length === 0) {
    return undefined
  }
  if (!/^\d+$/.test(trimmed)) {
    return 'invalid'
  }
  const num = Number.parseInt(trimmed, 10)
  return Number.isSafeInteger(num) && num >= 1 ? num : 'invalid'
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

function getSafeHistoryError(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Loading prediction history timed out. Please retry.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 403) {
      return 'You do not have permission to view the requested prediction history.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The server encountered an error while loading prediction history.'
    }
    return error.message
  }
  return 'An unexpected error occurred while loading prediction history.'
}

export function PredictionHistoryView({ scope }: PredictionHistoryViewProps) {
  const isManager = scope === 'manager'
  const navigate = useNavigate()
  const { setSelectedExplanation } = usePredictionWorkspace()

  const [draft, setDraft] = useState<FilterDraft>(DEFAULT_FILTER)
  const [filterError, setFilterError] = useState<string | null>(null)
  const [activeQuery, setActiveQuery] = useState<PredictionHistoryQuery>({
    limit: DEFAULT_FILTER.limit,
    offset: 0,
  })
  const [reloadCount, setReloadCount] = useState<number>(0)
  const [state, setState] = useState<LoadState>({ status: 'loading' })
  const [inspectedItem, setInspectedItem] =
    useState<PredictionHistoryItem | null>(null)

  useEffect(() => {
    let active = true

    getPredictionHistory(activeQuery)
      .then((res) => {
        if (active) {
          setState({
            status: 'success',
            items: res.predictions,
            total: res.total,
            limit: res.limit,
            offset: res.offset,
          })
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setState({
            status: 'error',
            message: getSafeHistoryError(error),
          })
        }
      })

    return () => {
      active = false
    }
  }, [activeQuery, reloadCount])

  const triggerReload = () => {
    setState({ status: 'loading' })
    setReloadCount((c) => c + 1)
  }

  const handleApplyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFilterError(null)

    const parsedBatch = parsePositiveInt(draft.batchId)
    if (parsedBatch === 'invalid') {
      setFilterError('Batch ID must be a positive integer.')
      return
    }
    const parsedUser = isManager ? parsePositiveInt(draft.userId) : undefined
    if (parsedUser === 'invalid') {
      setFilterError('User ID must be a positive integer.')
      return
    }

    const nextQuery: PredictionHistoryQuery = {
      limit: draft.limit,
      offset: 0,
    }
    if (draft.customerReference.trim()) {
      nextQuery.customer_reference = draft.customerReference.trim()
    }
    if (draft.riskCategory !== '') {
      nextQuery.risk_category = draft.riskCategory
    }
    if (parsedBatch !== undefined) {
      nextQuery.batch_id = parsedBatch
    }
    if (isManager && parsedUser !== undefined) {
      nextQuery.user_id = parsedUser
    }

    setState({ status: 'loading' })
    setActiveQuery(nextQuery)
  }

  const handleClearFilters = () => {
    setFilterError(null)
    setDraft(DEFAULT_FILTER)
    setState({ status: 'loading' })
    setActiveQuery({ limit: DEFAULT_FILTER.limit, offset: 0 })
  }

  const handlePageChange = (newOffset: number) => {
    setState({ status: 'loading' })
    setActiveQuery((prev) => ({ ...prev, offset: Math.max(0, newOffset) }))
  }

  const handleInspectExplanation = (item: PredictionHistoryItem) => {
    if (!isShapExplanation(item.explanation)) {
      return
    }
    if (isManager) {
      setInspectedItem(item)
      return
    }
    setSelectedExplanation({
      customer_reference: item.customer_reference,
      predicted_label: item.predicted_label,
      churn_probability: item.churn_probability,
      risk_category: item.risk_category,
      model_version: item.model_version,
      prediction_date: item.prediction_date,
      explanation: item.explanation,
    })
    navigate('/employee/explanations')
  }

  const hasFilters =
    activeQuery.customer_reference !== undefined ||
    activeQuery.risk_category !== undefined ||
    activeQuery.batch_id !== undefined ||
    activeQuery.user_id !== undefined

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            {isManager
              ? 'Authorized application-wide churn prediction history. Backend enforces Manager permissions.'
              : 'Your own authorized churn prediction history. Backend enforces record ownership.'}
          </p>
        </div>
        <button
          type="button"
          className="mgr-btn"
          onClick={triggerReload}
          disabled={state.status === 'loading'}
        >
          {state.status === 'loading' ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {/* Filters matching GET /predictions/history */}
      <section className="mgr-panel" aria-label="Prediction history filters">
        <form onSubmit={handleApplyFilters} noValidate>
          <div className="admin-filter-grid">
            <div className="admin-field">
              <label className="admin-label" htmlFor={`${scope}-ref-filter`}>
                Customer Reference
              </label>
              <input
                id={`${scope}-ref-filter`}
                type="text"
                className="admin-input"
                placeholder="Exact customer ref"
                value={draft.customerReference}
                onChange={(e) =>
                  setDraft((prev) => ({
                    ...prev,
                    customerReference: e.target.value,
                  }))
                }
              />
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor={`${scope}-risk-filter`}>
                Risk Category
              </label>
              <select
                id={`${scope}-risk-filter`}
                className="admin-select"
                value={draft.riskCategory}
                onChange={(e) =>
                  setDraft((prev) => ({
                    ...prev,
                    riskCategory: e.target.value as RiskCategory | '',
                  }))
                }
              >
                <option value="">All risk levels</option>
                <option value="Low">Low</option>
                <option value="Medium">Medium</option>
                <option value="High">High</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor={`${scope}-batch-filter`}>
                Batch ID
              </label>
              <input
                id={`${scope}-batch-filter`}
                type="text"
                inputMode="numeric"
                className="admin-input"
                placeholder="e.g. 1"
                value={draft.batchId}
                onChange={(e) =>
                  setDraft((prev) => ({ ...prev, batchId: e.target.value }))
                }
              />
            </div>

            {isManager && (
              <div className="admin-field">
                <label className="admin-label" htmlFor="manager-user-filter">
                  User ID
                </label>
                <input
                  id="manager-user-filter"
                  type="text"
                  inputMode="numeric"
                  className="admin-input"
                  placeholder="e.g. 2"
                  value={draft.userId}
                  onChange={(e) =>
                    setDraft((prev) => ({ ...prev, userId: e.target.value }))
                  }
                />
              </div>
            )}

            <div className="admin-field">
              <label className="admin-label" htmlFor={`${scope}-limit-filter`}>
                Rows per page
              </label>
              <select
                id={`${scope}-limit-filter`}
                className="admin-select"
                value={draft.limit}
                onChange={(e) =>
                  setDraft((prev) => ({
                    ...prev,
                    limit: Number.parseInt(e.target.value, 10),
                  }))
                }
              >
                {PAGE_SIZE_OPTIONS.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </div>

            <div className="admin-filter-actions">
              <button type="submit" className="mgr-btn mgr-btn--primary">
                Apply Filters
              </button>
              <button
                type="button"
                className="mgr-btn"
                onClick={handleClearFilters}
              >
                Clear
              </button>
            </div>
          </div>

          {filterError && (
            <p
              className="admin-field-error"
              role="alert"
              style={{ marginTop: '10px' }}
            >
              {filterError}
            </p>
          )}
        </form>
      </section>

      {state.status === 'loading' && (
        <div className="mgr-state-card" role="status" aria-live="polite">
          <div className="mgr-spinner" aria-hidden="true" />
          <p className="mgr-state-title">Loading prediction history...</p>
          <p className="mgr-state-message">
            Fetching authorized prediction records from the FastAPI backend.
          </p>
        </div>
      )}

      {state.status === 'error' && (
        <div
          className="mgr-state-card mgr-state-card--error"
          role="alert"
          aria-live="assertive"
        >
          <p className="mgr-state-title">Unable to load prediction history</p>
          <p className="mgr-state-message">{state.message}</p>
          <button
            type="button"
            className="mgr-btn mgr-btn--primary"
            onClick={triggerReload}
          >
            Retry
          </button>
        </div>
      )}

      {state.status === 'success' && state.items.length === 0 && (
        <div className="mgr-state-card">
          <p className="mgr-state-title">No prediction records found</p>
          <p className="mgr-state-message">
            {hasFilters
              ? 'No prediction records match your current filters.'
              : isManager
                ? 'No predictions have been recorded in the database yet.'
                : 'You have not generated any predictions yet.'}
          </p>
          <div className="admin-actions-row">
            {hasFilters && (
              <button
                type="button"
                className="mgr-btn"
                onClick={handleClearFilters}
              >
                Clear Filters
              </button>
            )}
            <button
              type="button"
              className="mgr-btn mgr-btn--primary"
              onClick={triggerReload}
            >
              Refresh
            </button>
          </div>
        </div>
      )}

      {state.status === 'success' && state.items.length > 0 && (
        <section className="mgr-panel">
          <div className="mgr-panel-header">
            <div>
              <h2 className="mgr-panel-title">Prediction Records</h2>
              <p className="mgr-panel-note">
                Showing {formatInteger(state.offset + 1)}–
                {formatInteger(state.offset + state.items.length)} of{' '}
                {formatInteger(state.total)} matching record
                {state.total === 1 ? '' : 's'}.
              </p>
            </div>
          </div>

          <div className="mgr-table-scroll">
            <table className="mgr-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Customer Ref</th>
                  {isManager && <th>Run By</th>}
                  <th>Prediction</th>
                  <th className="mgr-num">Probability</th>
                  <th>Risk</th>
                  <th>Model</th>
                  <th>Batch</th>
                  <th>Date</th>
                  <th>Explanation</th>
                </tr>
              </thead>
              <tbody>
                {state.items.map((item) => {
                  const hasExplanation = isShapExplanation(item.explanation)
                  return (
                    <tr key={item.prediction_id}>
                      <td className="mgr-code">#{item.prediction_id}</td>
                      <td>
                        <span className="mgr-code">
                          {item.customer_reference}
                        </span>
                      </td>
                      {isManager && (
                        <td>
                          <div className="admin-user-cell">
                            <strong>{item.user_full_name}</strong>
                            <span className="admin-cell-sub">
                              User #{item.user_id}
                            </span>
                          </div>
                        </td>
                      )}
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
                        {item.batch_id !== null
                          ? `#${item.batch_id}`
                          : 'Single'}
                      </td>
                      <td>{formatDateTime(item.prediction_date)}</td>
                      <td>
                        {hasExplanation ? (
                          <button
                            type="button"
                            className="mgr-btn admin-btn-sm"
                            onClick={() => handleInspectExplanation(item)}
                          >
                            View SHAP
                          </button>
                        ) : (
                          <span className="admin-cell-sub">—</span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          <div className="admin-pagination">
            <span>
              Page {formatInteger(Math.floor(state.offset / state.limit) + 1)}{' '}
              of{' '}
              {formatInteger(Math.max(1, Math.ceil(state.total / state.limit)))}
            </span>
            <div className="admin-pagination-controls">
              <button
                type="button"
                className="mgr-btn admin-btn-sm"
                onClick={() => handlePageChange(state.offset - state.limit)}
                disabled={state.offset === 0}
              >
                Previous
              </button>
              <button
                type="button"
                className="mgr-btn admin-btn-sm"
                onClick={() => handlePageChange(state.offset + state.limit)}
                disabled={state.offset + state.limit >= state.total}
              >
                Next
              </button>
            </div>
          </div>
        </section>
      )}

      {isManager &&
        inspectedItem &&
        isShapExplanation(inspectedItem.explanation) && (
          <section className="mgr-panel" aria-label="Selected SHAP explanation">
            <div className="mgr-panel-header">
              <div>
                <h2 className="mgr-panel-title">
                  SHAP Factors — {inspectedItem.customer_reference}
                </h2>
                <p className="mgr-panel-note">
                  Prediction #{inspectedItem.prediction_id} ·{' '}
                  {inspectedItem.predicted_label} (
                  {formatPercentFromRatio(inspectedItem.churn_probability)}) ·{' '}
                  {inspectedItem.risk_category} Risk
                </p>
              </div>
              <button
                type="button"
                className="mgr-btn admin-btn-sm"
                onClick={() => setInspectedItem(null)}
              >
                Close
              </button>
            </div>
            <ShapExplanationPanel explanation={inspectedItem.explanation} />
          </section>
        )}
    </div>
  )
}
