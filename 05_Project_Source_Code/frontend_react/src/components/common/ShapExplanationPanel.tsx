import type { ShapDirection, ShapExplanation } from '../../types/index.ts'
import './ShapExplanationPanel.css'

interface ShapExplanationPanelProps {
  explanation: ShapExplanation
  heading?: string
}

function directionLabel(direction: ShapDirection): string {
  switch (direction) {
    case 'increases_churn_risk':
      return 'Increases churn risk'
    case 'decreases_churn_risk':
      return 'Decreases churn risk'
    case 'neutral':
      return 'Neutral'
  }
}

function directionPillClass(direction: ShapDirection): string {
  switch (direction) {
    case 'increases_churn_risk':
      return 'mgr-pill mgr-pill--risk-high'
    case 'decreases_churn_risk':
      return 'mgr-pill mgr-pill--risk-low'
    case 'neutral':
      return 'mgr-pill mgr-pill--inactive'
  }
}

export function ShapExplanationPanel({
  explanation,
  heading = 'SHAP Contributing Factors',
}: ShapExplanationPanelProps) {
  const { factors, disclaimer } = explanation
  const maxAbs = factors.reduce(
    (max, item) => Math.max(max, Math.abs(item.shap_value)),
    0,
  )

  return (
    <div className="shap-panel">
      <div className="mgr-panel-header" style={{ marginBottom: 0 }}>
        <h3 className="mgr-panel-title">{heading}</h3>
        <div className="shap-legend" aria-label="Influence direction legend">
          <span className="shap-legend-item">
            <span className="shap-legend-swatch shap-legend-swatch--up" />
            Increases risk
          </span>
          <span className="shap-legend-item">
            <span className="shap-legend-swatch shap-legend-swatch--down" />
            Decreases risk
          </span>
          <span className="shap-legend-item">
            <span className="shap-legend-swatch shap-legend-swatch--neutral" />
            Neutral
          </span>
        </div>
      </div>

      <div className="shap-disclaimer" role="note">
        <strong>Non-causal notice:</strong> {disclaimer}
      </div>

      {factors.length === 0 ? (
        <p className="mgr-panel-note">
          No contributing SHAP factors were returned for this prediction.
        </p>
      ) : (
        <div className="shap-factor-list">
          {factors.map((factor, idx) => {
            const halfWidthPct =
              maxAbs > 0 ? (Math.abs(factor.shap_value) / maxAbs) * 50 : 0
            return (
              <div
                key={`${factor.encoded_feature}-${idx}`}
                className="shap-factor-row"
              >
                <div className="shap-factor-info">
                  <span className="shap-factor-name">{factor.feature}</span>
                  <span className="shap-factor-value">
                    Value:{' '}
                    {factor.value !== null && factor.value !== undefined
                      ? String(factor.value)
                      : '—'}
                  </span>
                </div>

                <div
                  className="shap-diverging-track"
                  aria-hidden="true"
                  title={`SHAP impact: ${factor.shap_value}`}
                >
                  <span className="shap-diverging-center" />
                  {factor.direction === 'increases_churn_risk' && (
                    <span
                      className="shap-diverging-bar shap-diverging-bar--up"
                      style={{ width: `${Math.max(2, halfWidthPct)}%` }}
                    />
                  )}
                  {factor.direction === 'decreases_churn_risk' && (
                    <span
                      className="shap-diverging-bar shap-diverging-bar--down"
                      style={{ width: `${Math.max(2, halfWidthPct)}%` }}
                    />
                  )}
                  {factor.direction === 'neutral' && (
                    <span className="shap-diverging-bar shap-diverging-bar--neutral" />
                  )}
                </div>

                <div className="shap-factor-metric">
                  <span className="shap-score">
                    {factor.shap_value > 0 ? '+' : ''}
                    {factor.shap_value.toFixed(6)}
                  </span>
                  <span className={directionPillClass(factor.direction)}>
                    {directionLabel(factor.direction)}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
