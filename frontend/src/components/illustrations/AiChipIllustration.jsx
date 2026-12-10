export default function AiChipIllustration() {
  return (
    <svg viewBox="0 0 96 96" role="img" aria-label="AI generation illustration">
      <defs>
        <linearGradient id="ai-chip" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#dbeafe" />
        </linearGradient>
      </defs>
      <rect x="22" y="22" width="52" height="52" rx="12" fill="url(#ai-chip)" stroke="#93c5fd" strokeWidth="2" />
      <rect x="34" y="34" width="28" height="28" rx="7" fill="#2563eb" />
      <path d="M48 40l3.2 6.8L58 50l-6.8 3.2L48 60l-3.2-6.8L38 50l6.8-3.2z" fill="#fff" />
      <path d="M48 14v8M48 74v8M14 48h8M74 48h8M25 25l6 6M65 65l6 6M71 25l-6 6M31 65l-6 6" stroke="#2563eb" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="48" cy="48" r="40" fill="none" stroke="#bfdbfe" strokeDasharray="4 7" />
    </svg>
  )
}
