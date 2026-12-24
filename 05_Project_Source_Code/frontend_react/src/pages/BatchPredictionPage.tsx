import { useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { AiInsightPanel } from '../components/common/index.ts'
import { usePredictionWorkspace } from '../hooks/usePredictionWorkspace.ts'
import {
  isApiError,
  predictBatch,
  summarizeBatchWithAi,
} from '../services/index.ts'
import type { BatchPredictionResponse } from '../types/index.ts'
import { formatInteger } from '../utils/formatters.ts'
import './ManagerPages.css'
import './AdminPages.css'

const MAX_DISPLAYED_ERRORS = 100

function getSafeBatchError(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Batch prediction request timed out. Check Prediction History before retrying to avoid duplicates.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status === 403) {
      return 'You do not have permission to process this upload batch.'
    }
    if (error.status === 404) {
      return 'Upload ID not found or its temporary staged file is no longer available.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The batch prediction service encountered a server error.'
    }
    return error.message
  }
  return 'An unexpected error occurred during batch prediction.'
}

function getStatusPillClass(
  status: BatchPredictionResponse['upload_status'],
): string {
  if (status === 'COMPLETED') {
    return 'mgr-pill mgr-pill--active'
  }
  if (status === 'PARTIAL_SUCCESS') {
    return 'mgr-pill mgr-pill--pending'
  }
  return 'mgr-pill mgr-pill--risk-high'
}

