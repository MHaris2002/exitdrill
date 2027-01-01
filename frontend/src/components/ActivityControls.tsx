import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  ShieldAlert,
} from 'lucide-react'

import type { AuditOutcome } from '../api'
import { activityRange } from '../domain/activity'

export function ActivityOutcome({
  outcome,
}: {
  outcome: AuditOutcome
}) {
  const labels = {
    success: 'Success',
    denied: 'Denied',
    failed: 'Failed',
  }

  const Icon = outcome === 'success'
    ? CheckCircle2
    : outcome === 'denied'
      ? ShieldAlert
      : CircleAlert

  return (
    <span className={`activity-status ${outcome}`}>
      <Icon size={14} />
      {labels[outcome]}
    </span>
  )
}

export function ActivityStat({
  label,
  value,
}: {
  label: string
  value: number
}) {
  return (
    <div className="activity-stat">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )
}

export function ActivityPagination({
  total,
  offset,
  limit,
  count,
  onChange,
}: {
  total: number
  offset: number
  limit: number
  count: number
  onChange: (offset: number) => void
}) {
  return (
    <div className="activity-pagination">
      <span>
        {activityRange(total, offset, count)}
      </span>

      <div className="activity-pagination-actions">
        <button
          type="button"
          className="button secondary"
          disabled={offset === 0}
          onClick={() =>
            onChange(Math.max(0, offset - limit))
          }
        >
          <ChevronLeft size={16} />
          Previous
        </button>

        <button
          type="button"
          className="button secondary"
          disabled={offset + limit >= total}
          onClick={() => onChange(offset + limit)}
        >
          Next
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  )
}

export function ActivityDetails({
  fields,
}: {
  fields: Array<[string, string | number | null]>
}) {
  return (
    <details className="activity-details">
      <summary>Details</summary>

      <dl>
        {fields.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value ?? 'Not recorded'}</dd>
          </div>
        ))}
      </dl>
    </details>
  )
}
