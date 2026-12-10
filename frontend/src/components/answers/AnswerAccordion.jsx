import { AnimatePresence, motion } from 'framer-motion'
import { ChevronDown, Pencil, RefreshCw, Save, X } from 'lucide-react'
import { useState } from 'react'
import Button from '../common/Button'
import MermaidDiagram from './MermaidDiagram'

function draftFromAnswer(answer) {
  return {
    intro: answer?.intro ?? '',
    sections: (answer?.sections ?? []).map((section) => ({
      heading: section.heading,
      points: section.points.join('\n'),
    })),
    diagram: {
      title: answer?.diagram?.title ?? '',
      code: answer?.diagram?.code ?? '',
    },
    insufficientContext: Boolean(answer?.insufficientContext),
  }
}

function answerPayload(draft) {
  return {
    intro: draft.intro,
    sections: draft.sections.map((section) => ({
      heading: section.heading,
      points: section.points
        .split('\n')
        .map((point) => point.trim())
        .filter(Boolean),
    })),
    diagram: draft.diagram.code.trim()
      ? {
          type: 'mermaid',
          title: draft.diagram.title.trim() || 'Generated diagram',
          code: draft.diagram.code,
        }
      : null,
    insufficientContext: draft.insufficientContext,
  }
}

function statusLabel(item) {
  if (item.status === 'generating') return 'Generating...'
  if (item.status === 'queued') return 'Queued'
  if (item.status === 'failed') return 'Failed'
  return item.edited ? 'Edited' : 'Generated'
}

