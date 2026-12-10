import { useState } from 'react'
import { ChevronDown, Home, LogOut } from 'lucide-react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useExamPrep } from '../../context/useExamPrep'
import Brand from '../common/Brand'
import WorkflowStepper from '../common/WorkflowStepper'

export default function AppLayout() {
  const { user, logout } = useExamPrep()
  const [menuOpen, setMenuOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const navigate = useNavigate()
  const location = useLocation()
  const isGenerating = location.pathname === '/generating-answers'
  const isQuestionPage = location.pathname === '/questions'
  const isSelectQuestionsPage = location.pathname === '/select-questions'
  const isAnswersPreviewPage = location.pathname === '/answers-preview'
  const isPdfPreviewPage = location.pathname === '/pdf-preview'
  const isFixedLayout = isSelectQuestionsPage || isAnswersPreviewPage || isPdfPreviewPage
  const mainClasses = [
    'app-main',
    isQuestionPage ? 'app-main-questions' : '',
    isSelectQuestionsPage ? 'app-main-select-questions' : '',
    isAnswersPreviewPage ? 'app-main-answers' : '',
    isPdfPreviewPage ? 'app-main-pdf' : '',
  ]
    .filter(Boolean)
    .join(' ')
  const initial = (user.name || 'Student').trim().charAt(0).toUpperCase()

  const signOut = async () => {
    if (signingOut) return
    setSigningOut(true)
    try {
      await logout()
    } finally {
      setSigningOut(false)
      navigate('/login', { replace: true })
    }
  }

  return (
    <div className={`app-layout${isFixedLayout ? ' app-layout-fixed' : ''}`}>
      <header className="app-header">
        <div className="app-header-inner">
          {isGenerating ? (
            <span className="brand-link-static" title="Navigation is paused while answers are generating">
              <Brand compact />
            </span>
          ) : (
            <Link to="/academic-details" aria-label="ExamPrep AI home" onClick={() => setMenuOpen(false)}>
              <Brand compact />
            </Link>
          )}
          <div className="header-actions">
            {isGenerating ? (
              <span className="icon-button is-disabled" aria-disabled="true" title="Navigation is paused while answers are generating">
                <Home size={16} />
              </span>
            ) : (
              <Link
                to="/academic-details"
                className="icon-button"
                aria-label="Go to dashboard"
                onClick={() => setMenuOpen(false)}
              >
                <Home size={16} />
              </Link>
            )}
            {isGenerating ? (
              <span className="header-user-static">
                <span className="avatar">{initial}</span>
                <span className="user-name">{user.name || 'Student'}</span>
              </span>
            ) : (
              <div className="user-menu-wrap">
                <button
                  type="button"
                  className="user-button"
                  aria-expanded={menuOpen}
                  aria-label="User menu"
                  onClick={() => setMenuOpen((open) => !open)}
                >
                  <span className="avatar">{initial}</span>
                  <span className="user-name">{user.name || 'Student'}</span>
                  <ChevronDown size={14} color="var(--color-muted)" />
                </button>
                {menuOpen && (
                  <div className="user-menu">
                    <p>{user.email || 'Local account'}</p>
                    <button type="button" onClick={signOut} disabled={signingOut}>
                      <LogOut size={13} style={{ marginRight: 8 }} />
                      {signingOut ? 'Signing out...' : 'Sign out'}
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </header>
      <WorkflowStepper />
      <main className={mainClasses}>
        <Outlet />
      </main>
    </div>
  )
}
