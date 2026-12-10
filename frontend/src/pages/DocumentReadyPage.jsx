import { Check, Download, Eye } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getAnswerGenerationResults } from '../app/answerApi'
import { getApiMessage } from '../app/authApi'
import BackButton from '../components/common/BackButton'
import Button from '../components/common/Button'
import { useExamPrep } from '../context/useExamPrep'
import { createAnswersPdf } from '../utils/pdf'
import { buildPdfStorageKey, savePdfBlob } from '../utils/pdfStorage'

export default function DocumentReadyPage() {
  const navigate = useNavigate()
  const { user, academic, generatedAnswers, setGeneratedAnswers, setPdfBlob, setPdfReady } =
    useExamPrep()
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState('')
  const creatingRef = useRef(false)
  const pdfStorageKey = useMemo(
    () => buildPdfStorageKey(user.id, academic),
    [user.id, academic],
  )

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

  const load = useCallback(async () => {
    if (!requestParams.subject) return
    try {
      const result = await getAnswerGenerationResults(requestParams)
      setGeneratedAnswers(result.answers ?? [])
    } catch (requestError) {
      setError(getApiMessage(requestError, 'Could not load the saved answers.'))
    }
  }, [requestParams, setGeneratedAnswers])

  useEffect(() => {
    load()
  }, [load])

  const completedAnswers = useMemo(
    () => generatedAnswers.filter((item) => item.status === 'completed' && item.answer),
    [generatedAnswers],
  )

  const createAndPreview = async () => {
    if (creatingRef.current) return
    if (completedAnswers.length === 0) {
      navigate('/answers-preview')
      return
    }
    creatingRef.current = true
    setCreating(true)
    setError('')
    try {
      const blob = await createAnswersPdf(academic, completedAnswers)
      await savePdfBlob(pdfStorageKey, blob).catch(() => {})
      setPdfBlob(blob)
      setPdfReady(true)
      navigate('/pdf-preview')
    } catch (requestError) {
      setError(getApiMessage(requestError, 'Could not create the PDF file.'))
    } finally {
      creatingRef.current = false
      setCreating(false)
    }
  }

  return (
    <div className="page page-tight">
      <div className="page-heading-row">
        <BackButton to="/answers-preview" />
        <span className="page-kicker">PDF Preview</span>
      </div>
      <section className="card success-card">
        <div className="success-icon">
          <Check size={32} strokeWidth={2.6} />
        </div>
        <h2>Answers Generated Successfully!</h2>
        <p>
          {completedAnswers.length} answers are ready. The PDF includes generated answers and
          diagrams.
        </p>
        {error && <p className="notice-text notice-error" role="alert">{error}</p>}
        <div className="success-actions">
          <Button onClick={createAndPreview} disabled={creating}>
            <Download size={16} /> {creating ? 'Creating PDF...' : 'Create & Preview PDF'}
          </Button>
          <Button variant="secondary" onClick={() => navigate('/answers-preview')}>
            <Eye size={16} /> View Answers
          </Button>
        </div>
        <p style={{ marginTop: 18, fontSize: 10, color: '#8b88a0' }}>
          The PDF is created locally in your browser from the saved RAG answers. No external service is used.
        </p>
      </section>
    </div>
  )
}