export default function AnswerAccordion({
  item,
  index,
  defaultOpen = false,
  onSave,
  onRegenerate,
  saving = false,
  regenerating = false,
}) {
  const [open, setOpen] = useState(defaultOpen)
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(() => draftFromAnswer(item.answer))
  const [formError, setFormError] = useState('')
  const panelId = `answer-panel-${item.id}`
  const answer = item.answer

  const startEditing = () => {
    setDraft(draftFromAnswer(answer))
    setFormError('')
    setEditing(true)
    setOpen(true)
  }

  const cancelEditing = () => {
    setEditing(false)
    setFormError('')
  }

  const save = async () => {
    const payload = answerPayload(draft)
    if (!payload.intro.trim()) {
      setFormError('Answer introduction is required.')
      return
    }
    if (!payload.sections.length || payload.sections.some((section) => !section.points.length)) {
      setFormError('Every section needs a heading and at least one point.')
      return
    }
    try {
      setFormError('')
      await onSave(item.id, payload)
      setEditing(false)
    } catch (error) {
      setFormError(error?.message || 'Could not save the edited answer.')
    }
  }

  const updateSection = (sectionIndex, field, value) => {
    setDraft((current) => ({
      ...current,
      sections: current.sections.map((section, indexValue) =>
        indexValue === sectionIndex ? { ...section, [field]: value } : section,
      ),
    }))
  }

  return (
    <div className="answer-item">
      <button
        type="button"
        className="answer-head"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="answer-head-main">
          <span className="answer-index">{index + 1}</span>
          <span>
            <p>{item.questionText}</p>
            <span className="answer-meta">
              <span className="marks-badge">{item.marksSource === 'default' || item.isDefaultMarks ? `Default: ${item.effectiveMarks ?? item.marks} Marks` : `${item.effectiveMarks ?? item.marks} Marks`}</span>
              <span className="demo-chip">{item.section} section</span>
              <span className="demo-chip">{statusLabel(item)}</span>
              {(item.provider || item.model) && <small>{item.provider || item.model}</small>}
              <small>Click to {open ? 'collapse' : 'expand'}</small>
            </span>
          </span>
        </span>
        <ChevronDown size={17} className={`chevron ${open ? 'open' : ''}`} />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            id={panelId}
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18 }}
            style={{ overflow: 'hidden' }}
          >
            <div className="answer-body">
              {item.status === 'failed' && (
                <div style={{ marginBottom: 12 }}>
                  <p className="notice-text notice-error" role="alert">
                    {item.error || 'This answer failed to generate.'}
                  </p>
                  <Button
                    variant="secondary"
                    onClick={() => onRegenerate(item.id)}
                    disabled={regenerating}
                  >
                    <RefreshCw size={14} /> {regenerating ? 'Retrying...' : 'Retry Answer'}
                  </Button>
                </div>
              )}

              {!answer && item.status !== 'failed' && (
                <p className="notice-text">
                  {item.status === 'generating' ? 'Generating this answer...' : 'Waiting to generate this answer...'}
                </p>
              )}

              {editing ? (
                <div>
                  <label className="answer-label" htmlFor={`intro-${item.id}`}>Introduction</label>
                  <textarea
                    id={`intro-${item.id}`}
                    className="input"
                    rows={4}
                    value={draft.intro}
                    onChange={(event) =>
                      setDraft((current) => ({ ...current, intro: event.target.value }))
                    }
                  />
                  {draft.sections.map((section, sectionIndex) => (
                    <div key={`${item.id}-section-${sectionIndex}`} style={{ marginTop: 14 }}>
                      <label className="answer-label">Section {sectionIndex + 1} heading</label>
                      <input
                        className="input"
                        value={section.heading}
                        onChange={(event) =>
                          updateSection(sectionIndex, 'heading', event.target.value)
                        }
                      />
                      <label className="answer-label" style={{ marginTop: 8 }}>
                        Points (one per line)
                      </label>
                      <textarea
                        className="input"
                        rows={5}
                        value={section.points}
                        onChange={(event) =>
                          updateSection(sectionIndex, 'points', event.target.value)
                        }
                      />
                    </div>
                  ))}
                  <label className="answer-label" style={{ marginTop: 14 }}>Diagram title</label>
                  <input
                    className="input"
                    value={draft.diagram.title}
                    onChange={(event) =>
                      setDraft((current) => ({
                        ...current,
                        diagram: { ...current.diagram, title: event.target.value },
                      }))
                    }
                  />
                  <p className="notice-text" style={{ marginTop: 8 }}>
                    The generated diagram is rendered automatically from the saved answer.
                  </p>
                  {formError && <p className="notice-text notice-error">{formError}</p>}
                  <div className="actions-right" style={{ marginTop: 12 }}>
                    <Button variant="secondary" onClick={cancelEditing}>
                      <X size={14} /> Cancel
                    </Button>
                    <Button onClick={save} disabled={saving}>
                      <Save size={14} /> {saving ? 'Saving...' : 'Save Answer'}
                    </Button>
                  </div>
                </div>
              ) : (
                <>
                  {answer && (
                    <>
                      <p>{answer.intro}</p>
                      {answer.insufficientContext && (
                        <p className="notice-text notice-info">
                          The retrieved source context was insufficient for part of this question.
                        </p>
                      )}
                      <p className="answer-label">Answer:</p>
                      {answer.sections.map((section, sectionIndex) => (
                        <div className="answer-section" key={`${item.id}-answer-${sectionIndex}`}>
                          <h4>{section.heading}</h4>
                          <ul>
                            {section.points.map((point, pointIndex) => (
                              <li key={`${sectionIndex}-${pointIndex}`}>{point}</li>
                            ))}
                          </ul>
                        </div>
                      ))}
                      {answer.diagram?.code && (
                        <div className="answer-section">
                          <h4>Generated Diagram</h4>
                          <p className="notice-text">
                            {answer.diagram.title || 'Generated diagram'} - generated from the answer,
                            not copied from a source figure.
                          </p>
                          <MermaidDiagram
                            code={answer.diagram.code}
                            title={answer.diagram.title || 'Generated diagram'}
                          />
                        </div>
                      )}
                    </>
                  )}

                  {answer && (
                    <div className="actions-right">
                      <Button variant="secondary" onClick={startEditing}>
                        <Pencil size={14} /> Edit Answer
                      </Button>
                      <Button
                        variant="secondary"
                        onClick={() => onRegenerate(item.id)}
                        disabled={regenerating}
                      >
                        <RefreshCw size={14} /> {regenerating ? 'Regenerating...' : 'Regenerate'}
                      </Button>
                    </div>
                  )}
                </>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

