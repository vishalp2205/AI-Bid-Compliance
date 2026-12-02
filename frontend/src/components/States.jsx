/**
 * Loading, empty and error states.
 *
 * Every screen in the application uses these three, so a user never sees a
 * blank rectangle: a skeleton says "working", an empty state says what to do
 * next, and an error state says what failed and how to retry.
 */
import { AlertCircle, Inbox, RefreshCw } from 'lucide-react'

export function Skeleton({ className = '' }) {
  return <div className={`animate-pulse rounded bg-gov-bg-alt ${className}`} aria-hidden="true" />
}

export function TableSkeleton({ rows = 5, cols = 4 }) {
  return (
    <div role="status" aria-live="polite" aria-label="Loading data">
      <span className="sr-only">Loading…</span>
      <div className="space-y-2 p-4">
        {Array.from({ length: rows }).map((_, r) => (
          <div key={r} className="flex gap-2">
            {Array.from({ length: cols }).map((__, c) => (
              <Skeleton key={c} className="h-6 flex-1" />
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

export function PageSkeleton({ label = 'Loading' }) {
  return (
    <div className="container-gov py-16" role="status" aria-live="polite">
      <Skeleton className="mb-4 h-8 w-72" />
      <Skeleton className="mb-2 h-4 w-full max-w-xl" />
      <Skeleton className="h-4 w-full max-w-md" />
      <span className="sr-only">{label}…</span>
    </div>
  )
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="flex flex-col items-center gap-3 border border-dashed border-gov-line bg-gov-bg-alt px-6 py-12 text-center">
      <Inbox size={32} className="text-gov-grey" aria-hidden="true" />
      <h3 className="text-base font-semibold text-gov-navy">{title}</h3>
      {description && <p className="max-w-md text-sm text-gov-grey">{description}</p>}
      {action}
    </div>
  )
}

export function ErrorState({ title = 'Could not load this', message, onRetry }) {
  return (
    <div role="alert" className="panel border-l-4 border-l-gov-red p-5">
      <div className="mb-2 flex items-center gap-2">
        <AlertCircle size={18} className="text-gov-red" aria-hidden="true" />
        <h3 className="text-base font-semibold text-gov-navy">{title}</h3>
      </div>
      {message && <p className="mb-3 text-sm text-gov-ink">{message}</p>}
      {onRetry && (
        <button type="button" className="btn-secondary" onClick={onRetry}>
          <RefreshCw size={16} aria-hidden="true" />
          Try again
        </button>
      )}
    </div>
  )
}
