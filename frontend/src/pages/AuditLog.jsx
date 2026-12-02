/**
 * Phase 4: the global, filterable audit log at /audit.
 *
 * Open to every authenticated role, including viewer -- the seeded viewer
 * account is explicitly an "Internal Audit" persona (seeds/seed_data.py).
 */
import AuditTrail from '../components/AuditTrail'

export default function AuditLog() {
  return (
    <div className="container-gov py-8">
      <h1 className="mb-1 text-2xl font-semibold text-gov-navy">Audit log</h1>
      <p className="mb-6 text-sm text-gov-grey">
        Every verification, evaluation, override, decision and clarification event across all bids, in one
        immutable, append-only log.
      </p>
      <AuditTrail showFilters />
    </div>
  )
}
