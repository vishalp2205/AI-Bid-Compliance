/**
 * API helpers for Phase 4: the officer's final decision and rule overrides.
 *
 * These are the two write paths where a human, not a rule or a model,
 * changes an outcome -- both require a written reason, enforced server-side.
 */
import { api } from './client'

export const decisionsApi = {
  get: (bidId) => api.get(`/api/v1/bids/${bidId}/decision`).then((r) => r.data),

  record: (bidId, decision, reason) =>
    api.post(`/api/v1/bids/${bidId}/decision`, { decision, reason }).then((r) => r.data),

  override: (bidId, ruleResultId, outcome, reason) =>
    api
      .post(`/api/v1/bids/${bidId}/rule-results/${ruleResultId}/override`, { outcome, reason })
      .then((r) => r.data),

  clearOverride: (bidId, ruleResultId) =>
    api.delete(`/api/v1/bids/${bidId}/rule-results/${ruleResultId}/override`).then((r) => r.data),
}
