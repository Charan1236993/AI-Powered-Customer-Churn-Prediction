import { useEffect, useState } from 'react'
import { getModelMetrics, isApiError } from '../services/index.ts'
import type { ModelMetricItem, ModelMetricsResponse } from '../types/index.ts'
import {
  clampPercentage,
  formatDateTime,
  formatInteger,
  formatPercentFromRatio,
} from '../utils/formatters.ts'
import './ManagerPages.css'

type LoadState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; data: ModelMetricsResponse }

function getSafeErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Loading model metrics timed out. Please retry.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 403) {
      return 'Manager permission is required to view model evaluation metrics.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The server encountered an error while loading model metrics.'
    }
    return error.message
  }
  return 'An unexpected error occurred while loading model metrics.'
}

function isTwoByTwoMatrix(
  value: number[][] | string,
): value is [[number, number], [number, number]] {
  return (
    Array.isArray(value) &&
    value.length === 2 &&
    Array.isArray(value[0]) &&
    Array.isArray(value[1]) &&
    value[0].length === 2 &&
    value[1].length === 2 &&
    typeof value[0][0] === 'number' &&
    typeof value[0][1] === 'number' &&
    typeof value[1][0] === 'number' &&
    typeof value[1][1] === 'number'
  )
}

interface ConfusionMatrixViewProps {
  matrix: number[][] | string
}

function ConfusionMatrixView({ matrix }: ConfusionMatrixViewProps) {
  if (!isTwoByTwoMatrix(matrix)) {
    return (
      <div className="mgr-cm-wrapper">
        <span className="mgr-cm-heading">Confusion Matrix</span>
        <pre className="mgr-cm-raw">
          {typeof matrix === 'string' ? matrix : JSON.stringify(matrix)}
        </pre>
      </div>
    )
  }

  const [[tn, fp], [fn, tp]] = matrix

  return (
    <div className="mgr-cm-wrapper">
      <span className="mgr-cm-heading">Confusion Matrix</span>
      <table className="mgr-cm-grid" aria-label="Confusion matrix">
        <thead>
          <tr>
            <th scope="col" aria-label="Actual versus predicted" />
            <th scope="col">Pred: No Churn</th>
            <th scope="col">Pred: Churn</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Actual: No Churn</th>
            <td className="mgr-cm-cell--correct">
              <span className="mgr-cm-cell-label">TN</span>
              <span className="mgr-cm-cell-value">{formatInteger(tn)}</span>
            </td>
            <td className="mgr-cm-cell--error">
              <span className="mgr-cm-cell-label">FP</span>
              <span className="mgr-cm-cell-value">{formatInteger(fp)}</span>
            </td>
          </tr>
          <tr>
            <th scope="row">Actual: Churn</th>
            <td className="mgr-cm-cell--error">
              <span className="mgr-cm-cell-label">FN</span>
              <span className="mgr-cm-cell-value">{formatInteger(fn)}</span>
            </td>
            <td className="mgr-cm-cell--correct">
              <span className="mgr-cm-cell-label">TP</span>
              <span className="mgr-cm-cell-value">{formatInteger(tp)}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  )
}

interface MetricBarProps {
  label: string
  ratio: number
  barClass: string
}

function MetricBar({ label, ratio, barClass }: MetricBarProps) {
  const percentValue = ratio * 100
  return (
    <div className="mgr-bar-item">
      <div className="mgr-bar-label-row">
        <span className="mgr-bar-name">{label}</span>
        <span className="mgr-bar-value">{formatPercentFromRatio(ratio)}</span>
      </div>
      <div className="mgr-bar-track" aria-hidden="true">
        <div
          className={`mgr-bar-fill ${barClass}`}
          style={{ width: `${clampPercentage(percentValue)}%` }}
        />
      </div>
    </div>
  )
}

export function ModelMetricsPage() {
  const [reloadCount, setReloadCount] = useState<number>(0)
  const [state, setState] = useState<LoadState>({ status: 'loading' })

  useEffect(() => {
    let active = true

    getModelMetrics()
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
            Read-only offline evaluation metrics stored in SQLite. No model
            retraining or selection changes are performed here.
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
          <p className="mgr-state-title">Loading model metrics...</p>
          <p className="mgr-state-message">
            Fetching saved evaluation records from the FastAPI backend.
          </p>
        </div>
      )}

      {state.status === 'error' && (
        <div
          className="mgr-state-card mgr-state-card--error"
          role="alert"
          aria-live="assertive"
        >
          <p className="mgr-state-title">Unable to load model metrics</p>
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
        <ModelMetricsContent data={state.data} onRefresh={handleRetry} />
      )}
    </div>
  )
}

