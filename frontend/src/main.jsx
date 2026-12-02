import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, HashRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './App'
import { AuthProvider } from './auth/AuthContext'
import { I18nProvider } from './i18n'
import { installMockApi } from './preview/mockApi'
import './index.css'

/**
 * Preview mode (VITE_PREVIEW=1) produces a self-contained static bundle that
 * answers its own API calls, for sharing the interface with someone who has
 * nothing running. It also uses a hash router, because a static host has no
 * server-side rewrite to fall back on.
 */
const isPreview = import.meta.env.VITE_PREVIEW === '1'
const Router = isPreview ? HashRouter : BrowserRouter

if (isPreview) {
  installMockApi()
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 30_000,
    },
  },
})

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <Router>
          <AuthProvider>
            <App />
          </AuthProvider>
        </Router>
      </I18nProvider>
    </QueryClientProvider>
  </StrictMode>,
)
