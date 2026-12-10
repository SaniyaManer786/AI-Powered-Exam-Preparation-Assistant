import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  getAnswerGenerationResults,
  getAnswerGenerationStatus,
  startAnswerGeneration,
} from '../app/answerApi'
import { getApiMessage } from '../app/authApi'
import BackButton from '../components/common/BackButton'
import Button from '../components/common/Button'
import ProgressBar from '../components/common/ProgressBar'
import StepList from '../components/common/StepList'
import AiChipIllustration from '../components/illustrations/AiChipIllustration'
import { useExamPrep } from '../context/useExamPrep'

const activeStatuses = ['queued', 'generating']

export default function GeneratingAnswersPage() {
  const navigate = useNavigate()
  const { academic, academicReady, selectedIds, selectionReady, setGeneratedAnswers } = useExamPrep()
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const startedRef = useRef(false)
  const finishedRef = useRef(false)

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

  const finish = useCallback(async () => {
    if (finishedRef.current) return
    finishedRef.current = true
    setStatus((current) => ({ ...(current || {}), status: 'loading_results' }))
    try {
      const result = await getAnswerGenerationResults(requestParams)
      setGeneratedAnswers(result.answers ?? [])
      navigate('/answers-preview', { replace: true })
    } catch (requestError) {
      finishedRef.current = false
      setError(getApiMessage(requestError, 'Could not load the generated answers.'))
    }
  }, [navigate, requestParams, setGeneratedAnswers])

  const start = useCallback(
    async (force = false) => {
      setError('')
      finishedRef.current = false
      if (!requestParams.subject) {
        navigate('/academic-details', { replace: true })
        return
      }
      if (selectedIds.length === 0) {
        navigate('/select-questions', { replace: true })
        return
      }
      setStatus({
        status: 'queued',
        stage: 'Checking saved questions and the configured AI provider...',
        selectedCount: selectedIds.length,
        completedCount: 0,
        failedCount: 0,
      })
      try {
        const nextStatus = await startAnswerGeneration({
          ...requestParams,
          questionIds: selectedIds,
          force,
        })
        setStatus(nextStatus)
        if (nextStatus.status === 'completed') {
          await finish()
        } else if (nextStatus.status === 'failed') {
          setError(nextStatus.error || 'Answer generation failed. Please retry.')
        }
      } catch (requestError) {
        setStatus((current) => ({ ...(current || {}), status: 'failed' }))
        setError(getApiMessage(requestError, 'Could not start answer generation.'))
      }
    },
    [finish, navigate, requestParams, selectedIds],
  )

  useEffect(() => {
    if (startedRef.current) return
    if (!academicReady || !selectionReady) return
    startedRef.current = true
    start()
  }, [academicReady, selectionReady, start])

  useEffect(() => {
    if (!activeStatuses.includes(status?.status)) return undefined
    let active = true
    const poll = async () => {
      try {
        const nextStatus = await getAnswerGenerationStatus(requestParams)
        if (!active) return
        setStatus(nextStatus)
        if (nextStatus.status === 'completed') {
          await finish()
        } else if (nextStatus.status === 'failed') {
          setError(nextStatus.error || 'Answer generation failed. Please retry.')
        }
      } catch (requestError) {
        if (!active) return
        setError(getApiMessage(requestError, 'Could not check generation progress.'))
      }
    }
    const timer = window.setInterval(poll, 1500)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [finish, requestParams, status?.status])

  const selectedCount = status?.selectedCount ?? selectedIds.length
  const completedCount = status?.completedCount ?? 0
  const failedCount = status?.failedCount ?? 0
  const finishedCount = completedCount + failedCount
  const progress =
    status?.status === 'completed'
      ? 100
      : selectedCount > 0
        ? Math.min(96, 6 + Math.round((finishedCount / selectedCount) * 88))
        : 4

  const steps = useMemo(
    () => [
      'Checking saved Section A and Section B questions',
      'Retrieving relevant Deep Learning book content',
      `Generating marks-aware answers (${finishedCount}/${selectedCount || selectedIds.length || 1})`,
      'Saving citations, diagrams, and final answers',
    ],
    [finishedCount, selectedCount, selectedIds.length],
  )
  const activeIndex = Math.min(3, Math.max(0, Math.floor(progress / 25)))
  const failed = status?.status === 'failed' || Boolean(error)

  return (
    <div className="page page-narrow">
      <div className="page-heading-row">
        <BackButton disabled title="Navigation is paused while answers are generating" />
        <span className="page-kicker">Answer Generation</span>
      </div>
      <section className="card processing-card">
        <div className="ai-illustration">
          <AiChipIllustration />
        </div>
        <h2>Generating Answers using RAG (Retrieval-Augmented Generation)</h2>
        <p>
          Answers are generated with the configured AI provider using only the retrieved
          Deep Learning book content and your saved question marks.
        </p>
        <span className="demo-chip" style={{ marginTop: 10 }}>
          {status?.status === 'completed' ? 'Generation completed' : 'AI answer generation'}
        </span>
        <StepList steps={steps} activeIndex={activeIndex} />
        <ProgressBar value={progress} label={status?.stage || 'Preparing answer generation'} />
        {failed && (
          <div style={{ marginTop: 14 }}>
            <p className="notice-text notice-error" role="alert">
              {error || status?.error || 'Answer generation failed.'}
            </p>
            <div className="actions-right">
              <Button onClick={() => start(true)}>Retry Generation</Button>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}
