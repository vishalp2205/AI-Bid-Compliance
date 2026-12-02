/**
 * The thin bar above the masthead, following the pattern used across Indian
 * government portals: skip link, text resize, high-contrast toggle, language.
 *
 * Text resize works by scaling the root font size, so the entire layout grows
 * with it -- the page stays usable at 200%, which WCAG 1.4.4 requires.
 */
import { Contrast } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useI18n } from '../i18n'

const SCALES = { small: 0.875, normal: 1, large: 1.25 }

function readStored(key, fallback) {
  try {
    return window.localStorage.getItem(key) || fallback
  } catch {
    return fallback
  }
}

export default function UtilityBar() {
  const { t, lang, setLang } = useI18n()
  const [size, setSize] = useState(() => readStored('codestrix.textSize', 'normal'))
  const [highContrast, setHighContrast] = useState(
    () => readStored('codestrix.contrast', 'normal') === 'high',
  )

  useEffect(() => {
    document.documentElement.style.setProperty('--font-scale', String(SCALES[size] ?? 1))
    try {
      window.localStorage.setItem('codestrix.textSize', size)
    } catch { /* ignore */ }
  }, [size])

  useEffect(() => {
    document.documentElement.dataset.contrast = highContrast ? 'high' : 'normal'
    try {
      window.localStorage.setItem('codestrix.contrast', highContrast ? 'high' : 'normal')
    } catch { /* ignore */ }
  }, [highContrast])

  const sizeButton = (key, label, text) => (
    <button
      type="button"
      onClick={() => setSize(key)}
      aria-pressed={size === key}
      aria-label={label}
      className={`px-1.5 py-0.5 ${size === key ? 'font-bold underline' : 'hover:underline'}`}
    >
      {text}
    </button>
  )

  return (
    <div className="border-b border-gov-line bg-gov-bg-alt text-xs text-gov-grey">
      <div className="container-gov flex flex-wrap items-center justify-between gap-2 py-1.5">
        <a href="#main" className="skip-link">
          {t('skip')}
        </a>

        <p className="hidden sm:block">{t('org.ministry')}</p>

        <div className="flex items-center gap-4">
          <div className="flex items-center gap-1" role="group" aria-label={t('a11y.fontSize')}>
            {sizeButton('small', t('a11y.decrease'), 'A-')}
            {sizeButton('normal', t('a11y.normal'), 'A')}
            {sizeButton('large', t('a11y.increase'), 'A+')}
          </div>

          <button
            type="button"
            onClick={() => setHighContrast((v) => !v)}
            aria-pressed={highContrast}
            className="flex items-center gap-1 hover:underline"
          >
            <Contrast size={14} aria-hidden="true" />
            {t('a11y.contrast')}
          </button>

          <div className="flex items-center gap-1" role="group" aria-label="Language">
            <button
              type="button"
              onClick={() => setLang('en')}
              aria-pressed={lang === 'en'}
              className={lang === 'en' ? 'font-bold underline' : 'hover:underline'}
            >
              English
            </button>
            <span aria-hidden="true">|</span>
            <button
              type="button"
              lang="hi"
              onClick={() => setLang('hi')}
              aria-pressed={lang === 'hi'}
              className={lang === 'hi' ? 'font-bold underline' : 'hover:underline'}
            >
              हिंदी
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
