/**
 * Footer carrying the two disclaimers the brief requires: portal responses are
 * simulated, and this is not an official Government of India system.
 */
import { useI18n } from '../i18n'

const REFERENCE_LINKS = [
  { label: 'Government e-Marketplace', href: 'https://gem.gov.in' },
  { label: 'Udyam Registration', href: 'https://udyamregistration.gov.in' },
  { label: 'GST Portal', href: 'https://www.gst.gov.in' },
  { label: 'MCA21', href: 'https://www.mca.gov.in' },
  { label: 'EPFO', href: 'https://www.epfindia.gov.in' },
  { label: 'DigiLocker', href: 'https://www.digilocker.gov.in' },
]

export default function Footer() {
  const { t } = useI18n()
  return (
    <footer className="mt-12 border-t-4 border-t-gov-saffron bg-gov-navy text-white">
      <div className="container-gov grid gap-8 py-8 md:grid-cols-3">
        <div>
          <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide">{t('app.name')}</h2>
          <p className="text-sm text-white/80">{t('app.tagline')}</p>
        </div>

        <div>
          <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide">Reference portals</h2>
          <ul className="space-y-1 text-sm">
            {REFERENCE_LINKS.map((link) => (
              <li key={link.href}>
                <a
                  className="text-white/85 underline underline-offset-2 hover:text-white"
                  href={link.href}
                  target="_blank"
                  rel="noreferrer noopener"
                >
                  {link.label}
                </a>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide">Important notice</h2>
          <p className="mb-3 border-l-2 border-l-gov-saffron pl-3 text-sm text-white/85">
            {t('disclaimer.simulated')}
          </p>
          <p className="text-sm text-white/85">{t('disclaimer.notOfficial')}</p>
        </div>
      </div>

      <div className="border-t border-white/20 py-3 text-center text-xs text-white/70">
        CodeStrix · MIT World Peace University · Smart India Hackathon 2026 · Problem Statement SIH26100
      </div>
    </footer>
  )
}
