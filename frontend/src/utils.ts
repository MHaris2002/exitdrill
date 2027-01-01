import type { StatusCounts } from './api'

export function message(error: unknown) {
  return error instanceof Error
    ? error.message
    : 'An unexpected error occurred'
}


export function formatDate(value: string) {
  const date = new Date(value)

  return Number.isNaN(date.getTime())
    ? 'Unknown'
    : date.toLocaleString('en-GB', {
        dateStyle: 'medium',
        timeStyle: 'short',
      })
}


export function availability(counts: StatusCounts) {
  return counts.total
    ? `${Math.round(
        counts.available / counts.total * 100
      )}%`
    : 'N/A'
}


