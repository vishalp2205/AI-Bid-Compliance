/**
 * Phase 3: the Compliance Dashboard panel on the bid detail page.
 *
 * Shows the deterministic compliance score and risk level, every rule
 * result with its evidence, and the AI-generated recommendation -- always
 * clearly labelled as a suggestion, never as the decision. The officer's
 * actual qualify/disqualify call is recorded in DecisionPanel (Phase 4).
 *
 * Phase 4 adds one write path here: an officer can override a single rule
 * result's outcome (with a mandatory reason) and the bid is re-scored
 * immediately -- RuleRow's override_outcome / effective_outcome badges and
 * the inline override form below are that feature.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle, ChevronDown, ChevronUp, Gauge, Loader2, PenLine, Sparkles, Undo2,
} from 'lucide-react'
import { useState } from 'react'
import { describeError } from '../api/client'
import { complianceApi } from '../api/compliance'
import { decisionsApi } from '../api/decisions'
import { EmptyState, ErrorState, Skeleton } from './States'
import { RiskChip } from './StatusChip'

const OUTCOME_STYLES = {
  PASS: { label: 'Pass', cls: 'border-gov-green text-gov-green bg-white' },
  FAIL: { label: 'Fail', cls: 'border-gov-red text-gov-red bg-white' },
  WARN: { label: 'Warning', cls: 'border-gov-amber text-gov-amber bg-white' },
  NOT_APPLICABLE: { label: 'Not applicable', cls: 'border-gov-line text-gov-grey bg-gov-bg-alt' },
  NEEDS_HUMAN_REVIEW: { label: 'Needs review', cls: 'border-gov-amber text-gov-amber bg-white' },
}

const OVERRIDE_OPTIONS = ['PASS', 'FAIL', 'WARN', 'NOT_APPLICABLE', 'NEEDS_HUMAN_REVIEW']

const DECISION_STYLES = {
  qualify: { label: 'Qualify', cls: 'bg-gov-green text-white' },
  disqualify: { label: 'Disqualify', cls: 'bg-gov-red text-white' },
  seek_clarification: { label: 'Seek clarification', cls: 'bg-gov-amber text-white' },
}

const CATEGORY_LABELS = {
  statutory: 'Statutory',
  tender_pq: 'Tender pre-qualification',
  technical: 'Technical',
  financial_instrument: 'Financial instrument',
  integrity: 'Integrity',
}

function OutcomeChip({ outcome }) {
  const style = OUTCOME_STYLES[outcome] ?? OUTCOME_STYLES.NEEDS_HUMAN_REVIEW
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-semibold ${style.cls}`}>
      {style.label}
    </span>
  )
}

function ScoreBar({ label, value }) {
  const pct = Math.max(0, Math.min(100, value))
  const barColor = pct >= 85 ? 'bg-gov-green' : pct >= 65 ? 'bg-gov-amber' : pct >= 40 ? 'bg-gov-saffron' : 'bg-gov-red'
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="font-medium text-gov-navy">{label}</span>
        <span className="text-gov-grey">{pct.toFixed(0)}%</span>
      </div>
      <div className="h-2 w-full rounded bg-gov-bg-alt">
        <div className={`h-2 rounded ${barColor}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

function OverrideForm({ bidId, rule, onDone }) {
  const queryClient = useQueryClient()
  const [outcome, setOutcome] = useState(rule.effective_outcome)
  const [reason, setReason] = useState('')

  const override = useMutation({
    mutationFn: () => decisionsApi.override(bidId, rule.id, outcome, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['compliance', bidId] })
      onDone()
    },
  })

  return (
    <div className="mt-2 border border-gov-line bg-white p-3">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <select
          className="field-input py-1 text-xs"
          value={outcome}
          onChange={(e) => setOutcome(e.target.value)}
          aria-label="Override outcome"
        >
          {OVERRIDE_OPTIONS.map((o) => (
            <option key={o} value={o}>
              {OUTCOME_STYLES[o]?.label ?? o}
            </option>
          ))}
        </select>
      </div>
      <textarea
        className="field-input mb-2 w-full text-sm"
        rows={2}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        placeholder="Why is this check being overridden? (required)"
      />
      {override.isError && <p className="mb-2 text-xs text-gov-red">{describeError(override.error)}</p>}
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="btn-primary py-1 text-xs"
          disabled={!reason.trim() || override.isPending}
          onClick={() => override.mutate()}
        >
          {override.isPending ? <Loader2 size={14} className="animate-spin" aria-hidden="true" /> : null}
          Save override
        </button>
        <button type="button" className="btn-secondary py-1 text-xs" onClick={onDone}>
          Cancel
        </button>
      </div>
    </div>
  )
}

function RuleRow({ bidId, rule, isPending, canDecide }) {
  const [open, setOpen] = useState(false)
  const [overriding, setOverriding] = useState(false)
  const queryClient = useQueryClient()

  const clearOverride = useMutation({
    mutationFn: () => decisionsApi.clearOverride(bidId, rule.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['compliance', bidId] }),
  })

  const hasOverride = Boolean(rule.override_outcome)

  return (
    <>
      <tr className={`border-b border-gov-line ${isPending ? 'bg-gov-bg-alt/50' : ''}`}>
        <td className="px-3 py-2 text-xs text-gov-grey">{CATEGORY_LABELS[rule.category] ?? rule.category}</td>
        <td className="px-3 py-2 text-sm text-gov-ink">
          {rule.label}
          {hasOverride && <span className="ml-1.5 text-[10px] font-semibold uppercase tracking-wide text-gov-blue">(officer override)</span>}
        </td>
        <td className="px-3 py-2">
          <OutcomeChip outcome={rule.effective_outcome} />
          {rule.is_hard_fail && rule.effective_outcome === 'FAIL' && (
            <span className="ml-1.5 text-[10px] font-semibold uppercase tracking-wide text-gov-red">
              hard fail
            </span>
          )}
        </td>
        <td className="px-3 py-2">
          <div className="flex flex-wrap items-center gap-2">
            {rule.evidence?.length > 0 && (
              <button
                type="button"
                className="inline-flex items-center gap-1 text-xs text-gov-blue hover:underline"
                onClick={() => setOpen((v) => !v)}
              >
                {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                {open ? 'Hide evidence' : `Evidence (${rule.evidence.length})`}
              </button>
            )}
            {canDecide && !hasOverride && (
              <button
                type="button"
                className="inline-flex items-center gap-1 text-xs text-gov-grey hover:underline"
                onClick={() => setOverriding((v) => !v)}
              >
                <PenLine size={13} aria-hidden="true" /> Override
              </button>
            )}
            {canDecide && hasOverride && (
              <button
                type="button"
                className="inline-flex items-center gap-1 text-xs text-gov-grey hover:underline"
                onClick={() => clearOverride.mutate()}
                disabled={clearOverride.isPending}
              >
                {clearOverride.isPending ? (
                  <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                ) : (
                  <Undo2 size={13} aria-hidden="true" />
                )}
                Clear override
              </button>
            )}
          </div>
        </td>
      </tr>
      {open && (
        <tr className="border-b border-gov-line bg-gov-bg-alt/30">
          <td colSpan={4} className="px-3 py-2">
            <p className="mb-2 text-sm text-gov-ink">{rule.reason}</p>
            <ul className="space-y-1">
              {rule.evidence.map((ev, i) => (
                <li key={i} className="text-xs text-gov-grey">
                  {ev.type === 'portal' && `Portal check (${ev.source}): ${ev.status} -- ${ev.message ?? ''}`}
                  {ev.type === 'document_field' && `Document field '${ev.field_key}' = ${ev.value} (page ${ev.page ?? '?'})`}
                  {ev.type === 'document' && `Document on file (type: ${ev.doc_type})`}
                </li>
              ))}
            </ul>
            {hasOverride && rule.override_reason && (
              <p className="mt-2 text-xs text-gov-blue">Override reason: {rule.override_reason}</p>
            )}
          </td>
        </tr>
      )}
      {overriding && (
        <tr className="border-b border-gov-line">
          <td colSpan={4} className="px-3 pb-3">
            <OverrideForm bidId={bidId} rule={rule} onDone={() => setOverriding(false)} />
          </td>
        </tr>
      )}
    </>
  )
}

function RecommendationCard({ recommendation }) {
  const decisionStyle = DECISION_STYLES[recommendation.ai_suggested_decision] ?? DECISION_STYLES.seek_clarification
  return (
    <div className="mb-6 border border-gov-line bg-white p-4">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <Sparkles size={16} className="text-gov-blue" aria-hidden="true" />
        <span className="text-sm font-semibold text-gov-navy">AI-suggested next step</span>
        <span className={`rounded px-2 py-0.5 text-xs font-semibold uppercase ${decisionStyle.cls}`}>
          {decisionStyle.label}
        </span>
        <span className="text-xs text-gov-grey">
          {Math.round(recommendation.confidence * 100)}% confidence ·{' '}
          {recommendation.generation_mode === 'template' ? 'deterministic template' : `AI model (${recommendation.generation_mode})`}
        </span>
      </div>
      <p className="text-sm text-gov-ink">{recommendation.summary}</p>
      {recommendation.key_concerns?.length > 0 && (
        <div className="mt-3">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-gov-grey">Key concerns</p>
          <ul className="list-inside list-disc text-xs text-gov-ink">
            {recommendation.key_concerns.map((c, i) => (
              <li key={i}>{c.label}</li>
            ))}
          </ul>
        </div>
      )}
      <p className="mt-3 text-[11px] italic text-gov-grey">
        This is a recommendation only. The qualification or disqualification decision rests with the Procurement Officer.
      </p>
    </div>
  )
}

export default function CompliancePanel({ bidId, canRun }) {
  const queryClient = useQueryClient()

  const dashboard = useQuery({
    queryKey: ['compliance', bidId],
    queryFn: () => complianceApi.get(bidId),
  })

  const evaluate = useMutation({
    mutationFn: () => complianceApi.evaluate(bidId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['compliance', bidId] }),
  })

  const recommend = useMutation({
    mutationFn: () => complianceApi.recommend(bidId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['compliance', bidId] }),
  })

  const score = dashboard.data?.score
  const pendingIds = new Set((dashboard.data?.pending_requirements ?? []).map((r) => r.id))

  return (
    <section className="panel mb-6">
      <div className="panel-header">
        <h2 className="panel-title">
          <Gauge size={18} className="mr-2 inline align-text-bottom" aria-hidden="true" />
          Compliance
        </h2>
        {canRun && (
          <div className="flex items-center gap-2">
            <button type="button" className="btn-secondary" onClick={() => evaluate.mutate()} disabled={evaluate.isPending}>
              {evaluate.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <Gauge size={16} aria-hidden="true" />}
              {evaluate.isPending ? 'Evaluating…' : 'Evaluate compliance'}
            </button>
            {score && (
              <button type="button" className="btn-primary" onClick={() => recommend.mutate()} disabled={recommend.isPending}>
                {recommend.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <Sparkles size={16} aria-hidden="true" />}
                {recommend.isPending ? 'Generating…' : 'AI recommendation'}
              </button>
            )}
          </div>
        )}
      </div>

      <div className="p-4">
        {(evaluate.isError || recommend.isError) && (
          <p role="alert" className="mb-3 text-sm text-gov-red">
            {describeError(evaluate.error || recommend.error)}
          </p>
        )}

        {dashboard.isLoading && <Skeleton className="h-40 w-full" />}
        {dashboard.isError && (
          <ErrorState title="Could not load the compliance dashboard" message={describeError(dashboard.error)} onRetry={() => dashboard.refetch()} />
        )}

        {dashboard.data && !score && (
          <EmptyState
            title="Compliance has not been evaluated yet"
            description={
              canRun
                ? 'Run portal verification first, then evaluate compliance to compute the score, risk level and pending requirements.'
                : 'An officer or administrator has not yet evaluated this bid.'
            }
          />
        )}

        {score && (
          <>
            <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex items-baseline gap-3">
                  <span className="text-3xl font-bold text-gov-navy">{Number(score.overall_score).toFixed(1)}</span>
                  <span className="text-sm text-gov-grey">/ 100 overall compliance score</span>
                </div>
                <RiskChip level={score.risk_level} className="mt-2" />
                {score.risk_override_reason && (
                  <p className="mt-2 flex items-start gap-1.5 text-xs text-gov-red">
                    <AlertTriangle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
                    {score.risk_override_reason}
                  </p>
                )}
              </div>
              <div className="text-xs text-gov-grey">
                <p>{score.checks_passed} passed · {score.checks_failed} failed · {score.checks_needing_review} need review · {score.checks_total} total</p>
                <p>Rule pack v{score.rule_pack_version} · RAG backend: {dashboard.data.rag_backend ?? 'not yet indexed'}</p>
              </div>
            </div>

            <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <ScoreBar label="Statutory" value={score.statutory_score} />
              <ScoreBar label="Tender PQ" value={score.tender_pq_score} />
              <ScoreBar label="Technical" value={score.technical_score} />
              <ScoreBar label="Financial instrument" value={score.financial_instrument_score} />
              <ScoreBar label="Integrity" value={score.integrity_score} />
            </div>

            {dashboard.data.recommendation && <RecommendationCard recommendation={dashboard.data.recommendation} />}

            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left">
                <thead>
                  <tr className="border-b-2 border-gov-line text-xs uppercase tracking-wide text-gov-grey">
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2">Requirement</th>
                    <th className="px-3 py-2">Outcome</th>
                    <th className="px-3 py-2">Evidence</th>
                  </tr>
                </thead>
                <tbody>
                  {dashboard.data.rule_results.map((rule) => (
                    <RuleRow key={rule.id} bidId={bidId} rule={rule} isPending={pendingIds.has(rule.id)} canDecide={canRun} />
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </section>
  )
}
