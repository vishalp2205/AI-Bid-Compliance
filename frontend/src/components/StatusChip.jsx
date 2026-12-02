/**
 * The shared status vocabulary.
 *
 * Colour is never the only signal: every chip carries an icon and a word, so
 * the meaning survives greyscale printing and colour-vision deficiency.
 */
import {
  AlertTriangle, Ban, CheckCircle2, CircleSlash, Clock, FileQuestion, HelpCircle, WifiOff,
} from 'lucide-react'
import { useI18n } from '../i18n'

const STATUS_STYLES = {
  verified:           { icon: CheckCircle2,  cls: 'border-gov-green text-gov-green bg-white' },
  not_verified:       { icon: CircleSlash,   cls: 'border-gov-grey text-gov-grey bg-white' },
  mismatch:           { icon: AlertTriangle, cls: 'border-gov-red text-gov-red bg-white' },
  expired:            { icon: Clock,         cls: 'border-gov-amber text-gov-amber bg-white' },
  missing:            { icon: FileQuestion,  cls: 'border-gov-red text-gov-red bg-white' },
  not_applicable:     { icon: Ban,           cls: 'border-gov-line text-gov-grey bg-gov-bg-alt' },
  needs_review:       { icon: HelpCircle,    cls: 'border-gov-amber text-gov-amber bg-white' },
  portal_unavailable: { icon: WifiOff,       cls: 'border-gov-grey text-gov-grey bg-gov-bg-alt' },
}

const RISK_STYLES = {
  low:      'border-gov-green text-white bg-gov-green',
  medium:   'border-gov-amber text-white bg-gov-amber',
  high:     'border-gov-saffron text-white bg-gov-saffron',
  critical: 'border-gov-red text-white bg-gov-red',
}

export function StatusChip({ status, className = '' }) {
  const { t } = useI18n()
  const style = STATUS_STYLES[status] ?? STATUS_STYLES.not_verified
  const Icon = style.icon
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs font-semibold ${style.cls} ${className}`}
    >
      <Icon size={14} aria-hidden="true" />
      {t(`status.${status}`)}
    </span>
  )
}

export function RiskChip({ level, className = '' }) {
  const { t } = useI18n()
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ${
        RISK_STYLES[level] ?? RISK_STYLES.medium
      } ${className}`}
    >
      {t(`risk.${level}`)}
    </span>
  )
}

/**
 * Rendered next to any value that came from the mock Portal Adapter Layer.
 * Required by the brief: simulated data must always be visibly labelled.
 */
export function SimulatedDataChip({ className = '' }) {
  return (
    <span
      title="This value comes from a simulated portal response, not from a live government system."
      className={`inline-flex items-center gap-1 rounded border border-dashed border-gov-saffron bg-white px-1.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-gov-saffron ${className}`}
    >
      Simulated data
    </span>
  )
}
