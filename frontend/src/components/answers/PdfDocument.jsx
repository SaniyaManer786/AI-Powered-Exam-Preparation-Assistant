import { branches } from '../../data/branches'
import MermaidDiagram from './MermaidDiagram'

function withoutCitations(value) {
  return String(value ?? '').replace(/\[\s*S\d+[^\]]*\]/gi, '').replace(/\s{2,}/g, ' ').trim()
}

export default function PdfDocument({ academic, answers }) {
  const branchLabel = branches.find((branch) => branch.id === academic.branchId)?.label ?? '-'

  return (
    <article className="doc-page" aria-label="PDF document preview">
      <div className="doc-brand">
        <span>ExamPrep AI</span>
      </div>
      <h2 className="doc-title">SPPU Exam Preparation - Model Answers</h2>
      <div className="doc-meta">
        <div><strong>Branch:</strong> {branchLabel}</div>
        <div><strong>Year:</strong> {academic.year || '-'}</div>
        <div><strong>Pattern:</strong> {academic.pattern || '-'}</div>
        <div><strong>Semester:</strong> {academic.semester || '-'}</div>
        <div><strong>Subject:</strong> {academic.subject || '-'}</div>
      </div>
      <p style={{ marginTop: 12, fontSize: 9, color: 'var(--color-muted)' }}>
        Answers generated with RAG from your selected subject material. Diagrams marked generated
        were produced from the answer; retrieved textbook page images are not included.
      </p>
      <div className="doc-divider" />
      {answers.map((item, index) => (
        <section className="doc-block" key={item.id}>
          <div className="doc-question">
            <p>Q{index + 1}. {withoutCitations(item.questionText)}</p>
            <span>({item.marks} Marks)</span>
          </div>
          <p className="doc-answer-label">Answer:</p>
          {item.answer ? (
            <>
              <p style={{ fontSize: 11, marginTop: 4 }}>{withoutCitations(item.answer.intro)}</p>
              {item.answer.insufficientContext && (
                <p style={{ fontSize: 9, color: 'var(--color-muted)' }}>
                  The retrieved source context was insufficient for part of this question.
                </p>
              )}
              {item.answer.sections.map((section, sectionIndex) => (
                <div key={`${item.id}-doc-${sectionIndex}`}>
                  <p className="doc-section">{withoutCitations(section.heading)}</p>
                  <ul className="doc-bullets">
                    {section.points.map((point, pointIndex) => (
                      <li key={`${sectionIndex}-${pointIndex}`}>{withoutCitations(point)}</li>
                    ))}
                  </ul>
                </div>
              ))}
              {item.answer.diagram?.code && (
                <>
                  <p className="doc-section" style={{ color: 'var(--color-primary)' }}>
                    Generated Diagram: {item.answer.diagram.title || 'Generated diagram'}
                  </p>
                  <MermaidDiagram
                    code={item.answer.diagram.code}
                    title={item.answer.diagram.title || 'Generated diagram'}
                    className="doc-mermaid"
                  />
                </>
              )}
            </>
          ) : (
            <p style={{ fontSize: 10, color: 'var(--color-muted)' }}>
              {item.error || 'Answer was not generated.'}
            </p>
          )}
        </section>
      ))}
    </article>
  )
}
