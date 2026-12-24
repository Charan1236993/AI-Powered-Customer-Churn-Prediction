/**
 * In-memory workspace state connecting Employee Upload, Single Prediction,
 * Batch Prediction, Prediction Results, and SHAP Explanations.
 *
 * Security note:
 * - Strictly in memory (never persisted to localStorage or sessionStorage).
 * - Cleared automatically when the authenticated shell unmounts (e.g., on logout).
 */

import {
  createContext,
  useCallback,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import type {
  BatchPredictionResponse,
  PredictedLabel,
  RiskCategory,
  ShapExplanation,
  SinglePredictionResponse,
} from '../types/index.ts'

export interface SelectedExplanationTarget {
  customer_reference: string
  predicted_label: PredictedLabel
  churn_probability: number
  risk_category: RiskCategory
  model_version: string
  prediction_date: string
  explanation: ShapExplanation
}

export interface PredictionWorkspaceContextValue {
  lastUploadId: number | null
  lastSingleResult: SinglePredictionResponse | null
  lastBatchResult: BatchPredictionResponse | null
  selectedExplanation: SelectedExplanationTarget | null
  setLastUploadId: (uploadId: number | null) => void
  setLastSingleResult: (result: SinglePredictionResponse | null) => void
  setLastBatchResult: (result: BatchPredictionResponse | null) => void
  setSelectedExplanation: (target: SelectedExplanationTarget | null) => void
  clearWorkspace: () => void
}

export const PredictionWorkspaceContext =
  createContext<PredictionWorkspaceContextValue | null>(null)

export function PredictionWorkspaceProvider({
  children,
}: {
  children: ReactNode
}) {
  const [lastUploadId, setLastUploadId] = useState<number | null>(null)
  const [lastSingleResult, setLastSingleResult] =
    useState<SinglePredictionResponse | null>(null)
  const [lastBatchResult, setLastBatchResult] =
    useState<BatchPredictionResponse | null>(null)
  const [selectedExplanation, setSelectedExplanation] =
    useState<SelectedExplanationTarget | null>(null)

  const clearWorkspace = useCallback(() => {
    setLastUploadId(null)
    setLastSingleResult(null)
    setLastBatchResult(null)
    setSelectedExplanation(null)
  }, [])

  const value = useMemo<PredictionWorkspaceContextValue>(
    () => ({
      lastUploadId,
      lastSingleResult,
      lastBatchResult,
      selectedExplanation,
      setLastUploadId,
      setLastSingleResult,
      setLastBatchResult,
      setSelectedExplanation,
      clearWorkspace,
    }),
    [
      lastUploadId,
      lastSingleResult,
      lastBatchResult,
      selectedExplanation,
      clearWorkspace,
    ],
  )

  return (
    <PredictionWorkspaceContext.Provider value={value}>
      {children}
    </PredictionWorkspaceContext.Provider>
  )
}
