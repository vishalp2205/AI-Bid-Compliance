/**
 * Departmental masthead and primary navigation.
 *
 * No Government of India emblem, no GeM or CPCL logo, no ministry seal -- the
 * mark is a neutral CodeStrix device. The visual grammar is matched; the
 * trademarks are not used.
 */
import { NavLink, Link } from 'react-router-dom'
import { LogOut, ShieldCheck, UserCircle2 } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { useI18n } from '../i18n'

function NavItem({ to, children }) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        `border-b-4 px-3 py-2.5 text-sm font-semibold transition-colors ${
          isActive
            ? 'border-gov-saffron bg-white/10 text-white'
            : 'border-transparent text-white/90 hover:bg-white/10 hover:text-white'
        }`
      }
    >
      {children}
    </NavLink>
  )
}

export default function Masthead() {
  const { t } = useI18n()
  const { user, isAuthenticated, logout } = useAuth()

  return (
    <header>
      {/* Identity band */}
      <div className="border-b border-gov-line bg-white">
        <div className="container-gov flex items-center justify-between gap-4 py-3">
          <Link to="/" className="flex items-center gap-3">
            <span
              aria-hidden="true"
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded border-2 border-gov-navy text-gov-navy"
            >
              <ShieldCheck size={24} />
            </span>
            <span>
              <span className="block text-[11px] uppercase tracking-wide text-gov-grey">
                {t('org.ministry')} · {t('org.unit')}
              </span>
              <span className="block text-lg font-semibold leading-tight text-gov-navy">
                {t('app.name')}
              </span>
            </span>
          </Link>

          <div className="hidden items-center gap-3 text-right md:flex">
            {isAuthenticated ? (
              <>
                <span className="text-sm">
                  <span className="block font-semibold text-gov-navy">{user.full_name}</span>
                  <span className="block text-xs text-gov-grey">
                    {user.designation} · {user.role}
                  </span>
                </span>
                <button type="button" className="btn-secondary" onClick={logout}>
                  <LogOut size={16} aria-hidden="true" />
                  {t('nav.signout')}
                </button>
              </>
            ) : (
              <Link to="/login" className="btn-primary">
                <UserCircle2 size={16} aria-hidden="true" />
                {t('nav.signin')}
              </Link>
            )}
          </div>
        </div>
      </div>

      {/* Primary navigation */}
      <nav aria-label="Primary" className="bg-gov-navy">
        <div className="container-gov flex flex-wrap items-center gap-1">
          <NavItem to="/">{t('nav.home')}</NavItem>
          {isAuthenticated && (
            <>
              <NavItem to="/dashboard">{t('nav.dashboard')}</NavItem>
              <NavItem to="/tenders">{t('nav.tenders')}</NavItem>
              <NavItem to="/bids">{t('nav.bids')}</NavItem>
              <NavItem to="/audit">{t('nav.audit')}</NavItem>
            </>
          )}
        </div>
      </nav>
    </header>
  )
}
