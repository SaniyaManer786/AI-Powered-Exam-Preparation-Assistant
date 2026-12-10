export default function ProcessingIllustration() {
  return (
    <svg viewBox="0 0 104 104" role="img" aria-label="Analysing question papers illustration">
      <defs>
        <linearGradient id="process-doc" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#e9ddff" />
        </linearGradient>
      </defs>
      <circle cx="52" cy="52" r="48" fill="#f1ecff" />
      <rect x="27" y="18" width="46" height="62" rx="7" fill="url(#process-doc)" stroke="#cbb9f0" />
      <path d="M36 32h28M36 42h22M36 52h26" stroke="#b69ae8" strokeWidth="3" strokeLinecap="round" />
      <circle cx="62" cy="68" r="14" fill="#fff" stroke="#2563eb" strokeWidth="3" />
      <path d="M72 78l10 10" stroke="#2563eb" strokeWidth="4" strokeLinecap="round" />
      <path d="M56 68l4 4 8-9" stroke="#0f766e" strokeWidth="2.5" fill="none" strokeLinecap="round" />
    </svg>
  )
}
