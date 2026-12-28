import type { ReactNode } from 'react'
import { CircleAlert } from 'lucide-react'

export function Status({ value }: { value: string }) {

  const colour =
    value === 'available' || value === 'pass'
      ? 'green'
      : value === 'unavailable' || value === 'fail'
        ? 'red'
        : 'amber'

  return (
    <span className={`status ${colour}`}>
      {value}
    </span>
  )
}


export function ErrorMessage({
  error,
}: {
  error: string
}) {
  return (
    <div className="error" role="alert">
      <CircleAlert size={18} />
      {error}
    </div>
  )
}


export function Empty({ children }: {
  children: ReactNode
}) {
  return <div className="empty">{children}</div>
}


export function Metric({
  label,
  value,
  icon,
}: {
  label: string
  value: number
  icon: ReactNode
}) {
  return (
    <article className="metric">
      <div className="metric-icon">{icon}</div>
      <div className="metric-label">{label}</div>
      <strong>
        {value >= 100 ? '100+' : value}
      </strong>
    </article>
  )
}


