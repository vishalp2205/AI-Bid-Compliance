/**
 * Preview mode.
 *
 * Builds an entirely static bundle that answers its own API calls, so the
 * interface can be shared with a teammate or a judge who has nothing running.
 * Enabled only when VITE_PREVIEW=1 at build time:
 *
 *     npm run build:preview
 *
 * The responses below mirror the real API's shapes exactly and are drawn from
 * the same synthetic seed data. installMockApi() is only ever called when the
 * preview flag is set, so a normal build never swaps the transport, and
 * nothing here talks to a network.
 */
import { api } from '../api/client'

const PORTAL_NOTICE =
  'Government portal responses in this deployment are SIMULATED. No live connection is made ' +
  'to GeM, GSTN, Udyam, Income Tax, MCA21, EPFO, ESIC, DigiLocker, BIS, Startup India or NSIC. ' +
  'Production use requires official API access arranged through the procuring organisation.'

const USERS = {
  'officer@demo.codestrix.in': {
    id: 'preview-officer',
    email: 'officer@demo.codestrix.in',
    full_name: 'R. Meenakshi Sundaram',
    role: 'officer',
    designation: 'Deputy Manager (Materials)',
    organisation: 'Chennai Petroleum Corporation Limited',
    is_active: true,
  },
  'admin@demo.codestrix.in': {
    id: 'preview-admin',
    email: 'admin@demo.codestrix.in',
    full_name: 'S. Anand Krishnan',
    role: 'admin',
    designation: 'Senior Manager (Systems)',
    organisation: 'Chennai Petroleum Corporation Limited',
    is_active: true,
  },
  'viewer@demo.codestrix.in': {
    id: 'preview-viewer',
    email: 'viewer@demo.codestrix.in',
    full_name: 'P. Lakshmi Narayanan',
    role: 'viewer',
    designation: 'Internal Audit',
    organisation: 'Chennai Petroleum Corporation Limited',
    is_active: true,
  },
}

const DEMO_PASSWORD = 'Demo@2026'

/** Tokens are just the email, base64-encoded. Preview mode signs nothing. */
const encodeToken = (email) => `preview.${btoa(email)}`
const decodeToken = (token) => {
  try {
    return atob(String(token).replace(/^preview\./, ''))
  } catch {
    return null
  }
}

function ok(config, data, status = 200) {
  return { data, status, statusText: 'OK', headers: {}, config }
}

function fail(config, status, detail) {
  const error = new Error(detail)
  error.response = { data: { detail }, status, statusText: 'Error', headers: {}, config }
  error.config = config
  error.isAxiosError = true
  return Promise.reject(error)
}

const ROUTES = [
  {
    method: 'get',
    match: (url) => url.endsWith('/health'),
    handle: (config) =>
      ok(config, {
        status: 'ok',
        app: 'Bid Compliance Verification Platform',
        environment: 'preview',
        version: '0.1.0-phase1',
        portal_mode: 'mock',
        portal_data_notice: PORTAL_NOTICE,
        server_time: new Date().toISOString(),
      }),
  },
  {
    method: 'get',
    match: (url) => url.endsWith('/auth/demo-credentials'),
    handle: (config) =>
      ok(config, [
        { label: 'Procurement Officer', email: 'officer@demo.codestrix.in', password: DEMO_PASSWORD, role: 'officer' },
        { label: 'Administrator', email: 'admin@demo.codestrix.in', password: DEMO_PASSWORD, role: 'admin' },
        { label: 'Auditor (read-only)', email: 'viewer@demo.codestrix.in', password: DEMO_PASSWORD, role: 'viewer' },
      ]),
  },
  {
    method: 'post',
    match: (url) => url.endsWith('/auth/login'),
    handle: (config) => {
      const body = JSON.parse(config.data || '{}')
      const user = USERS[String(body.email || '').toLowerCase()]
      if (!user || body.password !== DEMO_PASSWORD) {
        return fail(config, 401, 'Incorrect email or password.')
      }
      return ok(config, {
        access_token: encodeToken(user.email),
        token_type: 'bearer',
        expires_in_seconds: 28800,
        user,
      })
    },
  },
  {
    method: 'get',
    match: (url) => url.endsWith('/auth/me'),
    handle: (config) => {
      const header = config.headers?.Authorization || config.headers?.authorization
      const email = header ? decodeToken(String(header).replace(/^Bearer /, '')) : null
      const user = email ? USERS[email] : null
      if (!user) return fail(config, 401, 'Could not validate credentials.')
      return ok(config, user)
    },
  },
]

/** Replace the axios transport. Nothing leaves the page after this runs. */
export function installMockApi() {
  api.defaults.adapter = async (config) => {
    // A short delay keeps the loading skeletons visible, as they are in the
    // real application. Without it every state flashes past.
    await new Promise((resolve) => setTimeout(resolve, 260))

    const url = config.url || ''
    const method = (config.method || 'get').toLowerCase()
    const route = ROUTES.find((r) => r.method === method && r.match(url))

    if (!route) {
      return fail(config, 404, `This endpoint is not available in the static preview (${method.toUpperCase()} ${url}).`)
    }
    return route.handle(config)
  }
}
