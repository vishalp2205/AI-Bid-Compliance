/**
 * API helper for the Phase 4 PDF compliance report. Any authenticated role
 * can generate one (including the read-only viewer/audit persona), so this
 * has no canDecide gate anywhere it's used.
 */
import { api } from './client'

export const reportsApi = {
  generate: (bidId) => api.post(`/api/v1/bids/${bidId}/reports`, null, { responseType: 'blob' }).then((r) => r.data),
}
