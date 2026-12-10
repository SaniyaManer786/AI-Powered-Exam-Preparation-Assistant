import { GraduationCap } from 'lucide-react'

export default function Brand({ compact = false }) {
  return (
    <span className={`brand ${compact ? 'brand-compact' : ''}`}>
      <span className="brand-mark">
        <GraduationCap size={compact ? 18 : 17} strokeWidth={2.2} />
      </span>
      <span className="brand-name">ExamPrep AI</span>
    </span>
  )
}
