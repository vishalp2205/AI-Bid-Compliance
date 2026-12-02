/** Route table. Authenticated routes sit behind <RequireAuth>. */
import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import RequireAuth from './auth/RequireAuth'
import Dashboard from './pages/Dashboard'
import Landing from './pages/Landing'
import Login from './pages/Login'
import NotFound from './pages/NotFound'
import Bids from './pages/Bids'
import BidDetail from './pages/BidDetail'
import AuditLog from './pages/AuditLog'
import Placeholder from './pages/Placeholder'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Landing />} />
        <Route path="login" element={<Login />} />

        <Route
          path="dashboard"
          element={
            <RequireAuth>
              <Dashboard />
            </RequireAuth>
          }
        />
        <Route
          path="tenders"
          element={
            <RequireAuth>
              <Placeholder
                title="Tenders"
                description="The tender list, NIT upload with automatic requirement extraction, and the requirement editor don't have a screen here yet."
              />
            </RequireAuth>
          }
        />
        <Route
          path="bids"
          element={
            <RequireAuth>
              <Bids />
            </RequireAuth>
          }
        />
        <Route
          path="bids/:bidId"
          element={
            <RequireAuth>
              <BidDetail />
            </RequireAuth>
          }
        />
        <Route
          path="audit"
          element={
            <RequireAuth>
              <AuditLog />
            </RequireAuth>
          }
        />

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
