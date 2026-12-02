/**
 * Bid queue.
 *
 * A flat list of every seeded bid with a document count, so an officer can
 * find the bid they need to upload against. The compliance score, risk
 * level and decision workflow arrive in Phase 3/4 -- this list is purely
 * "which bid, which bidder, how many documents so far".
 */
import { useQuery } from '@tanstack/react-query'
import { FileStack, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { bidsApi } from '../api/documents'
import { describeError } from '../api/client'
import { EmptyState, ErrorState, TableSkeleton } from '../components/States'

export default function Bids() {
  const [query, setQuery] = useState('')

  const bids = useQuery({
    queryKey: ['bids'],
    queryFn: bidsApi.list,
  })

  const filtered = useMemo(() => {
    const rows = bids.data ?? []
    const q = query.trim().toLowerCase()
    if (!q) return rows
    return rows.filter((b) =>
      [b.bid_reference, b.tender_reference_no, b.tender_title, b.bidder_legal_name]
        .join(' ')
        .toLowerCase()
        .includes(q),
    )
  }, [bids.data, query])

  return (
    <div className="container-gov py-8">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-gov-navy">Bids</h1>
          <p className="text-sm text-gov-grey">
            Every bid seeded for this prototype. Open one to upload documents and run portal
            verification.
          </p>
        </div>
        <label className="relative">
          <span className="sr-only">Search bids</span>
          <Search
            size={16}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-gov-grey"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by bid, tender or bidder"
            className="field-input w-72 pl-9"
          />
        </label>
      </div>

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">
            <FileStack size={18} className="mr-2 inline align-text-bottom" aria-hidden="true" />
            All bids
          </h2>
          {bids.data && (
            <span className="text-xs text-gov-grey">
              {filtered.length} of {bids.data.length} shown
            </span>
          )}
        </div>

        {bids.isLoading && <TableSkeleton rows={6} cols={5} />}

        {bids.isError && (
          <div className="p-4">
            <ErrorState
              title="Could not load the bid list"
              message={describeError(bids.error)}
              onRetry={() => bids.refetch()}
            />
          </div>
        )}

        {bids.data && filtered.length === 0 && (
          <div className="p-4">
            <EmptyState
              title="No bids match your search"
              description="Try a different bid reference, tender number or bidder name."
            />
          </div>
        )}

        {bids.data && filtered.length > 0 && (
          <div className="overflow-x-auto">
            <table className="table-gov">
              <caption className="sr-only">Bid list</caption>
              <thead>
                <tr>
                  <th scope="col">Bid reference</th>
                  <th scope="col">Tender</th>
                  <th scope="col">Bidder</th>
                  <th scope="col">Stage</th>
                  <th scope="col">Documents</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((bid) => (
                  <tr key={bid.id}>
                    <td className="font-semibold text-gov-navy">
                      <Link to={`/bids/${bid.id}`} className="hover:underline">
                        {bid.bid_reference}
                      </Link>
                    </td>
                    <td>
                      <span className="block">{bid.tender_reference_no}</span>
                      <span className="block text-xs text-gov-grey">{bid.tender_title}</span>
                    </td>
                    <td>{bid.bidder_legal_name}</td>
                    <td className="capitalize">{bid.stage.replace(/_/g, ' ')}</td>
                    <td className="tabular">{bid.document_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
