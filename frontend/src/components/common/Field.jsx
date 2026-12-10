import { useId } from 'react'

export function TextField({
  label,
  error,
  icon: Icon,
  trailing,
  className = '',
  ...props
}) {
  const id = useId()
  return (
    <div className={`field ${className}`}>
      {label && (
        <label className="field-label" htmlFor={id}>
          {label}
        </label>
      )}
      <div className="input-wrap">
        {Icon && (
          <span className="input-icon">
            <Icon size={15} strokeWidth={2} />
          </span>
        )}
        <input
          id={id}
          className={`input ${Icon ? 'input-with-icon' : ''} ${error ? 'has-error' : ''}`}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
          {...props}
        />
        {trailing}
      </div>
      {error && (
        <span className="error-text" id={`${id}-error`} role="alert">
          {error}
        </span>
      )}
    </div>
  )
}

export function SelectField({ label, error, options = [], placeholder, className = '', ...props }) {
  const id = useId()
  return (
    <div className={`field ${className}`}>
      {label && (
        <label className="field-label" htmlFor={id}>
          {label}
        </label>
      )}
      <select
        id={id}
        className={`select ${error ? 'has-error' : ''}`}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
        {...props}
      >
        <option value="">{placeholder ?? `Select ${label}`}</option>
        {options.map((option) => {
          const value = typeof option === 'string' ? option : option.value
          const text = typeof option === 'string' ? option : option.label
          return (
            <option key={value} value={value}>
              {text}
            </option>
          )
        })}
      </select>
      {error && (
        <span className="error-text" id={`${id}-error`} role="alert">
          {error}
        </span>
      )}
    </div>
  )
}
