/**
 * Phase 4: bidder clarification requests, one per flagged rule result.
 *
 * Draft -> (edit while draft) -> send -> record the bidder's response ->
 * close. The initial draft text comes from the AI (or the deterministic
 * template when no ANTHROPIC_API_KEY is configured -- see
 * services/llm/client.py) but an officer can edit it freely before sending;
 * nothing goes to a bidder without a human choosing to send it.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Loader2, Mail, MessageSquarePlus, Send } from 'lucide-react'
import { useState } from 'react'
import { describeError } from '../api/client'
import { clarificationsApi } from '../api/clarifications'
import { EmptyState, ErrorState, Skeleton } from './States'

const STATUS_STYLES = {
  draft: 'border-gov-grey text-gov-grey',
  sent: 'border-gov-amber text-gov-amber',
  responded: 'border-gov-blue text-gov-blue',
  closed: 'border-gov-green text-gov-green',
}

function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ${
        STATUS_STYLES[status] ?? STATUS_STYLES.draft
      }`}
    >
      {status}
    </span>
  )
}

function ClarificationCard({ bidId, clarification, canDecide }) {
  const queryClient = useQueryClient()
  const [subject, setSubject] = useState(clarification.subject)
  const [body, setBody] = useState(clarification.body)
  const [responseText, setResponseText] = useState('')

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['clarifications', bidId] })

  const save = useMutation({
    mutationFn: () => clarificationsApi.edit(bidId, clarification.id, { subject, body }),
    onSuccess: invalidate,
  })
  const send = useMutation({
    mutationFn: () => clarificationsApi.send(bidId, clarification.id),
    onSuccess: invalidate,
  })
  const respond = useMutation({
    mutationFn: () => clarificationsApi.respond(bidId, clarification.id, responseText),
    onSuccess: () => {
      setResponseText('')
      invalidate()
    },
  })
  const close = useMutation({
    mutationFn: () => clarificationsApi.close(bidId, clarification.id),
    onSuccess: invalidate,
  })

  const isDraft = clarification.status === 'draft'
  const isSent = clarification.status === 'sent'
  const isResponded = clarification.status === 'responded'
  const anyError = save.error || send.error || respond.error || close.error

  return (
    <div className="border border-gov-line bg-white p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <StatusBadge status={clarification.status} />
        {clarification.sent_at && (
          <span className="text-[11px] text-gov-grey">
            Sent {new Date(clarification.sent_at).toLocaleString('en-IN')}
            {clarification.due_by && ` · due ${new Date(clarification.due_by).toLocaleDateString('en-IN')}`}
          </span>
        )}
      </div>

      {isDraft && canDecide ? (
        <>
          <input
            className="field-input mb-2 w-full font-semibold"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            aria-label="Clarification subject"
          />
          <textarea
            className="field-input mb-2 w-full"
            rows={4}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            aria-label="Clarification body"
          />
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => save.mutate()}
              disabled={save.isPending}
            >
              {save.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : null}
              Save draft
            </button>
            <button type="button" className="btn-primary" onClick={() => send.mutate()} disabled={send.isPending}>
              {send.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <Send size={16} aria-hidden="true" />}
              {send.isPending ? 'Sending…' : 'Send to bidder'}
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="mb-1 text-sm font-semibold text-gov-navy">{clarification.subject}</p>
          <p className="whitespace-pre-wrap text-sm text-gov-ink">{clarification.body}</p>
        </>
      )}

      {clarification.response_text && (
        <div className="mt-3 border-t border-gov-line pt-3">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gov-grey">Bidder&apos;s response</p>
          <p className="whitespace-pre-wrap text-sm text-gov-ink">{clarification.response_text}</p>
          {clarification.responded_at && (
            <p className="mt-1 text-[11px] text-gov-grey">
              {new Date(clarification.responded_at).toLocaleString('en-IN')}
            </p>
          )}
        </div>
      )}

      {isSent && canDecide && (
        <div className="mt-3 border-t border-gov-line pt-3">
          <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-gov-grey">
            Record the bidder&apos;s response
          </label>
          <textarea
            className="field-input mb-2 w-full"
            rows={2}
            value={responseText}
            onChange={(e) => setResponseText(e.target.value)}
            placeholder="Paste or summarise what the bidder submitted in response."
          />
          <button
            type="button"
            className="btn-secondary"
            onClick={() => respond.mutate()}
            disabled={!responseText.trim() || respond.isPending}
          >
            {respond.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : null}
            Record response
          </button>
        </div>
      )}

      {isResponded && canDecide && (
        <div className="mt-3">
          <button type="button" className="btn-secondary" onClick={() => close.mutate()} disabled={close.isPending}>
            {close.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : null}
            Close
          </button>
        </div>
      )}

      {anyError && (
        <p role="alert" className="mt-2 text-xs text-gov-red">
          {describeError(anyError)}
        </p>
      )}
    </div>
  )
}

export default function ClarificationsPanel({ bidId, canDecide, ruleResults }) {
  const queryClient = useQueryClient()
  const [selectedRuleResultId, setSelectedRuleResultId] = useState('')

  const list = useQuery({
    queryKey: ['clarifications', bidId],
    queryFn: () => clarificationsApi.list(bidId),
  })

  const draft = useMutation({
    mutationFn: () => clarificationsApi.draft(bidId, selectedRuleResultId),
    onSuccess: () => {
      setSelectedRuleResultId('')
      queryClient.invalidateQueries({ queryKey: ['clarifications', bidId] })
    },
  })

  // Flagged rule results are the ones worth drafting a clarification against.
  const draftable = (ruleResults ?? []).filter((r) =>
    ['FAIL', 'WARN', 'NEEDS_HUMAN_REVIEW'].includes(r.effective_outcome),
  )

  return (
    <section className="panel mb-6">
      <div className="panel-header">
        <h2 className="panel-title">
          <Mail size={18} className="mr-2 inline align-text-bottom" aria-hidden="true" />
          Clarification requests
        </h2>
      </div>

      <div className="p-4">
        {canDecide && draftable.length > 0 && (
          <div className="mb-4 flex flex-wrap items-center gap-2 border-b border-gov-line pb-4">
            <select
              className="field-input flex-1"
              value={selectedRuleResultId}
              onChange={(e) => setSelectedRuleResultId(e.target.value)}
              aria-label="Rule result to request clarification on"
            >
              <option value="">Select a flagged check…</option>
              {draftable.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.label} ({r.effective_outcome})
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn-primary"
              onClick={() => draft.mutate()}
              disabled={!selectedRuleResultId || draft.isPending}
            >
              {draft.isPending ? (
                <Loader2 size={16} className="animate-spin" aria-hidden="true" />
              ) : (
                <MessageSquarePlus size={16} aria-hidden="true" />
              )}
              {draft.isPending ? 'Drafting…' : 'Draft clarification'}
            </button>
          </div>
        )}
        {draft.isError && (
          <p role="alert" className="mb-3 text-sm text-gov-red">
            {describeError(draft.error)}
          </p>
        )}

        {list.isLoading && <Skeleton className="h-24 w-full" />}
        {list.isError && (
          <ErrorState title="Could not load clarification requests" message={describeError(list.error)} onRetry={() => list.refetch()} />
        )}

        {list.data && list.data.length === 0 && (
          <EmptyState
            title="No clarification requests yet"
            description={
              canDecide
                ? 'Draft one against a failed or flagged check once compliance has been evaluated.'
                : 'An officer has not drafted any clarification requests for this bid.'
            }
          />
        )}

        {list.data && list.data.length > 0 && (
          <div className="space-y-3">
            {list.data.map((c) => (
              <ClarificationCard key={c.id} bidId={bidId} clarification={c} canDecide={canDecide} />
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
