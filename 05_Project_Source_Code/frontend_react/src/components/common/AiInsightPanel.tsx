import { useState } from 'react'
import { isApiError } from '../../services/index.ts'
import type { AiTextResponse } from '../../types/index.ts'
import './ShapExplanationPanel.css'

interface AiInsightPanelProps {
  title: string
  description: string
  buttonLabel: string
  onGenerate: () => Promise<AiTextResponse>
}

function getSafeAiError(error: unknown): string {
  if (isApiError(error)) {
    if (error.isTimeout) {
      return 'Local Ollama generation timed out. The ML prediction above remains valid and unchanged.'
    }
    if (error.isNetworkError) {
      return 'Unable to reach the backend API service for AI assistance.'
    }
    if (error.status === 503) {
      return error.message
    }
    if (error.status === 504) {
      return error.message
    }
    if (error.status === 403) {
      return 'You do not have permission to request this AI summary.'
    }
    return error.message
  }
  return 'Local AI assistance is currently unavailable. ML predictions remain valid.'
}

export function AiInsightPanel({
  title,
  description,
  buttonLabel,
  onGenerate,
}: AiInsightPanelProps) {
  const [isLoading, setIsLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<AiTextResponse | null>(null)

  const handleClick = async () => {
    if (isLoading) {
      return
    }
    setIsLoading(true)
    setError(null)
    try {
      const response = await onGenerate()
      setResult(response)
    } catch (err: unknown) {
      setError(getSafeAiError(err))
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <section className="ai-panel" aria-label={title}>
      <div className="ai-panel-header">
        <div>
          <h3 className="ai-panel-title">{title}</h3>
          <p className="mgr-panel-note" style={{ marginTop: '4px' }}>
            {description}
          </p>
        </div>
        <div className="upload-actions-row">
          <span className="ai-badge">AI-Generated · Informational Only</span>
          <button
            type="button"
            className="mgr-btn"
            onClick={() => void handleClick()}
            disabled={isLoading}
          >
            {isLoading ? 'Generating...' : result ? 'Regenerate' : buttonLabel}
          </button>
        </div>
      </div>

      {error && (
        <div className="ai-error" role="alert">
          {error}
        </div>
      )}

      {result && (
        <>
          <p className="ai-content">{result.content}</p>
          <div className="ai-meta">
            Model: <strong>{result.model_used}</strong>
            {result.fallback_used ? ' (fallback model used)' : ''} ·{' '}
            {result.disclaimer}
          </div>
        </>
      )}
    </section>
  )
}
