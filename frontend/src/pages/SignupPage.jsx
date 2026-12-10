import { useState } from 'react'
import { Eye, EyeOff, KeyRound, Mail, MoveRight, UserRound } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { getApiMessage, signup as signupRequest } from '../app/authApi'
import AuthLayout from '../components/layout/AuthLayout'
import Button from '../components/common/Button'
import { TextField } from '../components/common/Field'

export default function SignupPage() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [errors, setErrors] = useState({})
  const [notice, setNotice] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const sideContent = (
    <>
      <div className="auth-hero-copy">
        <h1>Start your exam preparation with ExamPrep AI</h1>
        <p>
          Create a local account, choose your subject and explore a guided revision workflow built
          for SPPU engineering students.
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
      <div className="feature-row">
        <span className="feature-item">
          <span className="feature-icon"><UserRound size={14} /></span>
          Student friendly
        </span>
        <span className="feature-item">
          <span className="feature-icon"><KeyRound size={14} /></span>
          Local account
        </span>
      </div>
    </>
  )

  const update = (field) => (event) => {
    setForm((current) => ({ ...current, [field]: event.target.value }))
  }

  const submit = async (event) => {
    event.preventDefault()
    if (submitting) return

    const nextErrors = {}
    if (!form.name.trim()) nextErrors.name = 'Full name is required.'
    if (!form.email.trim()) nextErrors.email = 'Email ID is required.'
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) nextErrors.email = 'Enter a valid email ID.'
    if (!form.password) nextErrors.password = 'Password is required.'
    else if (form.password.length < 6) nextErrors.password = 'Password must be at least 6 characters.'
    else if (new TextEncoder().encode(form.password).length > 72) nextErrors.password = 'Password must be at most 72 bytes.'
    if (!form.confirm) nextErrors.confirm = 'Confirm your password.'
    else if (form.confirm !== form.password) nextErrors.confirm = 'Passwords do not match.'
    setErrors(nextErrors)
    if (Object.keys(nextErrors).length > 0) return

    setSubmitting(true)
    setNotice('')
    try {
      await signupRequest({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        confirmPassword: form.confirm,
      })
      navigate('/login', {
        replace: true,
        state: { registeredEmail: form.email.trim() },
      })
    } catch (error) {
      setNotice(getApiMessage(error, 'Unable to create the account. Please try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  const passwordToggle = (
    <button
      type="button"
      className="password-toggle"
      aria-label={showPassword ? 'Hide password' : 'Show password'}
      onClick={() => setShowPassword((visible) => !visible)}
    >
      {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
    </button>
  )

  return (
    <AuthLayout panelClassName="auth-panel-students" sideContent={sideContent} formTitle="Create Your Account" formSubtitle="Create a local account to continue." backTo="/login">
      <form className="auth-form" onSubmit={submit} noValidate>
        <TextField
          label="Full Name"
          placeholder="Your full name"
          icon={UserRound}
          value={form.name}
          onChange={update('name')}
          error={errors.name}
          autoComplete="name"
          maxLength={100}
        />
        <TextField
          label="Email ID"
          type="email"
          placeholder="you@example.com"
          icon={Mail}
          value={form.email}
          onChange={update('email')}
          error={errors.email}
          autoComplete="email"
          maxLength={254}
        />
        <TextField
          label="Password"
          type={showPassword ? 'text' : 'password'}
          placeholder="Create a password"
          icon={KeyRound}
          value={form.password}
          onChange={update('password')}
          error={errors.password}
          autoComplete="new-password"
          maxLength={72}
          trailing={passwordToggle}
        />
        <TextField
          label="Confirm Password"
          type={showPassword ? 'text' : 'password'}
          placeholder="Repeat your password"
          icon={KeyRound}
          value={form.confirm}
          onChange={update('confirm')}
          error={errors.confirm}
          autoComplete="new-password"
          maxLength={72}
        />
        {notice && <p className="notice-text notice-error" role="alert">{notice}</p>}
        <Button type="submit" block disabled={submitting}>
          {submitting ? 'Creating account...' : <>Sign Up <MoveRight size={16} /></>}
        </Button>
        <p className="auth-footer">
          Already have an account? <Link to="/login">Login</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
