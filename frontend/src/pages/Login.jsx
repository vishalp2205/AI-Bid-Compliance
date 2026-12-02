/**
 * Sign-in page.
 *
 * Demo credentials are fetched from the API and displayed as one-click fill
 * buttons -- the judges should never have to be handed a password on paper.
 * The endpoint refuses to serve them when ENVIRONMENT=production.
 */
import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { KeyRound, LogIn } from 'lucide-react'
import { api, describeError, endpoints } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { ErrorState } from '../components/States'
import { useI18n } from '../i18n'

export default function Login() {
  const { t } = useI18n()
  const { login, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [demoAccounts, setDemoAccounts] = useState([])

  const from = location.state?.from || '/dashboard'

  useEffect(() => {
    if (isAuthenticated) navigate(from, { replace: true })
  }, [isAuthenticated, from, navigate])

  useEffect(() => {
    api
      .get(endpoints.demoCredentials)
      .then(({ data }) => setDemoAccounts(data))
      .catch(() => setDemoAccounts([]))   // absent in production; not an error
  }, [])

  async function handleSubmit(event) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await login(email.trim(), password)
      navigate(from, { replace: true })
    } catch (err) {
      setError(describeError(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="container-gov grid gap-8 py-10 md:grid-cols-2 md:items-start">
      {/* Sign-in form */}
      <section className="panel">
        <div className="panel-header">
          <h1 className="panel-title">{t('login.title')}</h1>
          <KeyRound size={18} className="text-gov-navy" aria-hidden="true" />
        </div>

        <form className="space-y-4 p-5" onSubmit={handleSubmit} noValidate>
          {error && <ErrorState title="Sign-in failed" message={error} />}

          <div>
            <label className="field-label" htmlFor="email">{t('login.email')}</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="username"
              required
              className="field-input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="password">{t('login.password')}</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              className="field-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          <button type="submit" className="btn-primary w-full" disabled={submitting}>
            <LogIn size={16} aria-hidden="true" />
            {submitting ? 'Signing in…' : t('login.submit')}
          </button>
        </form>
      </section>

      {/* Demo accounts */}
      {demoAccounts.length > 0 && (
        <section className="panel">
          <div className="panel-header">
            <h2 className="panel-title">{t('login.demoHeading')}</h2>
          </div>
          <div className="p-5">
            <p className="mb-4 text-sm text-gov-grey">{t('login.demoNote')}</p>
            <table className="table-gov">
              <caption className="sr-only">Demonstration accounts and their roles</caption>
              <thead>
                <tr>
                  <th scope="col">Role</th>
                  <th scope="col">Email</th>
                  <th scope="col"><span className="sr-only">Action</span></th>
                </tr>
              </thead>
              <tbody>
                {demoAccounts.map((account) => (
                  <tr key={account.email}>
                    <td className="font-semibold text-gov-navy">{account.label}</td>
                    <td className="tabular">{account.email}</td>
                    <td>
                      <button
                        type="button"
                        className="btn-secondary py-1 text-xs"
                        onClick={() => {
                          setEmail(account.email)
                          setPassword(account.password)
                        }}
                      >
                        Fill
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}
