/**
 * API helpers for the Phase 3 compliance dashboard: the deterministic rules
 * engine + scoring, and the AI recommendation engine.
 */
import { api } from './client'

export const complianceApi = {
  get: (bidId) => api.get(`/api/v1/bids/${bidId}/compliance`).then((r) => r.data),
  evaluate: (bidId) => api.post(`/api/v1/bids/${bidId}/compliance/evaluate`).then((r) => r.data),
  recommend: (bidId) => api.post(`/api/v1/bids/${bidId}/compliance/recommendation`).then((r) => r.data),
}

export const rulesApi = {
  pack: () => api.get('/api/v1/rules/pack').then((r) => r.data),
}
