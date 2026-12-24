import { Link } from 'react-router-dom'
import {
  AiInsightPanel,
  ShapExplanationPanel,
} from '../components/common/index.ts'
import { usePredictionWorkspace } from '../hooks/usePredictionWorkspace.ts'
import { explainPredictionWithAi } from '../services/index.ts'
import {
  formatDateTime,
  formatPercentFromRatio,
} from '../utils/formatters.ts'
import './ManagerPages.css'

export function ShapExplanationsPage() {
  const {
    selectedExplanation,
    lastSingleResult,
    lastBatchResult,
    setSelectedExplanation,
  } = usePredictionWorkspace()

  const activeTarget =
    selectedExplanation ??
    (lastSingleResult?.explanation
      ? {
          customer_reference: lastSingleResult.customer_reference,
          predicted_label: lastSingleResult.predicted_label,
          churn_probability: lastSingleResult.churn_probability,
          risk_category: lastSingleResult.risk_category,
          model_version: lastSingleResult.model_version,
          prediction_date: lastSingleResult.prediction_date,
          explanation: lastSingleResult.explanation,
        }
      : null)

  const batchWithExplanations = lastBatchResult
    ? lastBatchResult.predictions.filter((p) => p.explanation !== null).slice(0, 50)
    : []

  if (!activeTarget && batchWithExplanations.length === 0) {
    return (
      <div className="mgr-page">
        <div className="mgr-state-card">
          <p className="mgr-state-title">No SHAP explanation selected</p>
          <p className="mgr-state-message">
            Run a prediction with SHAP explanations enabled, or choose{' '}
            <strong>View SHAP</strong> on any record in Prediction Results or
            Own Prediction History.
          </p>
          <div className="admin-actions-row">
            <Link
              to="/employee/predict-single"
              className="mgr-btn mgr-btn--primary"
            >
              Single Prediction
            </Link>
            <Link to="/employee/predictions" className="mgr-btn">
              Own Prediction History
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
            Inspect feature-level SHAP contributions returned by the backend ML
            pipeline. Explanations are never recalculated in the browser.
          </p>
        </div>
        {batchWithExplanations.length > 0 && (
          <div className="admin-field" style={{ minWidth: '240px' }}>
            <label className="admin-label" htmlFor="shap-picker">
              Switch customer (up to 50 from latest batch)
            </label>
            <select
              id="shap-picker"
              className="admin-select"
              value={activeTarget?.customer_reference ?? ''}
              onChange={(e) => {
                const chosen = batchWithExplanations.find(
                  (item) => item.customer_reference === e.target.value,
                )
                if (chosen?.explanation) {
                  setSelectedExplanation({
                    customer_reference: chosen.customer_reference,
                    predicted_label: chosen.predicted_label,
                    churn_probability: chosen.churn_probability,
                    risk_category: chosen.risk_category,
                    model_version: chosen.model_version,
                    prediction_date: chosen.prediction_date,
                    explanation: chosen.explanation,
                  })
                }
              }}
            >
              <option value="" disabled>
                Select a batch customer...
              </option>
              {batchWithExplanations.map((item) => (
                <option
                  key={item.prediction_id}
                  value={item.customer_reference}
                >
                  {item.customer_reference} — {item.predicted_label} (
                  {item.risk_category})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {activeTarget && (
        <>
          <section className="mgr-panel">
            <div className="mgr-panel-header">
              <div>
                <h2 className="mgr-panel-title">
                  Customer {activeTarget.customer_reference}
                </h2>
                <p className="mgr-panel-note">
                  Model v{activeTarget.model_version} · Predicted{' '}
                  {formatDateTime(activeTarget.prediction_date)}
                </p>
              </div>
              <div className="upload-actions-row">
                <span
                  className={`mgr-pill ${
                    activeTarget.predicted_label === 'Churn'
                      ? 'mgr-pill--churn'
                      : 'mgr-pill--no-churn'
                  }`}
                >
                  {activeTarget.predicted_label}
                </span>
                <span className="mgr-pill mgr-pill--selected">
                  {formatPercentFromRatio(activeTarget.churn_probability)}
                </span>
                <span
                  className={`mgr-pill ${
                    activeTarget.risk_category === 'High'
                      ? 'mgr-pill--risk-high'
                      : activeTarget.risk_category === 'Medium'
                        ? 'mgr-pill--risk-medium'
                        : 'mgr-pill--risk-low'
                  }`}
                >
                  {activeTarget.risk_category} Risk
                </span>
              </div>
            </div>

            <ShapExplanationPanel explanation={activeTarget.explanation} />
          </section>

          <AiInsightPanel
            title="Plain-English SHAP Explanation (Local Ollama)"
            description="Translates the SHAP contributing factors above into simple English without sending customer identifiers or modifying ML outputs."
            buttonLabel="Explain in Plain English"
            onGenerate={() =>
              explainPredictionWithAi({
                predicted_label: activeTarget.predicted_label,
                churn_probability: activeTarget.churn_probability,
                risk_category: activeTarget.risk_category,
                factors: activeTarget.explanation.factors.map((f) => ({
                  feature: f.feature,
                  value: f.value,
                  shap_value: f.shap_value,
                  direction: f.direction,
                })),
              })
            }
          />
        </>
      )}
    </div>
  )
}

export default ShapExplanationsPage
