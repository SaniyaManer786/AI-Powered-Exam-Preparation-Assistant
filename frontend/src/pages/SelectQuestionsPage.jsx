import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowRight, BookOpen, CheckCircle2, ClipboardList, GraduationCap } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { getApiMessage } from '../app/authApi'
import { getSavedSelection, saveSelection } from '../app/questionSelectionApi'
import { getSectionBResults } from '../app/sectionBApi'
import BackButton from '../components/common/BackButton'
import Button from '../components/common/Button'
import { useExamPrep } from '../context/useExamPrep'

const metrics = [
  { key: 'total', label: 'Total Questions', icon: ClipboardList },
  { key: 'pyq', label: 'PYQ Questions', icon: GraduationCap },
  { key: 'syllabus', label: 'Syllabus Questions', icon: BookOpen },
  { key: 'selected', label: 'Selected Questions', icon: CheckCircle2 },
]

function marksLabel(question) {
  const marks = question?.effectiveMarks ?? question?.marks ?? 0
  return question?.marksSource === 'default' || question?.isDefaultMarks
    ? `Default: ${marks} Marks`
    : `${marks} Marks`
}

function matchesAcademic(result, academic) {
  return (
    result?.branchId === academic.branchId &&
    result?.year === academic.year &&
    result?.pattern === academic.pattern &&
    result?.semester === academic.semester &&
    result?.subject === academic.subject
  )
}

function sameIds(left, right) {
  return left.length === right.length && left.every((id, index) => id === right[index])
}

export default function SelectQuestionsPage() {
  const navigate = useNavigate()
  const { academic, analysisResult, selectedIds, setSelectedIds, selectionPersisted } = useExamPrep()
  const [questions, setQuestions] = useState([])
  const [syllabusTotal, setSyllabusTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const selectedIdsRef = useRef(selectedIds)

  const requestParams = useMemo(
    () => ({
      branchId: academic.branchId,
      year: academic.year,
      pattern: academic.pattern,
      semester: academic.semester,
      subject: academic.subject,
    }),
    [
      academic.branchId,
      academic.year,
      academic.pattern,
      academic.semester,
      academic.subject,
    ],
  )

  const result = matchesAcademic(analysisResult, academic) ? analysisResult : null

  useEffect(() => {
    selectedIdsRef.current = selectedIds
  }, [selectedIds])

  useEffect(() => {
    let active = true
    if (!requestParams.subject) {
      setQuestions([])
      setLoading(false)
      return () => {
        active = false
      }
    }
    setLoading(true)
    setError('')

    const loadSelection = async () => {
      try {
        let saved = await getSavedSelection(requestParams)
        let savedQuestions = saved?.questions ?? []

        if (savedQuestions.length === 0 && selectedIdsRef.current.length > 0) {
          saved = await saveSelection({
            ...requestParams,
            questionIds: selectedIdsRef.current,
          })
          savedQuestions = saved?.questions ?? []
        }

        if (!active) return
        const savedIds = savedQuestions.map((question) => question.id)
        setQuestions(savedQuestions)

        if (savedIds.length > 0 || selectedIdsRef.current.length === 0) {
          setSelectedIds((current) => (sameIds(current, savedIds) ? current : savedIds))
        } else {
          setError('Could not restore your saved questions. Please reselect them or try again.')
        }
      } catch (requestError) {
        if (active) {
          setError(getApiMessage(requestError, 'Could not load the saved questions.'))
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    loadSelection()
    return () => {
      active = false
    }
  }, [requestParams, setSelectedIds])

  useEffect(() => {
    if (!requestParams.subject) {
      setSyllabusTotal(0)
      return undefined
    }
    let active = true
    getSectionBResults(requestParams)
      .then((data) => {
        if (active) setSyllabusTotal((data?.questions ?? []).length)
      })
      .catch(() => {
        if (active) setSyllabusTotal(0)
      })
    return () => {
      active = false
    }
  }, [requestParams])

  const selectedQuestions = questions

  const values = useMemo(() => {
    const pyqSaved = questions.filter((question) => question.section === 'A').length
    const syllabusSaved = questions.filter((question) => question.section === 'B').length
    const pyqTotal = result?.groups?.length ?? pyqSaved
    const syllabusAvailable = syllabusTotal > 0 ? syllabusTotal : syllabusSaved
    return {
      total: pyqTotal + syllabusAvailable,
      pyq: pyqTotal,
      syllabus: syllabusAvailable,
      selected: selectedQuestions.length,
    }
  }, [questions, result, selectedQuestions.length, syllabusTotal])

  const generate = () => {
    if (selectedQuestions.length === 0) return
    navigate('/generating-answers')
  }

  return (
    <div className="page page-select-questions">
      <div className="page-heading-row">
        <BackButton to="/questions" />
        <span className="page-kicker">Question Selection</span>
      </div>
      <div className="selection-grid">
        <section className="card summary-card">
          <h2>Analysis Summary</h2>
          <p className="card-subtitle">Counts from your saved Section A and Section B questions.</p>
          <div className="summary-list">
            {metrics.map((metric) => {
              const Icon = metric.icon
              return (
                <div className="summary-item" key={metric.key}>
                  <span>
                    <span className="summary-icon"><Icon size={13} /></span>
                    {metric.label}
                  </span>
                  <strong>{values[metric.key]}</strong>
                </div>
              )
            })}
          </div>
        </section>

        <div className="selected-panel">
          <section className="card selected-card">
            <div className="selected-card-head">
              <h2>Selected Questions ({selectedQuestions.length})</h2>
              <span className="demo-chip">{selectionPersisted ? 'Saved selection' : 'Local session'}</span>
            </div>
            <div className="selected-list">
              {loading ? (
                <div className="empty-state">Loading your saved questions...</div>
              ) : error ? (
                <p className="notice-text notice-error" role="alert">{error}</p>
              ) : selectedQuestions.length === 0 ? (
                <div className="empty-state">
                  No questions selected. Go back and choose at least one question.
                </div>
              ) : (
                selectedQuestions.map((question) => (
                  <div className="selected-row" key={question.id}>
                    <div>
                      <CheckCircle2 size={14} color="var(--color-teal)" style={{ marginRight: 7, verticalAlign: -2 }} />
                      <p style={{ display: 'inline' }}>{question.text}</p>
                      <small>
                        {question.section === 'A'
                          ? 'Section A - PYQ Based'
                          : `Section B - ${question.unitNumber ? `Unit ${question.unitNumber}` : 'Syllabus Practice'}`}
                      </small>
                    </div>
                    <span className="selected-marks">{marksLabel(question)}</span>
                  </div>
                ))
              )}
            </div>
          </section>

          <div className="actions-right selection-actions">
            <Button variant="secondary" onClick={() => navigate('/questions')}>
              Edit Selection
            </Button>
            <Button
              onClick={generate}
              disabled={selectedQuestions.length === 0 || loading || Boolean(error)}
            >
              Generate Answers with AI <ArrowRight size={16} />
            </Button>
          </div>
        </div>
      </div>
    </div>
  )
}
