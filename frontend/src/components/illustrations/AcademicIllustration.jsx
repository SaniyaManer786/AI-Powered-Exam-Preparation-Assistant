export default function AcademicIllustration() {
  return (
    <svg className="academic-illustration" viewBox="0 0 96 96" role="img" aria-label="Academic details illustration">
      <defs>
        <linearGradient id="academic-cap" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#2563eb" />
          <stop offset="100%" stopColor="#172554" />
        </linearGradient>
      </defs>
      <circle cx="48" cy="48" r="44" fill="#eff6ff" />
      <path d="M16 38l32-13 32 13-32 12z" fill="url(#academic-cap)" />
      <path d="M48 50v19c0 7-10 11-19 11-9 0-19-4-19-11V50l19 7z" fill="#2563eb" opacity="0.9" />
      <path d="M80 38v21" stroke="#2563eb" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="80" cy="63" r="3.5" fill="#2563eb" />
      <path d="M62 76h18" stroke="#b69ae8" strokeWidth="2" strokeLinecap="round" />
    </svg>
  )
}
