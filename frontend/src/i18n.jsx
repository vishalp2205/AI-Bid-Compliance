/**
 * Minimal two-language dictionary (English / Hindi).
 *
 * Deliberately not a full i18n library: the chrome, the landing page and the
 * status vocabulary are translated, which is what a GIGW-aligned bilingual
 * portal needs, without adding a dependency and a build step. Anything not
 * present in the Hindi table falls back to English rather than showing a key.
 */
import { createContext, useCallback, useContext, useMemo, useState } from 'react'

const STRINGS = {
  en: {
    'lang.name': 'English',
    'skip': 'Skip to main content',
    'a11y.fontSize': 'Text size',
    'a11y.decrease': 'Decrease text size',
    'a11y.normal': 'Normal text size',
    'a11y.increase': 'Increase text size',
    'a11y.contrast': 'High contrast',
    'org.ministry': 'Ministry of Petroleum and Natural Gas',
    'org.unit': 'Chennai Petroleum Corporation Limited',
    'app.name': 'Bid Compliance Verification Platform',
    'app.tagline':
      'Automated verification of bidder eligibility and statutory compliance, with the final decision resting with the Procurement Officer.',
    'nav.home': 'Home',
    'nav.dashboard': 'Dashboard',
    'nav.tenders': 'Tenders',
    'nav.bids': 'Bids',
    'nav.audit': 'Audit Trail',
    'nav.signin': 'Sign in',
    'nav.signout': 'Sign out',
    'landing.whatWeVerify': 'What gets verified',
    'landing.workflow': 'How a bid is processed',
    'landing.cta': 'Sign in to the officer console',
    'login.title': 'Sign in',
    'login.email': 'Email address',
    'login.password': 'Password',
    'login.submit': 'Sign in',
    'login.demoHeading': 'Demonstration accounts',
    'login.demoNote': 'These accounts exist only in this prototype.',
    'disclaimer.simulated':
      'Government portal responses in this prototype are simulated. No live connection is made to any government system.',
    'disclaimer.notOfficial':
      'Prototype developed for Smart India Hackathon 2026. Not an official Government of India system.',
    'status.verified': 'Verified',
    'status.not_verified': 'Not verified',
    'status.mismatch': 'Mismatch',
    'status.expired': 'Expired',
    'status.missing': 'Missing',
    'status.not_applicable': 'Not applicable',
    'status.needs_review': 'Needs review',
    'status.portal_unavailable': 'Portal unavailable',
    'risk.low': 'Low',
    'risk.medium': 'Medium',
    'risk.high': 'High',
    'risk.critical': 'Critical',
  },
  hi: {
    'lang.name': 'हिंदी',
    'skip': 'मुख्य विषय पर जाएँ',
    'a11y.fontSize': 'अक्षर का आकार',
    'a11y.decrease': 'अक्षर का आकार घटाएँ',
    'a11y.normal': 'सामान्य आकार',
    'a11y.increase': 'अक्षर का आकार बढ़ाएँ',
    'a11y.contrast': 'उच्च कंट्रास्ट',
    'org.ministry': 'पेट्रोलियम और प्राकृतिक गैस मंत्रालय',
    'org.unit': 'चेन्नई पेट्रोलियम कॉर्पोरेशन लिमिटेड',
    'app.name': 'बोली अनुपालन सत्यापन मंच',
    'app.tagline':
      'बोलीदाता की पात्रता और सांविधिक अनुपालन का स्वचालित सत्यापन; अंतिम निर्णय क्रय अधिकारी का ही रहेगा।',
    'nav.home': 'मुख पृष्ठ',
    'nav.dashboard': 'डैशबोर्ड',
    'nav.tenders': 'निविदाएँ',
    'nav.bids': 'बोलियाँ',
    'nav.audit': 'लेखा परीक्षा विवरण',
    'nav.signin': 'साइन इन',
    'nav.signout': 'साइन आउट',
    'landing.whatWeVerify': 'क्या सत्यापित किया जाता है',
    'landing.workflow': 'बोली की प्रक्रिया',
    'landing.cta': 'अधिकारी कंसोल में साइन इन करें',
    'login.title': 'साइन इन',
    'login.email': 'ईमेल पता',
    'login.password': 'पासवर्ड',
    'login.submit': 'साइन इन',
    'login.demoHeading': 'प्रदर्शन खाते',
    'login.demoNote': 'ये खाते केवल इस प्रोटोटाइप में हैं।',
    'disclaimer.simulated':
      'इस प्रोटोटाइप में सरकारी पोर्टल की प्रतिक्रियाएँ अनुरूपित (simulated) हैं। किसी भी सरकारी प्रणाली से वास्तविक संपर्क नहीं किया जाता।',
    'disclaimer.notOfficial':
      'स्मार्ट इंडिया हैकथॉन 2026 हेतु विकसित प्रोटोटाइप। यह भारत सरकार की आधिकारिक प्रणाली नहीं है।',
    'status.verified': 'सत्यापित',
    'status.not_verified': 'असत्यापित',
    'status.mismatch': 'बेमेल',
    'status.expired': 'समाप्त',
    'status.missing': 'अनुपलब्ध',
    'status.not_applicable': 'लागू नहीं',
    'status.needs_review': 'समीक्षा आवश्यक',
    'status.portal_unavailable': 'पोर्टल अनुपलब्ध',
    'risk.low': 'निम्न',
    'risk.medium': 'मध्यम',
    'risk.high': 'उच्च',
    'risk.critical': 'गंभीर',
  },
}

const I18nContext = createContext(null)

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(() => {
    try {
      return window.localStorage.getItem('codestrix.lang') || 'en'
    } catch {
      return 'en'
    }
  })

  const changeLang = useCallback((next) => {
    setLang(next)
    document.documentElement.lang = next
    try {
      window.localStorage.setItem('codestrix.lang', next)
    } catch {
      /* ignore */
    }
  }, [])

  const t = useCallback(
    (key) => STRINGS[lang]?.[key] ?? STRINGS.en[key] ?? key,
    [lang],
  )

  const value = useMemo(() => ({ lang, setLang: changeLang, t }), [lang, changeLang, t])
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n() {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used inside <I18nProvider>')
  return ctx
}
