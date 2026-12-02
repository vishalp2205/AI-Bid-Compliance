/**
 * Axios instance used by every request in the app.
 *
 * One place attaches the bearer token, one place handles a 401. Components
 * never touch localStorage or headers themselves.
 */
import axios from 'axios'

const TOKEN_KEY = 'codestrix.token'

/** Reading storage can throw (private mode, blocked site data) -- never let it. */
export function readToken() {
  try {
    return window.localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function writeToken(token) {
  try {
    if (token) window.localStorage.setItem(TOKEN_KEY, token)
    else window.localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* storage unavailable: the session simply lasts until reload */
  }
}

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = readToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

/** Callback registered by AuthContext so a 401 can clear the session once. */
let onUnauthorized = null
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn
}

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      writeToken(null)
      if (onUnauthorized) onUnauthorized()
    }
    return Promise.reject(error)
  },
)

/** Turn any axios failure into a sentence a person can act on. */
export function describeError(error) {
  if (!error) return 'Something went wrong.'
  if (error.code === 'ECONNABORTED') return 'The request timed out. Please try again.'
  if (!error.response) {
    return 'Cannot reach the server. Check that the API is running on port 8000.'
  }
  const detail = error.response.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  return `Request failed (HTTP ${error.response.status}).`
}

export const endpoints = {
  login: '/api/v1/auth/login',
  me: '/api/v1/auth/me',
  demoCredentials: '/api/v1/auth/demo-credentials',
  health: '/health',
}
