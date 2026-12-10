import { useState } from 'react'
import { Download, Eye, EyeOff, KeyRound, Mail, MoveRight, Search, Sparkles } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { getApiMessage } from '../app/authApi'
import AuthLayout from '../components/layout/AuthLayout'
import Button from '../components/common/Button'
import { TextField } from '../components/common/Field'
import { useExamPrep } from '../context/useExamPrep'

export default function LoginPage() {
  const { login, setAuthReturnPath } = useExamPrep()
  const navigate = useNavigate()
  const location = useLocation()
  const registeredEmail = location.state?.registeredEmail ?? ''
  const [email, setEmail] = useState(registeredEmail)
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [remember, setRemember] = useState(false)
  const [notice, setNotice] = useState(
    registeredEmail ? 'Account created. Please log in with your password.' : '',
  )
  const [noticeTone, setNoticeTone] = useState('success')
  const [errors, setErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)

  const sideContent = (
    <>
      <div className="auth-hero-copy">
        <h1>AI-Powered Exam Preparation Assistant</h1>
        <p>
          Analyse SPPU previous-year papers, review important questions and generate mark-oriented
          model answers for focused revision.
        </p>
      </div>
      <div className="auth-illustration">
        <img
          className="auth-students-photo"
          src="/images/college-students-studying.png"
          alt="College students studying together"
          width="1672"
          height="941"
          loading="eager"
          decoding="async"
        />
      </div>
      <div className="feature-row feature-row-login">
        <span className="feature-item">
          <span className="feature-icon"><Search size={14} /></span>
          PYQ Analysis
        </span>
        <span className="feature-item">
          <span className="feature-icon"><Sparkles size={14} /></span>
          RAG Answers
        </span>
        <span className="feature-item">
          <span className="feature-icon"><Download size={14} /></span>
          Download PDF
        </span>
      </div>
    </>
  )

  const showNotice = (message, tone = 'info') => {
    setNotice(message)
    setNoticeTone(tone)
  }

  const submit = async (event) => {
    event.preventDefault()
    if (submitting) return

    const nextErrors = {}
    if (!email.trim()) nextErrors.email = 'Email ID is required.'
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) nextErrors.email = 'Enter a valid email ID.'
    if (!password) nextErrors.password = 'Password is required.'
    else if (password.length < 6) nextErrors.password = 'Password must be at least 6 characters.'
    setErrors(nextErrors)
    if (Object.keys(nextErrors).length > 0) return

    setSubmitting(true)
    showNotice('')
    try {
      const targetPath = location.state?.from?.pathname || '/academic-details'
      await login({
        email: email.trim(),
        password,
        remember,
      })
      setAuthReturnPath(targetPath)
      navigate(targetPath, { replace: true })
    } catch (error) {
      showNotice(getApiMessage(error, 'Unable to sign in. Please try again.'), 'error')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout panelClassName="auth-panel-students auth-panel-login" sideContent={sideContent} formTitle="Login to Your Account" formSubtitle="Welcome back! Please enter your details.">
      <form className="auth-form" onSubmit={submit} noValidate>
        <TextField
          label="Email ID"
          type="email"
          placeholder="you@example.com"
          icon={Mail}
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={errors.email}
          autoComplete="email"
          maxLength={254}
        />
        <TextField
          label="Password"
          type={showPassword ? 'text' : 'password'}
          placeholder="Enter your password"
          icon={KeyRound}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={errors.password}
          autoComplete="current-password"
          maxLength={72}
          trailing={
            <button
              type="button"
              className="password-toggle"
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              onClick={() => setShowPassword((visible) => !visible)}
            >
              {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
            </button>
          }
        />
        <div className="checkbox-row">
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
            />
            Remember me
          </label>
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => showNotice('Email-based password recovery will be available after email service integration.', 'info')}
          >
            Forgot password?
          </button>
        </div>
        {notice && (
          <p
            className={`notice-text notice-${noticeTone}`}
            role={noticeTone === 'error' ? 'alert' : 'status'}
          >
            {notice}
          </p>
        )}
        <Button type="submit" block disabled={submitting}>
          {submitting ? 'Signing in...' : <>Login <MoveRight size={16} /></>}
        </Button>
        <p className="auth-footer">
          Don&apos;t have an account? <Link to="/signup">Sign Up</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
