/**
 * Phase 4: the officer's final decision on a bid.
 *
 * A qualify / disqualify / seek-clarification call with a mandatory written
 * reason is the one action in this platform that actually changes a bid's
 * outcome -- CompliancePanel's AI recommendation above is only ever a
 * suggestion. Requires a computed score (the API 409s otherwise), so the
 * form stays disabled until compliance has been evaluated.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ClipboardCheck, Loader2, MessageCircleQuestion, XCircle } from 'lucide-react'
import { useState } from 'react'
import { describeError } from '../api/client'
import { decisionsApi } from '../api/decisions'

const DECISION_OPTIONS = [
  { value: 'qualify', label: 'Qualify', icon: CheckCircle2, cls: 'border-gov-green text-gov-green' },
  { value: 'disqualify', label: 'Disqualify', icon: XCircle, cls: 'border-gov-red text-gov-red' },
  {
    value: 'seek_clarification',
    label: 'Seek clarification',
    icon: MessageCircleQuestion,
    cls: 'border-gov-amber text-gov-amber',
  },
]

const DECISION_LABELS = Object.fromEntries(DECISION_OPTIONS.map((o) => [o.value, o.label]))

export default function DecisionPanel({ bidId, canDecide, hasScore }) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [decision, setDecision] = useState('qualify')
  const [reason, setReason] = useState('')

  const query = useQuery({
    queryKey: ['decision', bidId],
    queryFn: () => decisionsApi.get(bidId),
  })

  const record = useMutation({
    mutationFn: () => decisionsApi.record(bidId, decision, reason),
    onSuccess: () => {
      setEditing(false)
      setReason('')
      queryClient.invalidateQueries({ queryKey: ['decision', bidId] })
      queryClient.invalidateQueries({ queryKey: ['bid', bidId] })
      queryClient.invalidateQueries({ queryKey: ['compliance', bidId] })
    },
  })

  const recorded = query.data?.decision

  return (
    <section className="panel mb-6">
      <div className="panel-header">
        <h2 className="panel-title">
          <ClipboardCheck size={18} className="mr-2 inline align-text-bottom" aria-hidden="true" />
          Officer decision
        </h2>
      </div>

      <div className="p-4">
        {query.isLoading && <p className="text-sm text-gov-grey">Loading…</p>}
        {query.isError && <p className="text-sm text-gov-red">{describeError(query.error)}</p>}

        {recorded && !editing && (
          <div className="mb-4 border border-gov-line bg-gov-bg-alt p-3">
            <p className="text-sm font-semibold text-gov-navy">
              Decision recorded: {DECISION_LABELS[recorded] ?? recorded}
            </p>
            {query.data.decision_reason && <p className="mt-1 text-sm text-gov-ink">{query.data.decision_reason}</p>}
            {query.data.decided_at && (
              <p className="mt-1 text-xs text-gov-grey">{new Date(query.data.decided_at).toLocaleString('en-IN')}</p>
            )}
            {canDecide && (
              <button type="button" className="btn-secondary mt-3" onClick={() => setEditing(true)}>
                Change decision
              </button>
            )}
          </div>
        )}

        {!recorded && !canDecide && (
          <p className="text-sm text-gov-grey">No decision has been recorded for this bid yet.</p>
        )}

        {canDecide && (!recorded || editing) && (
          <div>
            {!hasScore && (
              <p className="mb-3 text-sm text-gov-amber">
                Evaluate compliance first -- a decision needs a computed score to record against.
              </p>
            )}
            <fieldset className="mb-3 flex flex-wrap gap-3" disabled={!hasScore}>
              <legend className="sr-only">Decision</legend>
              {DECISION_OPTIONS.map((opt) => {
                const Icon = opt.icon
                return (
                  <label
                    key={opt.value}
                    className={`flex cursor-pointer items-center gap-1.5 rounded border px-3 py-1.5 text-sm font-semibold ${
                      decision === opt.value ? `${opt.cls} bg-white` : 'border-gov-line text-gov-grey'
                    }`}
                  >
                    <input
                      type="radio"
                      name="decision"
                      value={opt.value}
                      checked={decision === opt.value}
                      onChange={() => setDecision(opt.value)}
                      className="sr-only"
                    />
                    <Icon size={15} aria-hidden="true" />
                    {opt.label}
                  </label>
                )
              })}
            </fieldset>

            <label
              htmlFor="decision-reason"
              className="mb-1 block text-xs font-semibold uppercase tracking-wide text-gov-grey"
            >
              Reason
            </label>
            <textarea
              id="decision-reason"
              className="field-input mb-3 w-full"
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              disabled={!hasScore}
              placeholder="Record why this bid is being qualified, disqualified, or sent back for clarification."
            />

            {record.isError && (
              <p role="alert" className="mb-3 text-sm text-gov-red">
                {describeError(record.error)}
              </p>
            )}

            <div className="flex items-center gap-2">
              <button
                type="button"
                className="btn-primary"
                disabled={!hasScore || !reason.trim() || record.isPending}
                onClick={() => record.mutate()}
              >
                {record.isPending ? (
                  <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                ) : (
                  <ClipboardCheck size={16} aria-hidden="true" />
                )}
                {record.isPending ? 'Recording…' : 'Record decision'}
              </button>
              {editing && (
                <button type="button" className="btn-secondary" onClick={() => setEditing(false)}>
                  Cancel
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
