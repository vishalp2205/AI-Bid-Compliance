/**
 * Honest stand-in for a route whose screen isn't built yet. Showing what's
 * coming beats a blank page or a fake table.
 *
 * `heading` is caller-supplied rather than derived from a phase number --
 * an earlier version rendered "Built in Phase N" for a screen that hadn't
 * actually been built yet, which read as a claim rather than a status.
 */
import { EmptyState } from '../components/States'

export default function Placeholder({ title, heading = 'No screen here yet', description }) {
  return (
    <div className="container-gov py-8">
      <h1 className="mb-4 text-2xl font-semibold text-gov-navy">{title}</h1>
      <EmptyState title={heading} description={description} />
    </div>
  )
}
