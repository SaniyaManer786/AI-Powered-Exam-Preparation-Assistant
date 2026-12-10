export default function SignupIllustration() {
  return (
    <svg viewBox="0 0 360 220" role="img" aria-label="Student creating an account illustration">
      <defs>
        <linearGradient id="signup-card" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#eff6ff" />
        </linearGradient>
        <linearGradient id="signup-screen" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#2563eb" />
          <stop offset="100%" stopColor="#172554" />
        </linearGradient>
      </defs>
      <ellipse cx="180" cy="198" rx="126" ry="10" fill="#bfdbfe" opacity="0.55" />
      <rect x="58" y="42" width="146" height="126" rx="10" fill="url(#signup-card)" stroke="#e2e8f0" />
      <rect x="72" y="56" width="118" height="10" rx="5" fill="#93c5fd" />
      <rect x="72" y="78" width="92" height="7" rx="3.5" fill="#dbeafe" />
      <rect x="72" y="94" width="104" height="7" rx="3.5" fill="#dbeafe" />
      <rect x="72" y="110" width="76" height="7" rx="3.5" fill="#dbeafe" />
      <circle cx="166" cy="138" r="17" fill="#0f766e" />
      <path d="M158 138l5 5 10-11" stroke="#fff" strokeWidth="3" fill="none" strokeLinecap="round" />
      <rect x="208" y="70" width="96" height="104" rx="9" fill="url(#signup-screen)" />
      <rect x="218" y="82" width="76" height="62" rx="5" fill="#fff" opacity="0.92" />
      <circle cx="256" cy="104" r="14" fill="#bfdbfe" />
      <path d="M238 144c3-13 9-19 18-19s15 6 18 19" fill="#2563eb" />
      <rect x="224" y="158" width="64" height="6" rx="3" fill="#60a5fa" />
      <path d="M204 174l-18 16M198 188h-20" stroke="#172554" strokeWidth="4" strokeLinecap="round" />
      <circle cx="292" cy="46" r="15" fill="#dbeafe" />
      <path d="M286 46h12M292 40v12" stroke="#2563eb" strokeWidth="2.5" strokeLinecap="round" />
      <rect x="24" y="150" width="48" height="32" rx="5" fill="#fff" stroke="#e2e8f0" />
      <path d="M30 160h32M30 168h22" stroke="#93c5fd" strokeWidth="3" strokeLinecap="round" />
    </svg>
  )
}
