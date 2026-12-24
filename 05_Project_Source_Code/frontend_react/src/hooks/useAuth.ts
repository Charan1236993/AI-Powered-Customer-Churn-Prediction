/**
 * Typed hook for consuming AuthContext.
 * Throws a clear developer error if called outside AuthProvider.
 */

import { useContext } from 'react'
import { AuthContext, type AuthContextValue } from '../context/AuthContext.tsx'

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (context === null) {
    throw new Error('useAuth must be used within an AuthProvider.')
  }
  return context
}
