/**
 * API helpers for the Phase 2 document pipeline and portal verification.
 *
 * Kept separate from api/client.js's static `endpoints` map because most of
 * these paths are parameterised (bid id, document id, page number) -- small
 * functions read better than string templates scattered across components.
 */
import { api } from './client'

export const bidsApi = {
  list: () => api.get('/api/v1/bids').then((r) => r.data),
  get: (bidId) => api.get(`/api/v1/bids/${bidId}`).then((r) => r.data),
}

export const documentTypesApi = {
  list: () => api.get('/api/v1/documents/types').then((r) => r.data),
}

export const documentsApi = {
  listForBid: (bidId) => api.get(`/api/v1/bids/${bidId}/documents`).then((r) => r.data),

  upload: (bidId, file, onUploadProgress) => {
    const form = new FormData()
    form.append('file', file)
    return api
      .post(`/api/v1/bids/${bidId}/documents`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress,
      })
      .then((r) => r.data)
  },

  reclassify: (documentId, docType) =>
    api
      .patch(`/api/v1/documents/${documentId}/reclassify`, { doc_type: docType })
      .then((r) => r.data),

  remove: (documentId) => api.delete(`/api/v1/documents/${documentId}`),

  /** Returns an object URL for the rendered page PNG. Caller must revoke it. */
  pageImageUrl: async (documentId, pageNumber) => {
    const res = await api.get(`/api/v1/documents/${documentId}/pages/${pageNumber}/image`, {
      responseType: 'blob',
    })
    return URL.createObjectURL(res.data)
  },
}

export const portalsApi = {
  list: (bidId) => api.get(`/api/v1/bids/${bidId}/portal-verifications`).then((r) => r.data),
  run: (bidId, sources) =>
    api.post(`/api/v1/bids/${bidId}/portal-verifications`, { sources: sources ?? null }).then((r) => r.data),
}
