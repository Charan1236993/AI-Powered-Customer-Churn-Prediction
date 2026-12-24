/**
 * Pure display formatting helpers for dashboard KPIs and model evaluation metrics.
 */

export function formatInteger(value: number): string {
  if (!Number.isFinite(value)) {
    return '—'
  }
  return value.toLocaleString('en-US')
}

export function formatPercentFromRatio(ratio: number, decimals = 2): string {
  if (!Number.isFinite(ratio)) {
    return '—'
  }
  return `${(ratio * 100).toFixed(decimals)}%`
}

export function formatPercentage(percentage: number, decimals = 2): string {
  if (!Number.isFinite(percentage)) {
    return '—'
  }
  return `${percentage.toFixed(decimals)}%`
}

export function formatDecimal(value: number, decimals = 4): string {
  if (!Number.isFinite(value)) {
    return '—'
  }
  return value.toFixed(decimals)
}

export function formatDateTime(value: string): string {
  if (!value) {
    return '—'
  }
  const normalized = value.includes('T') ? value : value.replace(' ', 'T')
  const parsed = new Date(normalized)
  if (Number.isNaN(parsed.getTime())) {
    return value
  }
  return parsed.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatDateLabel(value: string): string {
  if (!value) {
    return '—'
  }
  const parsed = new Date(`${value}T00:00:00`)
  if (Number.isNaN(parsed.getTime())) {
    return value
  }
  return parsed.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
  })
}

export function clampPercentage(value: number): number {
  if (!Number.isFinite(value)) {
    return 0
  }
  return Math.max(0, Math.min(100, value))
}
