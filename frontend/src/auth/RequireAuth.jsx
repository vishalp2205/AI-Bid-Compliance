/** Route guard. Sends unauthenticated visitors to the login page. */
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './AuthContext'
import { PageSkeleton } from '../components/States'

export default function RequireAuth({ children, roles }) {
  const { isAuthenticated, loading, user } = useAuth()
  const location = useLocation()

  if (loading) return <PageSkeleton label="Restoring your session" />

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  if (roles && !roles.includes(user.role)) {
    return (
      <div className="container-gov py-12">
        <div className="panel border-l-4 border-l-gov-red p-6">
          <h1 className="mb-2 text-xl font-semibold text-gov-navy">Access not permitted</h1>
          <p className="text-gov-grey">
            This page requires one of these roles: {roles.join(', ')}. You are signed in as{' '}
            <strong>{user.role}</strong>.
          </p>
        </div>
      </div>
    )
  }

  return children
}
