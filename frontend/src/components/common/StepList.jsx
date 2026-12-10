import { Check, Loader2 } from 'lucide-react'

export default function StepList({ steps, activeIndex }) {
  return (
    <div className="step-list">
      {steps.map((step, index) => {
        const done = index < activeIndex
        const active = index === activeIndex
        return (
          <div
            key={step}
            className={`step-row ${done ? 'is-done' : ''} ${active ? 'is-active' : ''}`}
            aria-current={active ? 'step' : undefined}
          >
            <span className={`step-status ${done ? 'done' : active ? 'active' : ''}`}>
              {done ? <Check size={13} strokeWidth={3} /> : active ? <span className="spinner" /> : <Loader2 size={12} />}
            </span>
            <span style={{ color: done ? 'var(--color-teal)' : active ? 'var(--color-primary-dark)' : 'var(--color-muted)' }}>{step}</span>
          </div>
        )
      })}
    </div>
  )
}
