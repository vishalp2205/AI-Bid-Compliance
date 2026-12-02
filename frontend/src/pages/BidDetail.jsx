/**
 * Bid detail: upload, the document table, extracted fields with a
 * bounding-box viewer, portal verification, compliance, and (Phase 4) the
 * officer decision, clarification requests, the bid's audit trail, and the
 * downloadable PDF compliance report.
 *
 * Upload, reclassify and delete are officer/admin actions (the API itself
 * enforces this with a 403 -- the UI additionally hides the controls from a
 * viewer so a read-only user isn't shown buttons that will only fail).
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle, ChevronLeft, Download, FileText, Loader2, RadioTower, Trash2, UploadCloud,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { describeError } from '../api/client'
import { bidsApi, documentsApi, documentTypesApi, portalsApi } from '../api/documents'
import { complianceApi } from '../api/compliance'
import { reportsApi } from '../api/reports'
import { useAuth } from '../auth/AuthContext'
import AuditTrail from '../components/AuditTrail'
import ClarificationsPanel from '../components/ClarificationsPanel'
import CompliancePanel from '../components/CompliancePanel'
import DecisionPanel from '../components/DecisionPanel'
import { EmptyState, ErrorState, PageSkeleton, Skeleton } from '../components/States'
import { RiskChip, SimulatedDataChip, StatusChip } from '../components/StatusChip'

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function confidencePct(value) {
  if (value === null || value === undefined) return '—'
  return `${Math.round(value * 100)}%`
}

// -- Upload -----------------------------------------------------------------

function UploadZone({ bidId, canUpload }) {
  const queryClient = useQueryClient()
  const inputRef = useRef(null)
  const [dragOver, setDragOver] = useState(false)
  const [error, setError] = useState(null)

  const upload = useMutation({
    mutationFn: (file) => documentsApi.upload(bidId, file),
    onSuccess: () => {
      setError(null)
      queryClient.invalidateQueries({ queryKey: ['bid-documents', bidId] })
      queryClient.invalidateQueries({ queryKey: ['bids'] })
    },
    onError: (err) => setError(describeError(err)),
  })

  if (!canUpload) return null

  const handleFiles = (files) => {
    const file = files?.[0]
    if (file) upload.mutate(file)
  }

  return (
    <div className="mb-6">
      <div
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => e.key === 'Enter' && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          handleFiles(e.dataTransfer.files)
        }}
        className={`flex cursor-pointer flex-col items-center justify-center gap-2 border-2 border-dashed px-6 py-10 text-center transition-colors ${
          dragOver ? 'border-gov-blue bg-gov-blue-tint' : 'border-gov-line bg-gov-bg-alt'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.tif,.tiff"
          className="sr-only"
          onChange={(e) => handleFiles(e.target.files)}
        />
        {upload.isPending ? (
          <Loader2 size={28} className="animate-spin text-gov-blue" aria-hidden="true" />
        ) : (
          <UploadCloud size={28} className="text-gov-grey" aria-hidden="true" />
        )}
        <p className="text-sm font-semibold text-gov-navy">
          {upload.isPending ? 'Uploading…' : 'Drag a document here, or click to browse'}
        </p>
        <p className="text-xs text-gov-grey">PDF, PNG, JPG or TIFF. Classified and extracted automatically.</p>
      </div>
      {error && (
        <p role="alert" className="mt-2 flex items-center gap-1.5 text-sm text-gov-red">
          <AlertTriangle size={14} aria-hidden="true" /> {error}
        </p>
      )}
    </div>
  )
}

// -- Page image viewer with bbox highlight -----------------------------------

function PageViewer({ documentId, page, bbox }) {
  const [imgUrl, setImgUrl] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    let objectUrl = null
    setImgUrl(null)
    setError(null)

    if (!documentId || !page) return undefined

    documentsApi
      .pageImageUrl(documentId, page)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url)
          return
        }
        objectUrl = url
        setImgUrl(url)
      })
      .catch((err) => !cancelled && setError(describeError(err)))

    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [documentId, page])

  if (!documentId) {
    return (
      <EmptyState
        title="Select a document"
        description="Choose a document from the table to view its pages and extracted fields."
      />
    )
  }

  return (
    <div className="border border-gov-line bg-gov-bg-alt p-3">
      {error && <ErrorState title="Could not load this page" message={error} />}
      {!error && !imgUrl && <Skeleton className="h-96 w-full" />}
      {imgUrl && (
        <div className="relative inline-block max-w-full">
          <img src={imgUrl} alt={`Page ${page} of the selected document`} className="max-w-full border border-gov-line" />
          {bbox && (
            <span
              aria-hidden="true"
              className="absolute border-2 border-gov-saffron bg-gov-saffron/20"
              style={{
                left: `${bbox[0] * 100}%`,
                top: `${bbox[1] * 100}%`,
                width: `${(bbox[2] - bbox[0]) * 100}%`,
                height: `${(bbox[3] - bbox[1]) * 100}%`,
              }}
            />
          )}
        </div>
      )}
    </div>
  )
}

// -- Extracted fields table ---------------------------------------------------

function FieldsPanel({ document, selectedFieldId, onSelectField }) {
  if (!document) return null

  if (document.extraction_status !== 'complete') {
    return (
      <p className="p-4 text-sm text-gov-grey">
        {document.extraction_status === 'failed'
          ? `Extraction failed: ${document.extraction_error ?? 'unknown error'}`
          : 'Extraction in progress.'}
      </p>
    )
  }

  if (document.fields.length === 0) {
    return (
      <div className="p-4">
        <EmptyState
          title="No fields extracted"
          description="This document type has no fields this prototype knows to look for, or none matched."
        />
      </div>
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="table-gov">
        <caption className="sr-only">Extracted fields</caption>
        <thead>
          <tr>
            <th scope="col">Field</th>
            <th scope="col">Value</th>
            <th scope="col">Page</th>
            <th scope="col">Confidence</th>
            <th scope="col">Review</th>
          </tr>
        </thead>
        <tbody>
          {document.fields.map((field) => (
            <tr
              key={field.id}
              onClick={() => onSelectField(field)}
              className={`cursor-pointer ${selectedFieldId === field.id ? 'bg-gov-blue-tint' : ''}`}
            >
              <td className="font-semibold capitalize text-gov-navy">
                {field.field_key.replace(/_/g, ' ')}
              </td>
              <td className="tabular">{field.normalised_value ?? '—'}</td>
              <td className="tabular">{field.page ?? '—'}</td>
              <td className="tabular">
                {confidencePct(field.confidence)}
                {field.extractor === 'ocr' && (
                  <span
                    title="Read by OCR (Tesseract), not a native text layer -- confidence is deliberately lower than for a text-based document."
                    className="ml-1.5 rounded border border-dashed border-gov-blue px-1 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-gov-blue"
                  >
                    OCR
                  </span>
                )}
              </td>
              <td>
                {field.needs_review ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-gov-amber">
                    <AlertTriangle size={13} aria-hidden="true" /> Needs review
                  </span>
                ) : (
                  <span className="text-xs text-gov-grey">Clear</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// -- Document table -----------------------------------------------------------

function DocumentsTable({ bidId, documents, selectedId, onSelect, canManage }) {
  const queryClient = useQueryClient()

  const docTypes = useQuery({
    queryKey: ['document-types'],
    queryFn: documentTypesApi.list,
    enabled: canManage,
    staleTime: Infinity,
  })

  const reclassify = useMutation({
    mutationFn: ({ documentId, docType }) => documentsApi.reclassify(documentId, docType),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['bid-documents', bidId] }),
  })

  const remove = useMutation({
    mutationFn: (documentId) => documentsApi.remove(documentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['bid-documents', bidId] })
      queryClient.invalidateQueries({ queryKey: ['bids'] })
    },
  })

  if (documents.length === 0) {
    return (
      <div className="p-4">
        <EmptyState
          title="No documents uploaded yet"
          description="Upload the bidder's submission bundle above to classify and extract it automatically."
        />
      </div>
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="table-gov">
        <caption className="sr-only">Uploaded documents</caption>
        <thead>
          <tr>
            <th scope="col">File</th>
            <th scope="col">Type</th>
            <th scope="col">Confidence</th>
            <th scope="col">Status</th>
            <th scope="col">Size</th>
            {canManage && <th scope="col">Actions</th>}
          </tr>
        </thead>
        <tbody>
          {documents.map((doc) => (
            <tr
              key={doc.id}
              onClick={() => onSelect(doc.id)}
              className={`cursor-pointer ${selectedId === doc.id ? 'bg-gov-blue-tint' : ''}`}
            >
              <td className="max-w-xs">
                <span className="flex items-center gap-2 font-semibold text-gov-navy">
                  <FileText size={15} className="shrink-0" aria-hidden="true" />
                  <span className="truncate">{doc.original_filename}</span>
                </span>
              </td>
              <td onClick={(e) => e.stopPropagation()}>
                {canManage && docTypes.data ? (
                  <select
                    value={doc.doc_type}
                    onChange={(e) => reclassify.mutate({ documentId: doc.id, docType: e.target.value })}
                    className="field-input py-1 text-xs"
                    aria-label={`Document type for ${doc.original_filename}`}
                  >
                    {docTypes.data.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <span className="capitalize">{doc.doc_type.replace(/_/g, ' ')}</span>
                )}
                {doc.doc_type_set_by_officer && (
                  <span className="ml-1 text-[11px] text-gov-grey">(set by officer)</span>
                )}
              </td>
              <td className="tabular">{confidencePct(doc.doc_type_confidence)}</td>
              <td>
                {doc.extraction_status === 'complete' && (
                  <span className="text-xs font-semibold text-gov-green">Extracted</span>
                )}
                {doc.extraction_status === 'failed' && (
                  <span className="text-xs font-semibold text-gov-red">Failed</span>
                )}
                {doc.extraction_status === 'pending' && (
                  <span className="text-xs font-semibold text-gov-grey">Pending</span>
                )}
                {doc.fields.some((f) => f.needs_review) && (
                  <span className="ml-1 text-[11px] text-gov-amber">· review needed</span>
                )}
                {doc.is_scanned && (
                  <span
                    title="No text layer was found on this file -- every field was read with OCR (Tesseract), not extracted from embedded text."
                    className="ml-1.5 inline-flex items-center gap-1 rounded border border-dashed border-gov-blue px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-gov-blue"
                  >
                    Scanned · OCR
                  </span>
                )}
              </td>
              <td className="tabular">{formatBytes(doc.size_bytes)}</td>
              {canManage && (
                <td onClick={(e) => e.stopPropagation()}>
                  <button
                    type="button"
                    onClick={() => {
                      if (window.confirm(`Delete ${doc.original_filename}? This cannot be undone.`)) {
                        remove.mutate(doc.id)
                      }
                    }}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-gov-red hover:underline"
                  >
                    <Trash2 size={14} aria-hidden="true" /> Delete
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// -- Portal verification panel ------------------------------------------------

function PortalPanel({ bidId, canRun }) {
  const queryClient = useQueryClient()

  const verifications = useQuery({
    queryKey: ['portal-verifications', bidId],
    queryFn: () => portalsApi.list(bidId),
  })

  const run = useMutation({
    mutationFn: () => portalsApi.run(bidId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['portal-verifications', bidId] }),
  })

  return (
    <section className="panel">
      <div className="panel-header">
        <h2 className="panel-title">
          <RadioTower size={18} className="mr-2 inline align-text-bottom" aria-hidden="true" />
          Portal verification
        </h2>
        <div className="flex items-center gap-2">
          <SimulatedDataChip />
          {canRun && (
            <button type="button" className="btn-primary" onClick={() => run.mutate()} disabled={run.isPending}>
              {run.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <RadioTower size={16} aria-hidden="true" />}
              {run.isPending ? 'Running…' : 'Run verification'}
            </button>
          )}
        </div>
      </div>

      <div className="p-4">
        {run.isError && (
          <p role="alert" className="mb-3 text-sm text-gov-red">
            {describeError(run.error)}
          </p>
        )}

        {verifications.isLoading && <Skeleton className="h-32 w-full" />}

        {verifications.isError && (
          <ErrorState
            title="Could not load portal verification results"
            message={describeError(verifications.error)}
            onRetry={() => verifications.refetch()}
          />
        )}

        {verifications.data && verifications.data.length === 0 && (
          <EmptyState
            title="No verification has been run yet"
            description={
              canRun
                ? 'Run verification to check this bid against all twelve simulated government sources.'
                : 'An officer or administrator has not yet run verification for this bid.'
            }
          />
        )}

        {verifications.data && verifications.data.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {verifications.data.map((v) => (
              <div key={v.id} className="border border-gov-line p-3">
                <div className="mb-1.5 flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold uppercase tracking-wide text-gov-navy">
                    {v.source.replace(/_/g, ' ')}
                  </span>
                  {v.is_stale && <span className="text-[11px] text-gov-grey">stale</span>}
                </div>
                <StatusChip status={v.status} />
                {v.message && <p className="mt-2 text-xs text-gov-grey">{v.message}</p>}
                {v.lookup_key && <p className="mt-1 text-[11px] text-gov-grey">Ref: {v.lookup_key}</p>}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}

// -- Download compliance report -----------------------------------------------

function DownloadReportButton({ bidId, bidReference }) {
  const [error, setError] = useState(null)

  const generate = useMutation({
    mutationFn: () => reportsApi.generate(bidId),
    onSuccess: (blob) => {
      setError(null)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `compliance-report-${bidReference.replace(/\//g, '_')}.pdf`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    },
    onError: (err) => setError(describeError(err)),
  })

  return (
    <div className="flex flex-col items-end gap-1">
      <button type="button" className="btn-secondary" onClick={() => generate.mutate()} disabled={generate.isPending}>
        {generate.isPending ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <Download size={16} aria-hidden="true" />}
        {generate.isPending ? 'Generating…' : 'Download compliance report'}
      </button>
      {error && <p role="alert" className="text-xs text-gov-red">{error}</p>}
    </div>
  )
}

// -- Page ----------------------------------------------------------------------

export default function BidDetail() {
  const { bidId } = useParams()
  const { canDecide } = useAuth()

  const [selectedDocId, setSelectedDocId] = useState(null)
  const [selectedField, setSelectedField] = useState(null)

  const bid = useQuery({ queryKey: ['bid', bidId], queryFn: () => bidsApi.get(bidId) })
  const documents = useQuery({
    queryKey: ['bid-documents', bidId],
    queryFn: () => documentsApi.listForBid(bidId),
  })
  // Shares its cache entry with CompliancePanel's own query below --
  // fetched once here just to put the real risk level in the page header
  // and to feed DecisionPanel/ClarificationsPanel without re-fetching.
  const compliance = useQuery({
    queryKey: ['compliance', bidId],
    queryFn: () => complianceApi.get(bidId),
  })

  const selectedDoc = documents.data?.find((d) => d.id === selectedDocId) ?? null

  useEffect(() => {
    setSelectedField(null)
  }, [selectedDocId])

  if (bid.isLoading) return <PageSkeleton label="Loading bid" />

  if (bid.isError) {
    return (
      <div className="container-gov py-8">
        <ErrorState title="Could not load this bid" message={describeError(bid.error)} onRetry={() => bid.refetch()} />
      </div>
    )
  }

  return (
    <div className="container-gov py-8">
      <Link to="/bids" className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-gov-blue hover:underline">
        <ChevronLeft size={16} aria-hidden="true" /> Back to bids
      </Link>

      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-gov-navy">{bid.data.bid_reference}</h1>
          <p className="text-sm text-gov-grey">
            {bid.data.tender_reference_no} · {bid.data.tender_title}
          </p>
          <p className="text-sm text-gov-grey">Bidder: {bid.data.bidder_legal_name}</p>
        </div>
        <div className="flex flex-col items-end gap-3">
          {compliance.data?.score ? (
            <RiskChip level={compliance.data.score.risk_level} />
          ) : (
            <span title="Not yet evaluated">
              <RiskChip level="medium" className="opacity-40" />
            </span>
          )}
          <DownloadReportButton bidId={bidId} bidReference={bid.data.bid_reference} />
        </div>
      </div>

      <section className="panel mb-6">
        <div className="panel-header">
          <h2 className="panel-title">Documents</h2>
          {documents.data && <span className="text-xs text-gov-grey">{documents.data.length} uploaded</span>}
        </div>
        <div className="p-4 pb-0">
          <UploadZone bidId={bidId} canUpload={canDecide} />
        </div>

        {documents.isLoading && <Skeleton className="m-4 h-32" />}
        {documents.isError && (
          <div className="p-4">
            <ErrorState
              title="Could not load documents"
              message={describeError(documents.error)}
              onRetry={() => documents.refetch()}
            />
          </div>
        )}
        {documents.data && (
          <DocumentsTable
            bidId={bidId}
            documents={documents.data}
            selectedId={selectedDocId}
            onSelect={setSelectedDocId}
            canManage={canDecide}
          />
        )}
      </section>

      {selectedDoc && (
        <section className="panel mb-6">
          <div className="panel-header">
            <h2 className="panel-title">{selectedDoc.original_filename}</h2>
          </div>
          <div className="grid gap-0 md:grid-cols-2">
            <div className="border-b border-gov-line p-4 md:border-b-0 md:border-r">
              <FieldsPanel
                document={selectedDoc}
                selectedFieldId={selectedField?.id}
                onSelectField={setSelectedField}
              />
            </div>
            <div className="p-4">
              <PageViewer
                documentId={selectedDoc.id}
                page={selectedField?.page ?? 1}
                bbox={selectedField?.bbox}
              />
            </div>
          </div>
        </section>
      )}

      <PortalPanel bidId={bidId} canRun={canDecide} />
      <CompliancePanel bidId={bidId} canRun={canDecide} />
      <DecisionPanel bidId={bidId} canDecide={canDecide} hasScore={Boolean(compliance.data?.score)} />
      <ClarificationsPanel bidId={bidId} canDecide={canDecide} ruleResults={compliance.data?.rule_results} />
      <AuditTrail bidId={bidId} />
    </div>
  )
}
