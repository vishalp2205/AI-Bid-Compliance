/**
 * API helpers for Phase 4 bidder clarification requests: draft -> (edit) ->
 * send -> respond -> close.
 */
import { api } from './client'

export const clarificationsApi = {
  list: (bidId) => api.get(`/api/v1/bids/${bidId}/clarifications`).then((r) => r.data),

  draft: (bidId, ruleResultId) =>
    api.post(`/api/v1/bids/${bidId}/clarifications`, { rule_result_id: ruleResultId }).then((r) => r.data),

  edit: (bidId, clarificationId, patch) =>
    api.patch(`/api/v1/bids/${bidId}/clarifications/${clarificationId}`, patch).then((r) => r.data),

  send: (bidId, clarificationId) =>
    api.post(`/api/v1/bids/${bidId}/clarifications/${clarificationId}/send`).then((r) => r.data),

  respond: (bidId, clarificationId, responseText) =>
    api
      .post(`/api/v1/bids/${bidId}/clarifications/${clarificationId}/respond`, { response_text: responseText })
      .then((r) => r.data),

  close: (bidId, clarificationId) =>
    api.post(`/api/v1/bids/${bidId}/clarifications/${clarificationId}/close`).then((r) => r.data),
}
