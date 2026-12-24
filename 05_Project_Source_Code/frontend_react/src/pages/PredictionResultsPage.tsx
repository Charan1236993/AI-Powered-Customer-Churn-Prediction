import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePredictionWorkspace } from '../hooks/usePredictionWorkspace.ts'
import type { PredictionResult, RiskCategory } from '../types/index.ts'
import {
  formatDateTime,
  formatInteger,
  formatPercentFromRatio,
} from '../utils/formatters.ts'
import './ManagerPages.css'
import './AdminPages.css'

const PAGE_SIZE_OPTIONS = [25, 50, 100] as const

function getRiskPillClass(risk: RiskCategory): string {
  if (risk === 'High') {
    return 'mgr-pill mgr-pill--risk-high'
  }
  if (risk === 'Medium') {
    return 'mgr-pill mgr-pill--risk-medium'
  }
  return 'mgr-pill mgr-pill--risk-low'
}

export function PredictionResultsPage() {
  const { lastSingleResult, lastBatchResult, setSelectedExplanation } =
    usePredictionWorkspace()
  const navigate = useNavigate()

  const [sourceMode, setSourceMode] = useState<'all' | 'single' | 'batch'>(
    'all',
  )
  const [riskFilter, setRiskFilter] = useState<RiskCategory | ''>('')
  const [searchTerm, setSearchTerm] = useState<string>('')
  const [pageSize, setPageSize] = useState<number>(25)
  const [page, setPage] = useState<number>(0)

  const combinedResults = useMemo<PredictionResult[]>(() => {
    const items: PredictionResult[] = []
    if (
      lastSingleResult &&
      (sourceMode === 'all' || sourceMode === 'single')
    ) {
      items.push(lastSingleResult)
    }
    if (
      lastBatchResult &&
      (sourceMode === 'all' || sourceMode === 'batch')
    ) {
      for (const pred of lastBatchResult.predictions) {
        items.push(pred)
      }
    }
    return items
  }, [lastSingleResult, lastBatchResult, sourceMode])

  const filteredResults = useMemo<PredictionResult[]>(() => {
    const needle = searchTerm.trim().toLowerCase()
    return combinedResults.filter((item) => {
      if (riskFilter !== '' && item.risk_category !== riskFilter) {
        return false
      }
      if (
        needle.length > 0 &&
        !item.customer_reference.toLowerCase().includes(needle)
      ) {
        return false
      }
      return true
    })
  }, [combinedResults, riskFilter, searchTerm])

  const totalPages = Math.max(1, Math.ceil(filteredResults.length / pageSize))
  const safePage = Math.min(page, totalPages - 1)
  const pageItems = filteredResults.slice(
    safePage * pageSize,
    safePage * pageSize + pageSize,
  )

  const handleViewShap = (item: PredictionResult) => {
    if (!item.explanation) {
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

  if (!lastSingleResult && !lastBatchResult) {
    return (
      <div className="mgr-page">
        <div className="mgr-state-card">
          <p className="mgr-state-title">No session prediction results yet</p>
          <p className="mgr-state-message">
            Run a Single Prediction or execute a Batch Prediction to inspect
            live results here. Previously saved records are available in Own
            Prediction History.
          </p>
          <div className="admin-actions-row">
            <Link
              to="/employee/predict-single"
              className="mgr-btn mgr-btn--primary"
            >
              Single Prediction
            </Link>
            <Link to="/employee/predict-batch" className="mgr-btn">
              Batch Prediction
            </Link>
            <Link to="/employee/predictions" className="mgr-btn">
              Own History
            </Link>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Client-side paginated results from your current in-memory session.
            Large batches render only the active page for responsiveness.
          </p>
        </div>
        {lastBatchResult && (
          <span
            className={`mgr-pill ${
              lastBatchResult.upload_status === 'COMPLETED'
                ? 'mgr-pill--active'
                : lastBatchResult.upload_status === 'PARTIAL_SUCCESS'
                  ? 'mgr-pill--pending'
                  : 'mgr-pill--risk-high'
            }`}
          >
            Batch #{lastBatchResult.upload_id}: {lastBatchResult.upload_status}
          </span>
        )}
      </div>

      {/* Filters */}
      <section className="mgr-panel" aria-label="Filter prediction results">
        <div className="admin-filter-grid">
          <div className="admin-field">
            <label className="admin-label" htmlFor="res-source">
              Source
            </label>
            <select
              id="res-source"
              className="admin-select"
              value={sourceMode}
              onChange={(e) => {
                setSourceMode(e.target.value as 'all' | 'single' | 'batch')
                setPage(0)
              }}
            >
              <option value="all">All session results</option>
              <option value="single" disabled={!lastSingleResult}>
                Latest single prediction
              </option>
              <option value="batch" disabled={!lastBatchResult}>
                Latest batch prediction
              </option>
            </select>
          </div>

          <div className="admin-field">
            <label className="admin-label" htmlFor="res-risk">
              Risk Category
            </label>
            <select
              id="res-risk"
              className="admin-select"
              value={riskFilter}
              onChange={(e) => {
                setRiskFilter(e.target.value as RiskCategory | '')
                setPage(0)
              }}
            >
              <option value="">All risk tiers</option>
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
            </select>
          </div>

          <div className="admin-field">
            <label className="admin-label" htmlFor="res-search">
              Search Customer Ref
            </label>
            <input
              id="res-search"
              type="text"
              className="admin-input"
              placeholder="Filter by reference..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value)
                setPage(0)
              }}
            />
          </div>

          <div className="admin-field">
            <label className="admin-label" htmlFor="res-size">
              Rows per page
            </label>
            <select
              id="res-size"
              className="admin-select"
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number.parseInt(e.target.value, 10))
                setPage(0)
              }}
            >
              {PAGE_SIZE_OPTIONS.map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      <section className="mgr-panel">
        <div className="mgr-panel-header">
          <div>
            <h2 className="mgr-panel-title">Session Prediction Results</h2>
            <p className="mgr-panel-note">
              {filteredResults.length === 0
                ? 'No results match the current filter.'
                : `Showing ${formatInteger(safePage * pageSize + 1)}–${formatInteger(
                    safePage * pageSize + pageItems.length,
                  )} of ${formatInteger(filteredResults.length)} records.`}
            </p>
          </div>
        </div>

        {pageItems.length === 0 ? (
          <p className="mgr-panel-note">
            Adjust your source, risk, or search filter to view records.
          </p>
        ) : (
          <>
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
                    <th>SHAP</th>
                  </tr>
                </thead>
                <tbody>
                  {pageItems.map((item) => (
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
                      <td>
                        {item.model_name} v{item.model_version}
                      </td>
                      <td>
                        {item.batch_id !== null
                          ? `#${item.batch_id}`
                          : 'Single'}
                      </td>
                      <td>{formatDateTime(item.prediction_date)}</td>
                      <td>
                        {item.explanation ? (
                          <button
                            type="button"
                            className="mgr-btn admin-btn-sm"
                            onClick={() => handleViewShap(item)}
                          >
                            Explain
                          </button>
                        ) : (
                          <span className="admin-cell-sub">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="admin-pagination">
              <span>
                Page {formatInteger(safePage + 1)} of{' '}
                {formatInteger(totalPages)}
              </span>
              <div className="admin-pagination-controls">
                <button
                  type="button"
                  className="mgr-btn admin-btn-sm"
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  disabled={safePage === 0}
                >
                  Previous
                </button>
                <button
                  type="button"
                  className="mgr-btn admin-btn-sm"
                  onClick={() =>
                    setPage((p) => Math.min(totalPages - 1, p + 1))
                  }
                  disabled={safePage >= totalPages - 1}
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  )
}

export default PredictionResultsPage
