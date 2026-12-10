import { useCallback, useEffect, useMemo, useState } from 'react'
import { FileText } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import {
  getAnswerGenerationResults,
  regenerateAnswer,
  saveAnswer,
} from '../app/answerApi'
import { getApiMessage } from '../app/authApi'
import AnswerPreview from '../components/answers/AnswerPreview'
import BackButton from '../components/common/BackButton'
import Button from '../components/common/Button'
import { useExamPrep } from '../context/useExamPrep'

const activeStatuses = ['queued', 'generating']
const sleep = (milliseconds) => new Promise((resolve) => window.setTimeout(resolve, milliseconds))

export default function AnswersPreviewPage() {
  const navigate = useNavigate()
  const { academic, generatedAnswers, setGeneratedAnswers, setPdfReady } = useExamPrep()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [savingIds, setSavingIds] = useState([])
  const [regeneratingIds, setRegeneratingIds] = useState([])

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
    setLoading(true)
    setError('')
    try {
      const result = await getAnswerGenerationResults(requestParams)
      setGeneratedAnswers(result.answers ?? [])
    } catch (requestError) {
      setError(getApiMessage(requestError, 'Could not load the generated answers.'))
    } finally {
      setLoading(false)
    }
  }, [requestParams, setGeneratedAnswers])

  useEffect(() => {
    load()
  }, [load])

  const replaceItem = (item) => {
    setGeneratedAnswers((current) =>
      current.map((existing) => (existing.id === item.id ? item : existing)),
    )
  }

  const handleSave = async (itemId, answer) => {
    setSavingIds((current) => [...new Set([...current, itemId])])
    try {
      const item = await saveAnswer(itemId, answer)
      replaceItem(item)
      setPdfReady(false)
    } catch (requestError) {
      throw new Error(getApiMessage(requestError, 'Could not save the edited answer.'))
    } finally {
      setSavingIds((current) => current.filter((id) => id !== itemId))
    }
  }

  const handleRegenerate = async (itemId) => {
    setRegeneratingIds((current) => [...new Set([...current, itemId])])
    setError('')
    try {
      const item = await regenerateAnswer(itemId)
      replaceItem(item)
      setPdfReady(false)
      for (let attempt = 0; attempt < 240; attempt += 1) {
        await sleep(1500)
        const result = await getAnswerGenerationResults(requestParams)
        setGeneratedAnswers(result.answers ?? [])
        const current = result.answers.find((answer) => answer.id === itemId)
        if (!current || !activeStatuses.includes(current.status)) break
      }
    } catch (requestError) {
      setError(getApiMessage(requestError, 'Could not regenerate this answer.'))
    } finally {
      setRegeneratingIds((current) => current.filter((id) => id !== itemId))
    }
  }

  const completedCount = generatedAnswers.filter((item) => item.status === 'completed').length
  const canContinue = completedCount > 0

  return (
    <div className="page page-answers">
      <div className="page-heading-row answer-page-heading">
        <BackButton to="/select-questions" />
        <div className="page-heading-copy">
          <h1 className="page-title">Generated Answers</h1>
          <p className="card-subtitle">
            Review, edit, or regenerate each model answer before creating your PDF.
          </p>
        </div>
        <span className="count-badge">{completedCount} answers ready</span>
      </div>

      <section className="card answers-card">
        <div className="answers-card-head">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span className="section-icon"><FileText size={19} /></span>
            <div>
              <h2>Answer Preview</h2>
              <p className="card-subtitle">
                Review the generated answer, marks, and supporting diagrams for each question.
              </p>
            </div>
          </div>
          <span className="demo-chip">RAG answers</span>
        </div>

        {loading ? (
          <div className="empty-state">Loading saved answers...</div>
        ) : error ? (
          <p className="notice-text notice-error" role="alert">{error}</p>
        ) : (
          <AnswerPreview
            answers={generatedAnswers}
            onSave={handleSave}
            onRegenerate={handleRegenerate}
            savingIds={savingIds}
            regeneratingIds={regeneratingIds}
          />
        )}

        <div className="actions-right">
          <Button variant="secondary" onClick={() => navigate('/select-questions')}>
            Back to Selection
          </Button>
          <Button onClick={() => navigate('/document-ready')} disabled={!canContinue}>
            Continue to Document
          </Button>
        </div>
      </section>
    </div>
  )
}
