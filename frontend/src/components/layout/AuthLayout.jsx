import BackButton from '../common/BackButton'
import Brand from '../common/Brand'

export default function AuthLayout({ children, sideContent, formTitle, formSubtitle, backTo, panelClassName = '' }) {
  return (
    <div className="auth-shell">
      <div className={`auth-panel${panelClassName ? ` ${panelClassName}` : ''}`}>
        <div className="auth-brand-side">
          <div className="auth-brand">
            <Brand />
          </div>
          {sideContent}
        </div>
        <div className="auth-form-side">
          {backTo && (
            <div className="auth-back-row">
              <BackButton to={backTo} />
            </div>
          )}
          <div className="auth-card">
            <h2>{formTitle}</h2>
            {formSubtitle && <p className="subtitle">{formSubtitle}</p>}
            {children}
          </div>
        </div>
      </div>
    </div>
  )
}
