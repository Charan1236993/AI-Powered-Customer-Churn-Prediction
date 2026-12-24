import { useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import {
  AiInsightPanel,
  ShapExplanationPanel,
} from '../components/common/index.ts'
import { usePredictionWorkspace } from '../hooks/usePredictionWorkspace.ts'
import {
  explainPredictionWithAi,
  isApiError,
  predictSingle,
} from '../services/index.ts'
import type {
  ContractType,
  Gender,
  InternetDependentService,
  InternetService,
  MultipleLines,
  PaymentMethod,
  RiskCategory,
  SinglePredictionRequest,
  SinglePredictionResponse,
  YesNo,
} from '../types/index.ts'
import {
  formatDateTime,
  formatDecimal,
  formatPercentFromRatio,
} from '../utils/formatters.ts'
import './ManagerPages.css'
import './AdminPages.css'

interface SingleFormState {
  customer_reference: string
  gender: Gender
  senior_citizen: '0' | '1'
  partner: YesNo
  dependents: YesNo
  tenure: string
  phone_service: YesNo
  multiple_lines: MultipleLines
  internet_service: InternetService
  online_security: InternetDependentService
  online_backup: InternetDependentService
  device_protection: InternetDependentService
  tech_support: InternetDependentService
  streaming_tv: InternetDependentService
  streaming_movies: InternetDependentService
  contract: ContractType
  paperless_billing: YesNo
  payment_method: PaymentMethod
  monthly_charges: string
  total_charges: string
  include_explanation: boolean
  top_k: number
}

const INITIAL_FORM: SingleFormState = {
  customer_reference: '',
  gender: 'Female',
  senior_citizen: '0',
  partner: 'No',
  dependents: 'No',
  tenure: '',
  phone_service: 'Yes',
  multiple_lines: 'No',
  internet_service: 'DSL',
  online_security: 'No',
  online_backup: 'No',
  device_protection: 'No',
  tech_support: 'No',
  streaming_tv: 'No',
  streaming_movies: 'No',
  contract: 'Month-to-month',
  paperless_billing: 'Yes',
  payment_method: 'Electronic check',
  monthly_charges: '',
  total_charges: '',
  include_explanation: true,
  top_k: 5,
}

type FieldErrors = Partial<
  Record<
    | 'customer_reference'
    | 'tenure'
    | 'monthly_charges'
    | 'total_charges'
    | 'top_k',
    string
  >
>

function getRiskPillClass(risk: RiskCategory): string {
  if (risk === 'High') {
    return 'mgr-pill mgr-pill--risk-high'
  }
  if (risk === 'Medium') {
    return 'mgr-pill mgr-pill--risk-medium'
  }
  return 'mgr-pill mgr-pill--risk-low'
}

function getSafePredictionError(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Prediction request timed out. Please retry.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service. Ensure FastAPI is running and retry.'
    }
    if (error.status === 401) {
      return 'Your session has expired. Please sign in again.'
    }
    if (error.status === 403) {
      return 'You do not have permission to run predictions.'
    }
    if (error.status !== null && error.status >= 500) {
      return 'The prediction service encountered an error. Please try again later.'
    }
    return error.message
  }
  return 'An unexpected error occurred while running the prediction.'
}