interface ModelMetricsContentProps {
  data: ModelMetricsResponse
  onRefresh: () => void
}

function ModelMetricsContent({ data, onRefresh }: ModelMetricsContentProps) {
  const {
    models,
    selected_model: selectedModelName,
    ml_acceptance_thresholds_status: acceptanceStatus,
    note,
  } = data

  if (models.length === 0) {
    return (
      <div className="mgr-state-card">
        <p className="mgr-state-title">No model metrics found</p>
        <p className="mgr-state-message">
          The backend returned no saved model evaluation records.
        </p>
        <button
          type="button"
          className="mgr-btn mgr-btn--primary"
          onClick={onRefresh}
        >
          Refresh
        </button>
      </div>
    )
  }

  return (
    <>
      <div className="mgr-notice-banner">
        <span>
          <strong>Selected Model:</strong>{' '}
          {selectedModelName ?? 'None marked selected'} · {note}
        </span>
        <span className="mgr-pill mgr-pill--pending">
          ML Acceptance Thresholds: {acceptanceStatus}
        </span>
      </div>

      {/* Comparison table */}
      <section className="mgr-panel">
        <div className="mgr-panel-header">
          <h2 className="mgr-panel-title">Model Comparison Summary</h2>
        </div>

        <div className="mgr-table-scroll">
          <table className="mgr-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>Version</th>
                <th className="mgr-num">Accuracy</th>
                <th className="mgr-num">Precision</th>
                <th className="mgr-num">Recall</th>
                <th className="mgr-num">F1 Score</th>
                <th className="mgr-num">ROC-AUC</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {models.map((model: ModelMetricItem) => (
                <tr key={model.metric_id}>
                  <td>
                    <strong>{model.model_name}</strong>
                  </td>
                  <td>v{model.model_version}</td>
                  <td className="mgr-num">
                    {formatPercentFromRatio(model.accuracy)}
                  </td>
                  <td className="mgr-num">
                    {formatPercentFromRatio(model.precision)}
                  </td>
                  <td className="mgr-num">
                    {formatPercentFromRatio(model.recall)}
                  </td>
                  <td className="mgr-num">
                    {formatPercentFromRatio(model.f1_score)}
                  </td>
                  <td className="mgr-num">
                    {formatPercentFromRatio(model.roc_auc)}
                  </td>
                  <td>
                    {model.is_selected ? (
                      <span className="mgr-pill mgr-pill--selected">
                        Selected
                      </span>
                    ) : (
                      <span className="mgr-panel-note">Evaluated</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Detailed cards with visual bars and confusion matrix */}
      <section
        className="mgr-model-cards"
        aria-label="Detailed model evaluations"
      >
        {models.map((model: ModelMetricItem) => (
          <article
            key={model.metric_id}
            className={`mgr-model-card${
              model.is_selected ? ' mgr-model-card--selected' : ''
            }`}
          >
            <div className="mgr-model-card-header">
              <div>
                <h3 className="mgr-model-name">{model.model_name}</h3>
                <div className="mgr-model-version">
                  Version {model.model_version}
                </div>
              </div>
              {model.is_selected && (
                <span className="mgr-pill mgr-pill--selected">Selected</span>
              )}
            </div>

            <div className="mgr-bar-list">
              <MetricBar
                label="Accuracy"
                ratio={model.accuracy}
                barClass="mgr-bar-fill--blue"
              />
              <MetricBar
                label="Precision"
                ratio={model.precision}
                barClass="mgr-bar-fill--slate"
              />
              <MetricBar
                label="Recall"
                ratio={model.recall}
                barClass="mgr-bar-fill--green"
              />
              <MetricBar
                label="F1 Score"
                ratio={model.f1_score}
                barClass="mgr-bar-fill--amber"
              />
              <MetricBar
                label="ROC-AUC"
                ratio={model.roc_auc}
                barClass="mgr-bar-fill--blue"
              />
            </div>

            <ConfusionMatrixView matrix={model.confusion_matrix} />

            <div className="mgr-model-meta">
              <div>
                <strong>Dataset:</strong> {model.evaluation_dataset}
              </div>
              <div>
                <strong>Method:</strong> {model.evaluation_method}
              </div>
              <div>
                <strong>Evaluated:</strong>{' '}
                {formatDateTime(model.evaluation_date)}
              </div>
            </div>
          </article>
        ))}
      </section>
    </>
  )
}

export default ModelMetricsPage
