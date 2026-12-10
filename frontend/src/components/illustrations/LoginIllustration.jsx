export default function LoginIllustration() {
  return (
    <svg viewBox="0 0 360 220" role="img" aria-label="Student laptop and graduation illustration">
      <defs>
        <linearGradient id="login-screen" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#eff6ff" />
        </linearGradient>
        <linearGradient id="login-cap" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#2563eb" />
          <stop offset="100%" stopColor="#172554" />
        </linearGradient>
      </defs>
      <ellipse cx="180" cy="196" rx="132" ry="11" fill="#bfdbfe" opacity="0.6" />
      <circle cx="70" cy="58" r="18" fill="#dbeafe" />
      <circle cx="298" cy="44" r="12" fill="#ccfbf1" />
      <rect x="74" y="73" width="212" height="112" rx="10" fill="#172554" />
      <rect x="82" y="81" width="196" height="96" rx="7" fill="url(#login-screen)" />
      <rect x="96" y="96" width="82" height="7" rx="3.5" fill="#93c5fd" />
      <rect x="96" y="111" width="128" height="5" rx="2.5" fill="#dbeafe" />
      <rect x="96" y="123" width="112" height="5" rx="2.5" fill="#dbeafe" />
      <rect x="96" y="135" width="136" height="5" rx="2.5" fill="#dbeafe" />
      <rect x="96" y="152" width="62" height="12" rx="6" fill="#2563eb" />
      <path d="M56 185h248l-12 10H68z" fill="#1d4ed8" />
      <path d="M144 70l54-21 54 21-54 20z" fill="url(#login-cap)" />
      <path d="M198 89v28c0 10-16 16-32 16s-32-6-32-16V89l32 12z" fill="#2563eb" opacity="0.88" />
      <path d="M252 70v34" stroke="#2563eb" strokeWidth="2" strokeLinecap="round" />
      <circle cx="252" cy="108" r="4" fill="#2563eb" />
      <rect x="20" y="148" width="62" height="38" rx="5" fill="#ffffff" stroke="#e2e8f0" />
      <path d="M24 155h28M24 162h34M24 169h22" stroke="#93c5fd" strokeWidth="3" strokeLinecap="round" />
      <text x="276" y="194" textAnchor="middle" fontFamily="Poppins, sans-serif" fontSize="11" fontWeight="700" fill="#2563eb">
        SPPU
      </text>
    </svg>
  )
}
