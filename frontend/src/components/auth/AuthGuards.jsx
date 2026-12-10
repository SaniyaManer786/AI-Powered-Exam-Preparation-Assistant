import { Navigate, useLocation } from 'react-router-dom'
import { useExamPrep } from '../../context/useExamPrep'
import Brand from '../common/Brand'

function SessionLoading() {
  return (
    <div className="session-loading">
      <Brand />
      <p>Checking your session...</p>
    </div>
  )
}

export function ProtectedRoute({ children }) {
  const { authStatus, isAuthenticated } = useExamPrep()
  const location = useLocation()

  if (authStatus === 'loading') return <SessionLoading />
  if (!isAuthenticated) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}

export function PublicOnlyRoute({ children }) {
  const { authStatus, isAuthenticated } = useExamPrep()
  const location = useLocation()

  if (authStatus === 'loading') return <SessionLoading />
  if (isAuthenticated) {
    const requestedPath = location.state?.from?.pathname
    return <Navigate to={requestedPath || '/academic-details'} replace />
  }
  return children
}
