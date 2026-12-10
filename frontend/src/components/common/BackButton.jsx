import { ArrowLeft } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

export default function BackButton({ to, label = 'Back', onClick, disabled = false, title }) {
  const navigate = useNavigate()

  const handleClick = () => {
    if (disabled) return
    if (onClick) {
      onClick()
      return
    }
    if (to) navigate(to)
  }

  return (
    <button
      type="button"
      className="back-button"
      onClick={handleClick}
      disabled={disabled}
      aria-disabled={disabled}
      title={title}
    >
      <ArrowLeft size={15} />
      {label}
    </button>
  )
}
