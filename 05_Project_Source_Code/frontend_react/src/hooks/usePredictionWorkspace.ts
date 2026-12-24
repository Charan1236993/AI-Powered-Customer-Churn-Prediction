import { useContext } from 'react'
import {
  PredictionWorkspaceContext,
  type PredictionWorkspaceContextValue,
} from '../context/PredictionWorkspaceContext.tsx'

export function usePredictionWorkspace(): PredictionWorkspaceContextValue {
  const context = useContext(PredictionWorkspaceContext)
  if (context === null) {
    throw new Error(
      'usePredictionWorkspace must be used within a PredictionWorkspaceProvider.',
    )
  }
  return context
}