export function SinglePredictionPage() {
  const { setLastSingleResult, setSelectedExplanation } =
    usePredictionWorkspace()
  const isSubmittingRef = useRef<boolean>(false)

  const [form, setForm] = useState<SingleFormState>(INITIAL_FORM)
  const [errors, setErrors] = useState<FieldErrors>({})
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [apiError, setApiError] = useState<string | null>(null)
  const [result, setResult] = useState<SinglePredictionResponse | null>(null)

  const validate = (): {
    fieldErrors: FieldErrors
    payload?: SinglePredictionRequest
  } => {
    const fieldErrors: FieldErrors = {}
    const ref = form.customer_reference.trim()
    if (!ref) {
      fieldErrors.customer_reference = 'Customer reference is required.'
    }

    const tenureTrim = form.tenure.trim()
    let parsedTenure: number | null = null
    if (!tenureTrim || !/^\d+$/.test(tenureTrim)) {
      fieldErrors.tenure = 'Tenure must be a non-negative integer.'
    } else {
      parsedTenure = Number.parseInt(tenureTrim, 10)
      if (!Number.isSafeInteger(parsedTenure) || parsedTenure < 0) {
        fieldErrors.tenure = 'Tenure must be 0 or greater.'
      }
    }

    const mcTrim = form.monthly_charges.trim()
    const parsedMonthly = Number(mcTrim)
    if (!mcTrim || !Number.isFinite(parsedMonthly) || parsedMonthly < 0) {
      fieldErrors.monthly_charges =
        'Monthly charges must be a non-negative number.'
    }

    // Exact backend rule (ml/preprocess.py):
    // blank TotalCharges is allowed ONLY when tenure === 0.
    const tcTrim = form.total_charges.trim()
    let parsedTotal: number | '' = ''
    if (tcTrim === '') {
      if (parsedTenure === 0) {
        parsedTotal = ''
      } else {
        fieldErrors.total_charges =
          'Total charges is required when tenure is greater than 0 (blank allowed only when tenure is 0).'
      }
    } else {
      const numTotal = Number(tcTrim)
      if (!Number.isFinite(numTotal) || numTotal < 0) {
        fieldErrors.total_charges =
          'Total charges must be a non-negative number.'
      } else {
        parsedTotal = numTotal
      }
    }

    if (form.include_explanation && (form.top_k < 1 || form.top_k > 19)) {
      fieldErrors.top_k = 'Top K factors must be between 1 and 19.'
    }

    if (Object.keys(fieldErrors).length > 0 || parsedTenure === null) {
      return { fieldErrors }
    }

    return {
      fieldErrors: {},
      payload: {
        customer_reference: ref,
        gender: form.gender,
        senior_citizen: form.senior_citizen === '1' ? 1 : 0,
        partner: form.partner,
        dependents: form.dependents,
        tenure: parsedTenure,
        phone_service: form.phone_service,
        multiple_lines: form.multiple_lines,
        internet_service: form.internet_service,
        online_security: form.online_security,
        online_backup: form.online_backup,
        device_protection: form.device_protection,
        tech_support: form.tech_support,
        streaming_tv: form.streaming_tv,
        streaming_movies: form.streaming_movies,
        contract: form.contract,
        paperless_billing: form.paperless_billing,
        payment_method: form.payment_method,
        monthly_charges: parsedMonthly,
        total_charges: parsedTotal,
      },
    }
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (isLoading || isSubmittingRef.current) {
      return
    }

    setApiError(null)
    const { fieldErrors, payload } = validate()
    setErrors(fieldErrors)
    if (!payload) {
      return
    }

    isSubmittingRef.current = true
    setIsLoading(true)
    try {
      const response = await predictSingle(payload, {
        include_explanation: form.include_explanation,
        top_k: form.top_k,
      })
      setResult(response)
      setLastSingleResult(response)
      if (response.explanation) {
        setSelectedExplanation({
          customer_reference: response.customer_reference,
          predicted_label: response.predicted_label,
          churn_probability: response.churn_probability,
          risk_category: response.risk_category,
          model_version: response.model_version,
          prediction_date: response.prediction_date,
          explanation: response.explanation,
        })
      }
    } catch (error: unknown) {
      setApiError(getSafePredictionError(error))
    } finally {
      isSubmittingRef.current = false
      setIsLoading(false)
    }
  }

  const handleReset = () => {
    setForm(INITIAL_FORM)
    setErrors({})
    setApiError(null)
    setResult(null)
  }

  const updateField = <K extends keyof SingleFormState>(
    key: K,
    value: SingleFormState[K],
  ) => {
    setForm((prev) => ({ ...prev, [key]: value }))
    if (key in errors) {
      setErrors((prev) => ({ ...prev, [key]: undefined }))
    }
  }

  return (
    <div className="mgr-page">
      <div className="mgr-toolbar">
        <div className="mgr-toolbar-copy">
          <p className="mgr-page-subtitle">
            Run a churn risk prediction for one customer using the saved ML
            model and SHAP explainability pipeline.
          </p>
        </div>
        <button
          type="button"
          className="mgr-btn"
          onClick={handleReset}
          disabled={isLoading}
        >
          Reset Form
        </button>
      </div>

      {apiError && (
        <div className="admin-banner admin-banner--error" role="alert">
          <span>{apiError}</span>
        </div>
      )}

      <section className="mgr-panel" aria-labelledby="single-pred-heading">
        <div className="mgr-panel-header">
          <div>
            <h2 id="single-pred-heading" className="mgr-panel-title">
              Customer Profile &amp; Service Inputs
            </h2>
            <p className="mgr-panel-note">
              All 19 model features and the customer reference are validated by
              FastAPI. Customer reference is excluded from ML prediction inputs.
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} noValidate aria-busy={isLoading}>
          <div className="admin-form-grid">
            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-ref">
                Customer Reference
              </label>
              <input
                id="sp-ref"
                type="text"
                className={`admin-input${
                  errors.customer_reference ? ' admin-input--invalid' : ''
                }`}
                placeholder="e.g. CUST-1001"
                value={form.customer_reference}
                onChange={(e) =>
                  updateField('customer_reference', e.target.value)
                }
                disabled={isLoading}
                required
              />
              {errors.customer_reference && (
                <p className="admin-field-error" role="alert">
                  {errors.customer_reference}
                </p>
              )}
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-gender">
                Gender
              </label>
              <select
                id="sp-gender"
                className="admin-select"
                value={form.gender}
                onChange={(e) =>
                  updateField('gender', e.target.value as Gender)
                }
                disabled={isLoading}
              >
                <option value="Female">Female</option>
                <option value="Male">Male</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-senior">
                Senior Citizen
              </label>
              <select
                id="sp-senior"
                className="admin-select"
                value={form.senior_citizen}
                onChange={(e) =>
                  updateField('senior_citizen', e.target.value as '0' | '1')
                }
                disabled={isLoading}
              >
                <option value="0">0 (No)</option>
                <option value="1">1 (Yes)</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-partner">
                Partner
              </label>
              <select
                id="sp-partner"
                className="admin-select"
                value={form.partner}
                onChange={(e) =>
                  updateField('partner', e.target.value as YesNo)
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-dependents">
                Dependents
              </label>
              <select
                id="sp-dependents"
                className="admin-select"
                value={form.dependents}
                onChange={(e) =>
                  updateField('dependents', e.target.value as YesNo)
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-tenure">
                Tenure (months)
              </label>
              <input
                id="sp-tenure"
                type="number"
                min="0"
                step="1"
                className={`admin-input${
                  errors.tenure ? ' admin-input--invalid' : ''
                }`}
                value={form.tenure}
                onChange={(e) => updateField('tenure', e.target.value)}
                disabled={isLoading}
                required
              />
              {errors.tenure && (
                <p className="admin-field-error" role="alert">
                  {errors.tenure}
                </p>
              )}
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-phone">
                Phone Service
              </label>
              <select
                id="sp-phone"
                className="admin-select"
                value={form.phone_service}
                onChange={(e) =>
                  updateField('phone_service', e.target.value as YesNo)
                }
                disabled={isLoading}
              >
                <option value="Yes">Yes</option>
                <option value="No">No</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-lines">
                Multiple Lines
              </label>
              <select
                id="sp-lines"
                className="admin-select"
                value={form.multiple_lines}
                onChange={(e) =>
                  updateField(
                    'multiple_lines',
                    e.target.value as MultipleLines,
                  )
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No phone service">No phone service</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-internet">
                Internet Service
              </label>
              <select
                id="sp-internet"
                className="admin-select"
                value={form.internet_service}
                onChange={(e) =>
                  updateField(
                    'internet_service',
                    e.target.value as InternetService,
                  )
                }
                disabled={isLoading}
              >
                <option value="DSL">DSL</option>
                <option value="Fiber optic">Fiber optic</option>
                <option value="No">No</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-sec">
                Online Security
              </label>
              <select
                id="sp-sec"
                className="admin-select"
                value={form.online_security}
                onChange={(e) =>
                  updateField(
                    'online_security',
                    e.target.value as InternetDependentService,
                  )
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-backup">
                Online Backup
              </label>
              <select
                id="sp-backup"
                className="admin-select"
                value={form.online_backup}
                onChange={(e) =>
                  updateField(
                    'online_backup',
                    e.target.value as InternetDependentService,
                  )
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-device">
                Device Protection
              </label>
              <select
                id="sp-device"
                className="admin-select"
                value={form.device_protection}
                onChange={(e) =>
                  updateField(
                    'device_protection',
                    e.target.value as InternetDependentService,
                  )
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-tech">
                Tech Support
              </label>
              <select
                id="sp-tech"
                className="admin-select"
                value={form.tech_support}
                onChange={(e) =>
                  updateField(
                    'tech_support',
                    e.target.value as InternetDependentService,
                  )
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-tv">
                Streaming TV
              </label>
              <select
                id="sp-tv"
                className="admin-select"
                value={form.streaming_tv}
                onChange={(e) =>
                  updateField(
                    'streaming_tv',
                    e.target.value as InternetDependentService,
                  )
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-movies">
                Streaming Movies
              </label>
              <select
                id="sp-movies"
                className="admin-select"
                value={form.streaming_movies}
                onChange={(e) =>
                  updateField(
                    'streaming_movies',
                    e.target.value as InternetDependentService,
                  )
                }
                disabled={isLoading}
              >
                <option value="No">No</option>
                <option value="Yes">Yes</option>
                <option value="No internet service">No internet service</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-contract">
                Contract
              </label>
              <select
                id="sp-contract"
                className="admin-select"
                value={form.contract}
                onChange={(e) =>
                  updateField('contract', e.target.value as ContractType)
                }
                disabled={isLoading}
              >
                <option value="Month-to-month">Month-to-month</option>
                <option value="One year">One year</option>
                <option value="Two year">Two year</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-paperless">
                Paperless Billing
              </label>
              <select
                id="sp-paperless"
                className="admin-select"
                value={form.paperless_billing}
                onChange={(e) =>
                  updateField('paperless_billing', e.target.value as YesNo)
                }
                disabled={isLoading}
              >
                <option value="Yes">Yes</option>
                <option value="No">No</option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-payment">
                Payment Method
              </label>
              <select
                id="sp-payment"
                className="admin-select"
                value={form.payment_method}
                onChange={(e) =>
                  updateField(
                    'payment_method',
                    e.target.value as PaymentMethod,
                  )
                }
                disabled={isLoading}
              >
                <option value="Electronic check">Electronic check</option>
                <option value="Mailed check">Mailed check</option>
                <option value="Bank transfer (automatic)">
                  Bank transfer (automatic)
                </option>
                <option value="Credit card (automatic)">
                  Credit card (automatic)
                </option>
              </select>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-monthly">
                Monthly Charges
              </label>
              <input
                id="sp-monthly"
                type="number"
                min="0"
                step="0.01"
                className={`admin-input${
                  errors.monthly_charges ? ' admin-input--invalid' : ''
                }`}
                value={form.monthly_charges}
                onChange={(e) =>
                  updateField('monthly_charges', e.target.value)
                }
                disabled={isLoading}
                required
              />
              {errors.monthly_charges && (
                <p className="admin-field-error" role="alert">
                  {errors.monthly_charges}
                </p>
              )}
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-total">
                Total Charges
              </label>
              <input
                id="sp-total"
                type="number"
                min="0"
                step="0.01"
                className={`admin-input${
                  errors.total_charges ? ' admin-input--invalid' : ''
                }`}
                value={form.total_charges}
                onChange={(e) => updateField('total_charges', e.target.value)}
                disabled={isLoading}
                placeholder="Blank allowed only if tenure = 0"
              />
              <span className="admin-hint">
                Leave blank only when tenure is 0 (backend maps to 0.0).
              </span>
              {errors.total_charges && (
                <p className="admin-field-error" role="alert">
                  {errors.total_charges}
                </p>
              )}
            </div>

            <div className="admin-field">
              <label className="admin-checkbox-row" htmlFor="sp-explain">
                <input
                  id="sp-explain"
                  type="checkbox"
                  checked={form.include_explanation}
                  onChange={(e) =>
                    updateField('include_explanation', e.target.checked)
                  }
                  disabled={isLoading}
                />
                <span>Include SHAP explanation factors</span>
              </label>
            </div>

            <div className="admin-field">
              <label className="admin-label" htmlFor="sp-topk">
                Top K SHAP Factors (1–19)
              </label>
              <input
                id="sp-topk"
                type="number"
                min="1"
                max="19"
                step="1"
                className={`admin-input${
                  errors.top_k ? ' admin-input--invalid' : ''
                }`}
                value={form.top_k}
                onChange={(e) =>
                  updateField(
                    'top_k',
                    Number.parseInt(e.target.value || '5', 10),
                  )
                }
                disabled={isLoading || !form.include_explanation}
              />
              {errors.top_k && (
                <p className="admin-field-error" role="alert">
                  {errors.top_k}
                </p>
              )}
            </div>
          </div>

          <div className="admin-form-footer">
            <button
              type="button"
              className="mgr-btn"
              onClick={handleReset}
              disabled={isLoading}
            >
              Clear
            </button>
            <button
              type="submit"
              className="mgr-btn mgr-btn--primary"
              disabled={isLoading}
            >
              {isLoading ? 'Predicting...' : 'Run Single Prediction'}
            </button>
          </div>
        </form>
      </section>

      {result && (
        <section className="mgr-panel" aria-live="polite">
          <div className="mgr-panel-header">
            <div>
              <h2 className="mgr-panel-title">
                Prediction Result — {result.customer_reference}
              </h2>
              <p className="mgr-panel-note">
                Prediction #{result.prediction_id} · Model {result.model_name}{' '}
                (v{result.model_version}) ·{' '}
                {formatDateTime(result.prediction_date)}
              </p>
            </div>
            <div className="upload-actions-row">
              <span
                className={`mgr-pill ${
                  result.predicted_label === 'Churn'
                    ? 'mgr-pill--churn'
                    : 'mgr-pill--no-churn'
                }`}
              >
                {result.predicted_label} ({result.predicted_class})
              </span>
              <span className={getRiskPillClass(result.risk_category)}>
                {result.risk_category} Risk
              </span>
            </div>
          </div>

          <div className="mgr-summary-strip">
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Churn Probability</span>
              <span className="mgr-mini-stat-value">
                {formatPercentFromRatio(result.churn_probability)}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Predicted Label</span>
              <span className="mgr-mini-stat-value">
                {result.predicted_label}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Risk Category</span>
              <span className="mgr-mini-stat-value">
                {result.risk_category}
              </span>
            </div>
            <div className="mgr-mini-stat">
              <span className="mgr-mini-stat-label">Thresholds</span>
              <span className="mgr-mini-stat-value" style={{ fontSize: '0.9rem' }}>
                {formatDecimal(result.risk_thresholds.low_upper_bound, 2)} /{' '}
                {formatDecimal(result.risk_thresholds.high_lower_bound, 2)}
              </span>
            </div>
          </div>

          <div className="mgr-notice-banner" style={{ marginTop: '14px' }}>
            <span>
              <strong>Decision-Support Notice:</strong> Risk thresholds status:{' '}
              {result.risk_thresholds.status}. Final retention decisions remain
              with authorized human staff.
            </span>
            <div className="upload-actions-row">
              <Link to="/employee/results" className="mgr-btn admin-btn-sm">
                Open Results View
              </Link>
              {result.explanation && (
                <Link
                  to="/employee/explanations"
                  className="mgr-btn admin-btn-sm"
                >
                  Open SHAP View
                </Link>
              )}
            </div>
          </div>

          {result.explanation && (
            <div style={{ marginTop: '20px' }}>
              <ShapExplanationPanel explanation={result.explanation} />
            </div>
          )}

          {result.explanation && (
            <div style={{ marginTop: '20px' }}>
              <AiInsightPanel
                title="Plain-English AI Explanation (Local Ollama)"
                description="Generates an informational summary of the ML result and SHAP factors without sending customer identifiers."
                buttonLabel="Explain with Local AI"
                onGenerate={() =>
                  explainPredictionWithAi({
                    predicted_label: result.predicted_label,
                    churn_probability: result.churn_probability,
                    risk_category: result.risk_category,
                    factors: result.explanation!.factors.map((f) => ({
                      feature: f.feature,
                      value: f.value,
                      shap_value: f.shap_value,
                      direction: f.direction,
                    })),
                  })
                }
              />
            </div>
          )}
        </section>
      )}
    </div>
  )
}

export default SinglePredictionPage
