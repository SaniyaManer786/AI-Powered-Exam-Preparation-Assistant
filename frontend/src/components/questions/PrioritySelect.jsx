import { useEffect, useId, useRef, useState } from 'react'
import { ArrowDown, ArrowUp, Check, ChevronDown, Minus, RotateCcw } from 'lucide-react'

const priorities = {
  High: { label: 'High Priority', icon: ArrowUp },
  Medium: { label: 'Medium Priority', icon: Minus },
  Low: { label: 'Low Priority', icon: ArrowDown },
}

export default function PrioritySelect({ options, onToggle, onClear, hasSelection }) {
  const [open, setOpen] = useState(false)
  const pickerRef = useRef(null)
  const triggerRef = useRef(null)
  const popoverId = useId()

  useEffect(() => {
    if (!open) return undefined

    const closeOnOutsideClick = (event) => {
      if (!pickerRef.current?.contains(event.target)) setOpen(false)
    }
    const closeOnEscape = (event) => {
      if (event.key !== 'Escape') return
      setOpen(false)
      triggerRef.current?.focus()
    }

    document.addEventListener('pointerdown', closeOnOutsideClick)
    document.addEventListener('keydown', closeOnEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsideClick)
      document.removeEventListener('keydown', closeOnEscape)
    }
  }, [open])

  const clearSelection = () => {
    onClear()
    setOpen(false)
  }

  return (
    <div className="priority-picker" ref={pickerRef}>
      <button
        type="button"
        ref={triggerRef}
        className={`priority-trigger${open ? ' is-open' : ''}`}
        aria-haspopup="true"
        aria-expanded={open}
        aria-controls={open ? popoverId : undefined}
        onClick={() => setOpen((current) => !current)}
      >
        <span>Select by Priority</span>
        <ChevronDown size={14} strokeWidth={2.4} aria-hidden="true" />
      </button>

      {open && (
        <div className="priority-popover" id={popoverId} role="group" aria-label="Select questions by priority">
          <div className="priority-popover-head">
            <span>Priority level</span>
            <span>Questions</span>
          </div>

          <div className="priority-options">
            {options.map((option) => {
              const meta = priorities[option.priority]
              const Icon = meta.icon
              const isSelected = option.count > 0 && option.selectedCount === option.count
              const isPartial = option.selectedCount > 0 && !isSelected

              return (
                <button
                  key={option.priority}
                  type="button"
                  className={`priority-option priority-option-${option.priority.toLowerCase()}${isSelected ? ' is-selected' : ''}${isPartial ? ' is-partial' : ''}`}
                  aria-pressed={isPartial ? 'mixed' : isSelected}
                  disabled={option.count === 0}
                  onClick={() => onToggle(option.ids)}
                >
                  <span className="priority-check" aria-hidden="true">
                    {isSelected && <Check size={11} strokeWidth={3} />}
                    {isPartial && <Minus size={11} strokeWidth={3} />}
                  </span>
                  <span className="priority-option-icon" aria-hidden="true">
                    <Icon size={12} strokeWidth={2.5} />
                  </span>
                  <span className="priority-option-label">{meta.label}</span>
                  <span className="priority-option-count">{option.count}</span>
                </button>
              )
            })}
          </div>

          <div className="priority-popover-footer">
            <button
              type="button"
              className="priority-clear"
              onClick={clearSelection}
              disabled={!hasSelection}
            >
              <RotateCcw size={13} aria-hidden="true" />
              Clear selection
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
