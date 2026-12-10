import { motion } from 'framer-motion'

export default function QuestionTabs({ activeTab, onChange, counts }) {
  const tabs = [
    { id: 'A', label: 'Section A - PYQ Based' },
    { id: 'B', label: 'Section B - Syllabus Based' },
  ]

  return (
    <div className="tabs" role="tablist" aria-label="Question sections">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={activeTab === tab.id}
          className={`tab ${activeTab === tab.id ? 'is-active' : ''}`}
          onClick={() => onChange(tab.id)}
        >
          {activeTab === tab.id && (
            <motion.span
              layoutId="question-tab-dot"
              style={{ width: 6, height: 6, borderRadius: 999, background: 'var(--color-primary)' }}
            />
          )}
          {tab.label}
          <span className="tab-count">{counts[tab.id]}</span>
        </button>
      ))}
    </div>
  )
}
