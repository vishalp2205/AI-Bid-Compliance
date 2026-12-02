/**
 * Authentication state for the whole app.
 *
 * Holds the signed-in user, exposes login/logout, and restores the session on
 * reload by calling /auth/me with the stored token.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, endpoints, readToken, setUnauthorizedHandler, writeToken } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const logout = useCallback(() => {
    writeToken(null)
    setUser(null)
  }, [])

  // A 401 from anywhere in the app clears the session exactly once.
  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null))
    return () => setUnauthorizedHandler(null)
  }, [])

  // Restore the session on first load.
  useEffect(() => {
    let cancelled = false
    async function restore() {
      if (!readToken()) {
        setLoading(false)
        return
      }
      try {
        const { data } = await api.get(endpoints.me)
        if (!cancelled) setUser(data)
      } catch {
        writeToken(null)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    restore()
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (email, password) => {
    const { data } = await api.post(endpoints.login, { email, password })
    writeToken(data.access_token)
    setUser(data.user)
    return data.user
  }, [])

  const value = useMemo(
    () => ({
      user,
      loading,
      login,
      logout,
      isAuthenticated: Boolean(user),
      // Viewers can read everything but cannot override a check or decide.
      canDecide: user?.role === 'officer' || user?.role === 'admin',
      isAdmin: user?.role === 'admin',
    }),
    [user, loading, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
