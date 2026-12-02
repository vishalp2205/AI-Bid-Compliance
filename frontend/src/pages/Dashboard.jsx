/**
 * Officer dashboard.
 *
 * Phase 1 rendered the shell with live API health so the wiring was
 * provably working end to end, and left the tiles and the bid queue saying
 * "Available in Phase 4" rather than showing invented numbers. Now that
 * Phase 4's decisions/scoring/audit data all exist for real, this page
 * reads GET /dashboard/summary and shows the real thing.
 */
import { useQuery } from '@tanstack/react-query'
import { Activity, CheckCircle2, Clock, ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api, describeError, endpoints } from '../api/client'
import { dashboardApi } from '../api/dashboard'
import { useAuth } from '../auth/AuthContext'
import { EmptyState, ErrorState, Skeleton, TableSkeleton } from '../components/States'
import { RiskChip, SimulatedDataChip } from '../components/StatusChip'

function Tile({ icon: Icon, label, value, note }) {
  return (
    <div className="panel p-4">
      <div className="mb-1 flex items-center gap-2 text-gov-grey">
        <Icon size={16} aria-hidden="true" />
        <span className="text-xs font-semibold uppercase tracking-wide">{label}</span>
      </div>
      <p className="tabular text-2xl font-semibold text-gov-navy">{value}</p>
      {note && <p className="mt-1 text-xs text-gov-grey">{note}</p>}
    </div>
  )
}

export default function Dashboard() {
  const { user } = useAuth()

  const health = useQuery({
    queryKey: ['health'],
    queryFn: async () => (await api.get(endpoints.health)).data,
    refetchInterval: 60000,
  })

  const summary = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: dashboardApi.summary,
    refetchInterval: 60000,
  })

  const queue = summary.data?.bids_awaiting_review ?? []

  return (
    <div className="container-gov py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-gov-navy">Verification dashboard</h1>
          <p className="text-sm text-gov-grey">
            Signed in as {user.full_name} · {user.designation}
          </p>
        </div>
        {health.data?.portal_mode === 'mock' && <SimulatedDataChip />}
      </div>

      {summary.isError && (
        <p role="alert" className="mb-4 text-sm text-gov-red">
          {describeError(summary.error)}
        </p>
      )}

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Tile
          icon={Clock}
          label="Awaiting verification"
          value={summary.isLoading ? '…' : summary.data?.awaiting_verification ?? '—'}
          note="Bids with no portal check run yet"
        />
        <Tile
          icon={ShieldAlert}
          label="High-risk bids"
          value={summary.isLoading ? '…' : summary.data?.high_risk_bids ?? '—'}
          note="Scored HIGH or CRITICAL risk"
        />
        <Tile
          icon={CheckCircle2}
          label="Checks automated today"
          value={summary.isLoading ? '…' : summary.data?.checks_automated_today ?? '—'}
          note="Portal + rule checks run today"
        />
        <Tile
          icon={Activity}
          label="Average compliance score"
          value={
            summary.isLoading
              ? '…'
              : summary.data?.average_compliance_score != null
                ? summary.data.average_compliance_score.toFixed(1)
                : '—'
          }
          note="Across every evaluated bid"
        />
      </div>

      <section className="panel mb-6">
        <div className="panel-header">
          <h2 className="panel-title">System status</h2>
        </div>
        <div className="p-4">
          {health.isLoading && <Skeleton className="h-20 w-full" />}
          {health.isError && (
            <ErrorState
              title="Cannot reach the API"
              message={describeError(health.error)}
              onRetry={() => health.refetch()}
            />
          )}
          {health.data && (
            <table className="table-gov">
              <caption className="sr-only">Backend service status</caption>
              <tbody>
                <tr><th scope="row">Service</th><td>{health.data.app}</td></tr>
                <tr><th scope="row">Version</th><td className="tabular">{health.data.version}</td></tr>
                <tr><th scope="row">Environment</th><td>{health.data.environment}</td></tr>
                <tr>
                  <th scope="row">Portal mode</th>
                  <td>
                    {health.data.portal_mode}
                    {health.data.portal_mode === 'mock' && (
                      <p className="mt-1 text-xs text-gov-grey">{health.data.portal_data_notice}</p>
                    )}
                  </td>
                </tr>
              </tbody>
            </table>
          )}
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Bids awaiting your review</h2>
          {queue.length > 0 && <span className="text-xs text-gov-grey">{queue.length} pending, riskiest first</span>}
        </div>
        <div className="p-4">
          {summary.isLoading && <TableSkeleton rows={4} cols={4} />}
          {summary.isError && (
            <ErrorState
              title="Could not load the review queue"
              message={describeError(summary.error)}
              onRetry={() => summary.refetch()}
            />
          )}
          {summary.data && queue.length === 0 && (
            <EmptyState
              title="Nothing waiting on you right now"
              description="Bids show up here once compliance has been evaluated and a decision is still outstanding."
            />
          )}
          {queue.length > 0 && (
            <div className="overflow-x-auto">
              <table className="table-gov">
                <caption className="sr-only">Bids awaiting review</caption>
                <thead>
                  <tr>
                    <th scope="col">Bid</th>
                    <th scope="col">Tender</th>
                    <th scope="col">Bidder</th>
                    <th scope="col">Risk</th>
                    <th scope="col">Score</th>
                  </tr>
                </thead>
                <tbody>
                  {queue.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <Link to={`/bids/${item.id}`} className="font-semibold text-gov-blue hover:underline">
                          {item.bid_reference}
                        </Link>
                      </td>
                      <td className="text-xs text-gov-grey">
                        {item.tender_reference_no} · {item.tender_title}
                      </td>
                      <td>{item.bidder_legal_name}</td>
                      <td>{item.risk_level ? <RiskChip level={item.risk_level} /> : '—'}</td>
                      <td className="tabular">{item.overall_score != null ? item.overall_score.toFixed(1) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