export function BatchPredictionPage() {
  const { lastUploadId, setLastBatchResult } = usePredictionWorkspace()
  const isSubmittingRef = useRef<boolean>(false)

  const [uploadIdInput, setUploadIdInput] = useState<string>(
    lastUploadId !== null ? String(lastUploadId) : '',
  )
  const [includeExplanation, setIncludeExplanation] = useState<boolean>(true)
  const [topK, setTopK] = useState<number>(5)
  const [validationError, setValidationError] = useState<string | null>(null)
  const [apiError, setApiError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [result, setResult] = useState<BatchPredictionResponse | null>(null)

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (isLoading || isSubmittingRef.current) {
      return
    }

    setValidationError(null)
    setApiError(null)

    const trimmed = uploadIdInput.trim()
    if (!/^\d+$/.test(trimmed)) {
      setValidationError('Upload ID must be a positive integer.')
      return
    }
    const uploadId = Number.parseInt(trimmed, 10)
    if (!Number.isSafeInteger(uploadId) || uploadId < 1) {
      setValidationError('Upload ID must be a positive integer (>= 1).')
      return
    }
    if (includeExplanation && (topK < 1 || topK > 19)) {
      setValidationError('Top K SHAP factors must be between 1 and 19.')
      return
    }

    isSubmittingRef.current = true
    setIsLoading(true)
    try {
      const response = await predictBatch({
        upload_id: uploadId,
        include_explanation: includeExplanation,
        top_k: topK,
      })
      setResult(response)
      setLastBatchResult(response)
    } catch (error: unknown) {
      setApiError(getSafeBatchError(error))
    } finally {
      isSubmittingRef.current = false
      setIsLoading(false)
    }
  }

  const computeBatchSummaryCounts = (batch: BatchPredictionResponse) => {
    let churn = 0
    let noChurn = 0
    let low = 0
    let medium = 0
    let high = 0
    for (const pred of batch.predictions) {
      if (pred.predicted_label === 'Churn') {
        churn += 1
      } else {
        noChurn += 1
      }
      if (pred.risk_category === 'Low') {
        low += 1
      } else if (pred.risk_category === 'Medium') {
        medium += 1
      } else {
        high += 1
      }
    }
    return { churn, noChurn, low, medium, high }
  }

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Execute partial-safe batch churn predictions using an Upload ID
            returned from the Customer Upload page.
          </p>
        </div>
        <Link to="/employee/upload" className="mgr-btn">
          Go to Customer Upload
        </Link>
      </div>

      <section className="mgr-panel" aria-labelledby="batch-pred-heading">
        <div className="mgr-panel-header">
          <div>
            <h2 id="batch-pred-heading" className="mgr-panel-title">
              Run Batch Prediction
            </h2>
            <p className="mgr-panel-note">
              First upload and validate a CSV or XLSX file on{' '}
              <strong>Customer Upload</strong> to receive an Upload ID.
              Ownership is verified by FastAPI before processing.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} noValidate aria-busy={isLoading}>
          <div className="admin-form-grid">
            <div className="admin-field">
              <label className="admin-label" htmlFor="batch-upload-id">
                Upload ID
              </label>
              <input
                id="batch-upload-id"
                type="text"
                inputMode="numeric"
                className={`admin-input${
                  validationError ? ' admin-input--invalid' : ''
                }`}
                placeholder="Enter validated Upload ID (e.g. 12)"
                value={uploadIdInput}
                onChange={(e) => {
                  setUploadIdInput(e.target.value)
                  if (validationError) {
                    setValidationError(null)
                  }
                }}
                disabled={isLoading}
                required
              />
              {lastUploadId !== null && (
                <span className="admin-hint">
                  Latest validated upload from this session: #{lastUploadId}
                </span>
              )}
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="batch-top-k">
                Top K SHAP Factors (1–19)
              </label>
              <input
                id="batch-top-k"
                type="number"
                min="1"
                max="19"
                step="1"
                className="admin-input"
                value={topK}
                onChange={(e) =>
                  setTopK(Number.parseInt(e.target.value || '5', 10))
                }
                disabled={isLoading || !includeExplanation}
              />
            </div>

            <div className="admin-field admin-field--full">
              <label className="admin-checkbox-row" htmlFor="batch-explain">
                <input
                  id="batch-explain"
                  type="checkbox"
                  checked={includeExplanation}
                  onChange={(e) => setIncludeExplanation(e.target.checked)}
                  disabled={isLoading}
                />
                <span>Include SHAP explanation factors for each row</span>
              </label>
            </div>
          </div>

          {validationError && (
            <p
              className="admin-field-error"
              role="alert"
              style={{ marginTop: '10px' }}
            >
              {validationError}
            </p>
          )}

          {apiError && (
            <div
              className="admin-banner admin-banner--error"
              role="alert"
              style={{ marginTop: '14px' }}
            >
              <span>{apiError}</span>
            </div>
          )}

          <div className="admin-form-footer">
            <button
              type="submit"
              className="mgr-btn mgr-btn--primary"
              disabled={isLoading}
            >
              {isLoading ? 'Processing Batch...' : 'Execute Batch Prediction'}
            </button>
          </div>
        </form>
      </section>

      {result && (
        <section className="mgr-panel" aria-live="polite">
          <div className="mgr-panel-header">
            <div>
              <h2 className="mgr-panel-title">
                Batch Summary — Upload #{result.upload_id}
              </h2>
              <p className="mgr-panel-note">
                File: {result.file_name} · Duplicate Rule:{' '}
                {result.duplicate_rule_status}
              </p>
            </div>
            <div className="upload-actions-row">
              <span className={getStatusPillClass(result.upload_status)}>
                {result.upload_status}
              </span>
              <Link
                to="/employee/results"
                className="mgr-btn mgr-btn--primary admin-btn-sm"
              >
                Inspect Prediction Results
              </Link>
            </div>
          </div>

          <div className="mgr-summary-strip">
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Total Rows</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(result.total_records)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Valid Rows</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(result.valid_records)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Invalid Rows</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(result.invalid_records)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Duplicates</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(result.duplicate_count)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Succeeded</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(result.successful_records)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Failed</span>
              <span className="mgr-mini-stat-value">
                {formatInteger(result.failed_records)}
              </span>
            </div>
          </div>

          <div style={{ marginTop: '20px' }}>
            <AiInsightPanel
              title="Batch Summary (Local Ollama)"
              description="Summarizes aggregate batch counts and risk tiers only — no customer identifiers or raw rows are sent to Ollama."
              buttonLabel="Summarize Batch with Local AI"
              onGenerate={() => {
                const counts = computeBatchSummaryCounts(result)
                return summarizeBatchWithAi({
                  upload_status: result.upload_status,
                  total_records: result.total_records,
                  valid_records: result.valid_records,
                  invalid_records: result.invalid_records,
                  duplicate_count: result.duplicate_count,
                  successful_records: result.successful_records,
                  failed_records: result.failed_records,
                  predicted_churn_count: counts.churn,
                  predicted_no_churn_count: counts.noChurn,
                  low_risk_count: counts.low,
                  medium_risk_count: counts.medium,
                  high_risk_count: counts.high,
                })
              }}
            />
          </div>

          {result.validation_errors.length > 0 && (
            <div style={{ marginTop: '20px' }}>
              <h3 className="mgr-panel-title" style={{ marginBottom: '10px' }}>
                Validation Errors (
                {formatInteger(result.validation_errors.length)})
              </h3>
              <div className="mgr-table-scroll">
                <table className="mgr-table">
                  <thead>
                    <tr>
                      <th>Row</th>
                      <th>Customer Ref</th>
                      <th>Type</th>
                      <th>Errors</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.validation_errors
                      .slice(0, MAX_DISPLAYED_ERRORS)
                      .map((err, idx) => (
                        <tr key={`v-${err.row_number}-${idx}`}>
                          <td className="mgr-code">{err.row_number}</td>
                          <td className="mgr-code">
                            {err.customer_reference ?? '—'}
                          </td>
                          <td>
                            <span className="mgr-pill mgr-pill--risk-high">
                              {err.error_type}
                            </span>
                          </td>
                          <td>{err.errors.join('; ')}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
              {result.validation_errors.length > MAX_DISPLAYED_ERRORS && (
                <p className="mgr-panel-note" style={{ marginTop: '8px' }}>
                  Showing first {MAX_DISPLAYED_ERRORS} validation errors.
                </p>
              )}
            </div>
          )}

          {result.processing_errors.length > 0 && (
            <div style={{ marginTop: '20px' }}>
              <h3 className="mgr-panel-title" style={{ marginBottom: '10px' }}>
                Processing Errors (
                {formatInteger(result.processing_errors.length)})
              </h3>
              <div className="mgr-table-scroll">
                <table className="mgr-table">
                  <thead>
                    <tr>
                      <th>Row</th>
                      <th>Customer Ref</th>
                      <th>Type</th>
                      <th>Errors</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.processing_errors
                      .slice(0, MAX_DISPLAYED_ERRORS)
                      .map((err, idx) => (
                        <tr key={`p-${err.row_number}-${idx}`}>
                          <td className="mgr-code">{err.row_number}</td>
                          <td className="mgr-code">{err.customer_reference}</td>
                          <td>
                            <span className="mgr-pill mgr-pill--risk-high">
                              {err.error_type}
                            </span>
                          </td>
                          <td>{err.errors.join('; ')}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  )
}

export default BatchPredictionPage
