/**
 * Phase 4: the append-only audit trail. Read-only by construction -- there
 * is no edit or delete path anywhere in the API for these rows.
 *
 * Used two ways: embedded on a bid's detail page (bidId supplied, no
 * filters shown) and as the full page at /audit (global, filterable by
 * action and bid). The seeded viewer account is explicitly an "Internal
 * Audit" persona, so this reads for every role -- no canDecide gate here.
 */
import { useQuery } from '@tanstack/react-query'
import { History } from 'lucide-react'
import { useState } from 'react'
import { describeError } from '../api/client'
import { auditApi } from '../api/audit'
import { EmptyState, ErrorState, TableSkeleton } from './States'

const ACTION_OPTIONS = [
  'login',
  'tender_created',
  'tender_requirement_edited',
  'tender_locked',
  'bid_created',
  'document_uploaded',
  'document_reclassified',
  'stage_advanced',
  'portal_verified',
  'rules_evaluated',
  'score_computed',
  'recommendation_generated',
  'check_overridden',
  'clarification_drafted',
  'clarification_sent',
  'clarification_responded',
  'clarification_closed',
  'decision_recorded',
  'report_generated',
]

function actionLabel(action) {
  return action.replace(/_/g, ' ')
}

function EventRow({ event, showBid }) {
  return (
    <tr>
      <td className="whitespace-nowrap tabular text-xs text-gov-grey">
        {new Date(event.occurred_at).toLocaleString('en-IN')}
      </td>
      <td className="text-sm font-semibold capitalize text-gov-navy">{actionLabel(event.action)}</td>
      <td className="text-xs text-gov-grey">
        {event.actor_email ?? 'system'}
        {event.actor_role && <span className="ml-1 lowercase">({event.actor_role})</span>}
      </td>
      {showBid && <td className="text-xs text-gov-grey">{event.bid_id ?? '—'}</td>}
      <td className="text-sm text-gov-ink">{event.summary ?? '—'}</td>
    </tr>
  )
}

export default function AuditTrail({ bidId, showFilters = false, pageSize = 50 }) {
  const [action, setAction] = useState('')
  const [offset, setOffset] = useState(0)

  const query = useQuery({
    queryKey: bidId ? ['audit', 'bid', bidId, offset] : ['audit', 'global', action, offset],
    queryFn: () =>
      bidId
        ? auditApi.forBid(bidId, { limit: pageSize, offset })
        : auditApi.global({ action, limit: pageSize, offset }),
  })

  const events = query.data ?? []
  const showBidColumn = !bidId

  return (
    <section className="panel mb-6">
      <div className="panel-header">
        <h2 className="panel-title">
          <History size={18} className="mr-2 inline align-text-bottom" aria-hidden="true" />
          {bidId ? 'Audit trail' : 'Audit log'}
        </h2>
        {showFilters && (
          <select
            className="field-input w-56"
            value={action}
            onChange={(e) => {
              setOffset(0)
              setAction(e.target.value)
            }}
            aria-label="Filter by action"
          >
            <option value="">All actions</option>
            {ACTION_OPTIONS.map((a) => (
              <option key={a} value={a}>
                {actionLabel(a)}
              </option>
            ))}
          </select>
        )}
      </div>

      <div className="p-4">
        {query.isLoading && <TableSkeleton rows={5} cols={showBidColumn ? 5 : 4} />}
        {query.isError && (
          <ErrorState title="Could not load the audit trail" message={describeError(query.error)} onRetry={() => query.refetch()} />
        )}

        {query.data && events.length === 0 && (
          <EmptyState
            title="No events recorded"
            description={
              action ? 'No events of this type were found. Try a different filter.' : 'Nothing has happened here yet.'
            }
          />
        )}

        {events.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <table className="table-gov">
                <caption className="sr-only">Audit trail</caption>
                <thead>
                  <tr>
                    <th scope="col">When</th>
                    <th scope="col">Action</th>
                    <th scope="col">Actor</th>
                    {showBidColumn && <th scope="col">Bid</th>}
                    <th scope="col">Summary</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((e) => (
                    <EventRow key={e.id} event={e} showBid={showBidColumn} />
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex items-center justify-between text-xs text-gov-grey">
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setOffset((o) => Math.max(0, o - pageSize))}
                disabled={offset === 0}
              >
                Newer
              </button>
              <span>Showing from #{offset + 1}</span>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setOffset((o) => o + pageSize)}
                disabled={events.length < pageSize}
              >
                Older
              </button>
            </div>
          </>
        )}
      </div>
    </section>
  )
}
