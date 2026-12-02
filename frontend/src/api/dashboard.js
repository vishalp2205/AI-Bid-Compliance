/**
 * API helper for the officer dashboard summary: the four headline tiles and
 * the "bids awaiting your review" queue.
 */
import { api } from './client'

export const dashboardApi = {
  summary: () => api.get('/api/v1/dashboard/summary').then((r) => r.data),
}
