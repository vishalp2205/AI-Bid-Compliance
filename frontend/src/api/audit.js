/**
 * API helpers for the Phase 4 audit trail: append-only, no update or delete
 * path anywhere -- these two GETs are the only way the UI reads it.
 */
import { api } from './client'

export const auditApi = {
  forBid: (bidId, { limit = 50, offset = 0 } = {}) =>
    api.get(`/api/v1/bids/${bidId}/audit`, { params: { limit, offset } }).then((r) => r.data),

  global: ({ action, bidId, limit = 50, offset = 0 } = {}) =>
    api
      .get('/api/v1/audit', {
        params: { action: action || undefined, bid_id: bidId || undefined, limit, offset },
      })
      .then((r) => r.data),
}
