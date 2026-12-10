const priorityClass = {
  High: 'high',
  Medium: 'medium',
  Low: 'low',
  'Not Found': 'none',
}

function formatFrequency(question) {
  if (!question.totalPapers) return 'Not analysed'
  const percent = Math.round((question.papers / question.totalPapers) * 100)
  return `${question.papers} / ${question.totalPapers} (${percent}%)`
}

export default function QuestionTable({ questions, selectedIds, onToggle, section }) {
  const isSectionB = section === 'B'

  return (
    <div className="question-table">
      <div className="question-table-inner" role="table" aria-label={`Section ${section} questions`}>
        <div className="question-head" role="row">
          <span role="columnheader">#</span>
          <span role="columnheader">Question</span>
          <span className="cell-center" role="columnheader">Marks</span>
          <span className="head-frequency" role="columnheader">
            {isSectionB ? 'Source' : 'Frequency'}
          </span>
          <span className="cell-center" role="columnheader">Select</span>
        </div>
        {questions.map((question, index) => (
          <div className="question-row" role="row" key={question.id}>
            <span className="question-number" role="cell">
              Q{index + 1}
            </span>
            <div role="cell">
              <span className="question-text">{question.text}</span>
              <small className="question-source">
                <span className={`priority ${priorityClass[question.priority]}`}>
                  {question.priority} priority
                </span>
                {isSectionB
                  ? `  Unit ${question.unitNumber} Â· ${question.topicName} Â· ${question.sourceLabel}`
                  : question.years?.length > 0
                    ? `  Sources: ${question.years.join(', ')}`
                    : '  No source paper recorded'}
              </small>
            </div>
            <span className="cell-center" role="cell">
              {question.marksSource === 'default' || question.isDefaultMarks
                ? <span title="Original marks missing/invalid; default applied">Default: {question.effectiveMarks ?? question.marks}</span>
                : (question.effectiveMarks ?? question.marks)}
            </span>
            <span className="cell-frequency" role="cell" title={question.sourceLabel}>
              {isSectionB ? 'Syllabus Based' : formatFrequency(question)}
            </span>
            <span className="cell-center" role="cell">
              <input
                type="checkbox"
                className="question-checkbox"
                checked={selectedIds.includes(question.id)}
                onChange={() => onToggle(question.id)}
                aria-label={`Select question ${index + 1}`}
              />
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

