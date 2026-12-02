/**
 * Public landing page, styled as a departmental portal page: an explanatory
 * hero, the twelve compliance areas as a dense grid, the eight-stage workflow,
 * and a prominent statement that the officer decides, not the AI.
 */
import { Link } from 'react-router-dom'
import {
  Banknote, BadgeCheck, Building2, FileCheck2, FileSearch, Gavel, Landmark, Receipt,
  ScrollText, ShieldAlert, Stamp, Users,
} from 'lucide-react'
import { useI18n } from '../i18n'

const VERIFICATION_AREAS = [
  { icon: BadgeCheck,  title: 'Udyam / MSME',        text: 'Registration validity and enterprise category, matched against the name on the PAN.' },
  { icon: Receipt,     title: 'GST',                 text: 'Registration status on the bid due date and GSTR-3B filing history.' },
  { icon: Landmark,    title: 'PAN & Income Tax',    text: 'PAN format and checksum, linkage to the GSTIN, and recent return filing.' },
  { icon: Building2,   title: 'MCA21',               text: 'Company status, incorporation particulars and director details.' },
  { icon: Users,       title: 'EPFO & ESIC',         text: 'Establishment codes and contribution history, where labour laws apply.' },
  { icon: Stamp,       title: 'Startup India & NSIC',text: 'DPIIT recognition and NSIC registration, including exemption eligibility.' },
  { icon: FileCheck2,  title: 'OEM authorisation',   text: 'Authorisation letters checked against the offered make and model.' },
  { icon: ScrollText,  title: 'DigiLocker documents',text: 'Issuer-signed documents distinguished from uploaded scans.' },
  { icon: Gavel,       title: 'Make in India',       text: 'Local content declarations against the threshold set in the tender.' },
  { icon: FileSearch,  title: 'BIS / DPIIT & tests', text: 'Licence validity and NABL-accredited test reports against the specification.' },
  { icon: ShieldAlert, title: 'Debarment',           text: 'Blacklisting and debarment status across procuring entities.' },
  { icon: Banknote,    title: 'EMD & solvency',      text: 'Earnest money instruments, exemption claims and banker’s solvency certificates.' },
]

const WORKFLOW = [
  { n: 1, title: 'Tender ingestion',     text: 'Requirements extracted from the NIT and confirmed by the officer.' },
  { n: 2, title: 'Bid intake',           text: 'Submission bundle classified into document types.' },
  { n: 3, title: 'Extraction',           text: 'Fields read from each document with page-level provenance.' },
  { n: 4, title: 'Portal verification',  text: 'Registration numbers checked against portal records.' },
  { n: 5, title: 'Rules evaluation',     text: 'Deterministic checks produce pass, fail, warn or review.' },
  { n: 6, title: 'Scoring',              text: 'Weighted compliance score and risk classification.' },
  { n: 7, title: 'Officer review',       text: 'Evidence shown beside every check; overrides need a reason.' },
  { n: 8, title: 'Decision & audit',     text: 'The officer decides. Every step is recorded permanently.' },
]

export default function Landing() {
  const { t } = useI18n()

  return (
    <div>
      {/* Hero -- flat, bordered, no gradient wash */}
      <section className="border-b border-gov-line bg-gov-blue-tint">
        <div className="container-gov grid gap-8 py-10 md:grid-cols-[1.4fr_1fr] md:items-center">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-gov-saffron">
              Problem Statement SIH26100 · Ministry of Petroleum and Natural Gas
            </p>
            <h1 className="mb-3 text-3xl font-semibold leading-tight text-gov-navy">
              {t('app.name')}
            </h1>
            <p className="mb-5 max-w-2xl text-gov-ink">{t('app.tagline')}</p>
            <div className="flex flex-wrap gap-3">
              <Link to="/login" className="btn-primary">{t('landing.cta')}</Link>
              <a href="#areas" className="btn-secondary">{t('landing.whatWeVerify')}</a>
            </div>
          </div>

          <aside className="panel border-l-4 border-l-gov-saffron p-4">
            <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-gov-navy">
              Decision authority
            </h2>
            <p className="text-sm text-gov-ink">
              This platform does <strong>not</strong> qualify or disqualify any bidder. It produces an
              evidence-backed <em>recommendation</em>. The qualification decision is recorded by the
              Procurement Officer and written to an immutable audit trail.
            </p>
          </aside>
        </div>
      </section>

      {/* Twelve compliance areas */}
      <section id="areas" className="container-gov py-10">
        <h2 className="mb-1 text-xl font-semibold text-gov-navy">{t('landing.whatWeVerify')}</h2>
        <p className="mb-5 text-sm text-gov-grey">
          Twelve statutory, regulatory and tender-specific areas, each producing its own verdict,
          reason and citation.
        </p>

        <ul className="grid gap-px border border-gov-line bg-gov-line sm:grid-cols-2 lg:grid-cols-3">
          {VERIFICATION_AREAS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="bg-white p-4">
              <div className="mb-1.5 flex items-center gap-2">
                <Icon size={18} className="shrink-0 text-gov-blue" aria-hidden="true" />
                <h3 className="font-semibold text-gov-navy">{title}</h3>
              </div>
              <p className="text-sm text-gov-grey">{text}</p>
            </li>
          ))}
        </ul>
      </section>

      {/* Workflow strip */}
      <section className="border-y border-gov-line bg-gov-bg-alt">
        <div className="container-gov py-10">
          <h2 className="mb-5 text-xl font-semibold text-gov-navy">{t('landing.workflow')}</h2>
          <ol className="grid gap-px border border-gov-line bg-gov-line sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW.map((step) => (
              <li key={step.n} className="bg-white p-4">
                <span
                  aria-hidden="true"
                  className="mb-2 inline-flex h-7 w-7 items-center justify-center rounded border border-gov-navy text-sm font-semibold text-gov-navy tabular"
                >
                  {step.n}
                </span>
                <h3 className="font-semibold text-gov-navy">{step.title}</h3>
                <p className="mt-1 text-sm text-gov-grey">{step.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* Data provenance notice -- required, and deliberately hard to miss */}
      <section className="container-gov py-8">
        <div className="panel border-l-4 border-l-gov-saffron p-4">
          <h2 className="mb-1 font-semibold text-gov-navy">Data notice</h2>
          <p className="text-sm text-gov-ink">{t('disclaimer.simulated')}</p>
          <p className="mt-2 text-sm text-gov-grey">
            The integration layer is real and swappable: each portal has its own adapter with mock,
            sandbox and live modes. Production deployment requires official API access arranged
            through the procuring organisation.
          </p>
        </div>
      </section>
    </div>
  )
}
