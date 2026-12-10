export default function ProgressBar({ value, label = 'Progress' }) {
  const safeValue = Math.max(0, Math.min(100, Math.round(value)))
  return (
    <div className="progress-block">
      <div className="progress-label">
        <span>{label}</span>
        <span>{safeValue}%</span>
      </div>
      <div
        className="progress-track"
        role="progressbar"
        aria-label={label}
        aria-valuenow={safeValue}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className="progress-fill" style={{ width: `${safeValue}%` }} />
      </div>
    </div>
  )
}
