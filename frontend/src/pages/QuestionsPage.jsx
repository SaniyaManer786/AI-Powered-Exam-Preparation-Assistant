import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ArrowRight, CheckSquare, RotateCcw } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import BackButton from '../components/common/BackButton'
import Button from '../components/common/Button'
import PrioritySelect from '../components/questions/PrioritySelect'
import QuestionTable from '../components/questions/QuestionTable'
import QuestionTabs from '../components/questions/QuestionTabs'
import { getApiMessage } from '../app/authApi'
import { saveSelection } from '../app/questionSelectionApi'
import {
  getSectionBResults,
  getSectionBStatus,
  startSectionBGeneration,
} from '../app/sectionBApi'
import { branches } from '../data/branches'
import { useExamPrep } from '../context/useExamPrep'
import { toggleCategorySelection } from '../utils/selection'

const emptySectionBState = {
  key: '',
  status: 'idle',
  questions: [],
  stage: '',
  error: '',
  model: '',
  generatedAt: '',
  unitCount: 0,
}

const pendingSectionBStatuses = ['idle', 'checking', 'queued', 'generating', 'validating']
const pollingSectionBStatuses = ['queued', 'generating', 'validating']

function matchesAcademic(result, academic) {
  return (
    result?.branchId === academic.branchId &&
    result?.year === academic.year &&
    result?.pattern === academic.pattern &&
    result?.semester === academic.semester &&
    result?.subject === academic.subject
  )
}

function sectionBKey(params) {
  return [
    params.branchId,
    params.year,
    params.pattern,
    params.semester,
    params.subject,
  ].join('|')
}

export default function QuestionsPage() {
  const navigate = useNavigate()
  const {
    academic,
    analysisResult,
    activeTab,
    setActiveTab,
    selectedIds,
    setSelectedIds,
    toggleQuestion,
    chooseAll,
  } = useExamPrep()
  const [notice, setNotice] = useState('')
  const [savingSelection, setSavingSelection] = useState(false)
  const [sectionBState, setSectionBState] = useState(emptySectionBState)
  const autoStartRef = useRef('')

  const result = matchesAcademic(analysisResult, academic) ? analysisResult : null
  const paperCount = result?.summary?.eligiblePapers ?? 0
  const totalQuestions = result?.summary?.totalQuestions ?? 0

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
  const academicKey = useMemo(() => sectionBKey(requestParams), [requestParams])
  const sectionB = sectionBState.key === academicKey ? sectionBState : emptySectionBState

  const loadSectionBResults = useCallback(async (params) => {
    const key = sectionBKey(params)
    const data = await getSectionBResults(params)
    const nextState = {
      key,
      status: 'completed',
      questions: data.questions ?? [],
      stage: '',
      error: '',
      model: data.summary?.model ?? '',
      generatedAt: data.summary?.generatedAt ?? '',
      unitCount: data.summary?.unitCount ?? 0,
    }
    setSectionBState((current) => (current.key === key ? nextState : current))
  }, [])

  const startSectionB = useCallback(async () => {
    const key = sectionBKey(requestParams)
    setSectionBState((current) =>
      current.key === key
        ? { ...current, status: 'queued', stage: 'Preparing Section B generation...', error: '' }
        : current,
    )
    try {
      const status = await startSectionBGeneration(requestParams)
      if (status.status === 'completed') {
        await loadSectionBResults(requestParams)
        return
      }
      setSectionBState((current) =>
        current.key === key
          ? {
              ...current,
              status: status.status,
              stage: status.stage || 'Preparing Section B generation...',
              error: status.error || '',
              model: status.model || current.model,
              unitCount: status.unitCount ?? current.unitCount,
            }
          : current,
      )
    } catch (error) {
      setSectionBState((current) =>
        current.key === key
          ? {
              ...current,
              status: 'failed',
              stage: '',
              error: getApiMessage(error, 'Could not start Section B generation.'),
            }
          : current,
      )
    }
  }, [requestParams, loadSectionBResults])

  useEffect(() => {
    let cancelled = false
    const key = sectionBKey(requestParams)
    autoStartRef.current = ''
    setSectionBState({ ...emptySectionBState, key, status: 'checking' })
    if (!requestParams.subject) {
      setSectionBState({ ...emptySectionBState, key, status: 'not_started' })
      return undefined
    }

    getSectionBStatus(requestParams)
      .then(async (status) => {
        if (cancelled) return
        if (status.status === 'completed') {
          await loadSectionBResults(requestParams)
          return
        }
        setSectionBState((current) =>
          current.key === key
            ? {
                ...current,
                status: status.status,
                stage: status.stage || '',
                error: status.error || '',
                model: status.model || '',
                unitCount: status.unitCount ?? 0,
              }
            : current,
        )
      })
      .catch((error) => {
        if (cancelled) return
        setSectionBState((current) =>
          current.key === key
            ? {
                ...current,
                status: 'failed',
                stage: '',
                error: getApiMessage(error, 'Could not load Section B status.'),
              }
            : current,
        )
      })

    return () => {
      cancelled = true
    }
  }, [requestParams, loadSectionBResults])

  useEffect(() => {
    if (!pollingSectionBStatuses.includes(sectionB.status)) return undefined
    let cancelled = false
    const key = sectionB.key

    const poll = async () => {
      try {
        const status = await getSectionBStatus(requestParams)
        if (cancelled) return
        if (status.status === 'completed') {
          await loadSectionBResults(requestParams)
          return
        }
        setSectionBState((current) =>
          current.key === key
            ? {
                ...current,
                status: status.status,
                stage: status.stage || current.stage,
                error: status.error || '',
                model: status.model || current.model,
                unitCount: status.unitCount ?? current.unitCount,
              }
            : current,
        )
      } catch (error) {
        if (cancelled) return
        setSectionBState((current) =>
          current.key === key
            ? {
                ...current,
                status: 'failed',
                stage: '',
                error: getApiMessage(error, 'Could not check Section B progress.'),
              }
            : current,
        )
      }
    }

    const interval = window.setInterval(poll, 2000)
    return () => {
      cancelled = true
      window.clearInterval(interval)
    }
  }, [sectionB.status, sectionB.key, requestParams, loadSectionBResults])

  useEffect(() => {
    if (activeTab !== 'B' || sectionB.status !== 'not_started') return
    if (!requestParams.subject || autoStartRef.current === academicKey) return
    autoStartRef.current = academicKey
    startSectionB()
  }, [activeTab, sectionB.status, academicKey, requestParams.subject, startSectionB])

  const sectionBQuestions = useMemo(
    () =>
      (sectionB.questions ?? []).map((question) => ({
        id: `B-${question.id}`,
        section: 'B',
        text: question.text,
        marks: question.marks || '-',
        papers: 0,
        totalPapers: 0,
        priority: question.priority,
        years: [],
        unitNumber: question.unitNumber,
        topicName: question.topicName,
        sourceLabel: question.source,
      })),
    [sectionB.questions],
  )

  const questions = useMemo(() => {
    const sectionA = (result?.groups ?? []).map((group) => ({
      id: `A-${group.id}`,
      section: 'A',
      text: group.representativeQuestion,
      marks: group.marks || '-',
      papers: group.paperCount,
      totalPapers: paperCount,
      priority: group.priority,
      years: [...new Set(group.sources.map((source) => source.paperLabel))],
    }))
    return { A: sectionA, B: sectionBQuestions }
  }, [result, paperCount, sectionBQuestions])

  const currentQuestions = useMemo(() => questions[activeTab] ?? [], [questions, activeTab])
  const currentIds = currentQuestions.map((question) => question.id)
  const allCurrentSelected = currentIds.length > 0 && currentIds.every((id) => selectedIds.includes(id))
  const branchLabel = branches.find((branch) => branch.id === academic.branchId)?.label ?? '-'
  const sectionBPending = pendingSectionBStatuses.includes(sectionB.status)
  const priorityOptions = useMemo(
    () =>
      ['High', 'Medium', 'Low'].map((priority) => {
        const ids = currentQuestions
          .filter((question) => question.priority === priority)
          .map((question) => question.id)
        return {
          priority,
          ids,
          count: ids.length,
          selectedCount: ids.filter((id) => selectedIds.includes(id)).length,
        }
      }),
    [currentQuestions, selectedIds],
  )

  const togglePriority = (ids) => {
    if (ids.length === 0) return
    setNotice('')
    setSelectedIds((current) => toggleCategorySelection(current, ids))
  }

  const clearSelection = () => {
    setNotice('')
    setSelectedIds([])
  }

  const retrySectionB = () => {
    autoStartRef.current = academicKey
    startSectionB()
  }

  const continueToSelection = async () => {
    if (selectedIds.length === 0) {
      setNotice('Select at least one question to continue.')
      return
    }
    if (savingSelection) return
    setNotice('')
    setSavingSelection(true)
    try {
      const saved = await saveSelection({ ...requestParams, questionIds: selectedIds })
      const savedIds = Array.isArray(saved?.questionIds) ? saved.questionIds : selectedIds
      setSelectedIds(savedIds)
      navigate('/select-questions')
    } catch (error) {
      setNotice(getApiMessage(error, 'Could not save your selection. Please try again.'))
    } finally {
      setSavingSelection(false)
    }
  }

  return (
    <div className="page page-questions">
      <div className="page-heading-row">
        <BackButton to="/academic-details" />
        <span className="page-kicker">Question Selection</span>
      </div>
      <section className="card card-pad">
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12 }}>
          <div>
            <h1 className="card-heading">
              Important Questions for {academic.subject || 'Selected Subject'}
            </h1>
            <p className="card-subtitle">Review the grouped Section A questions extracted from actual PYQ papers.</p>
          </div>
          <span className="demo-chip">Actual PYQ analysis</span>
        </div>

        <div className="meta-strip">
          <span><strong>Branch:</strong> {branchLabel}</span>
          <span><strong>Year:</strong> {academic.year || '-'}</span>
          <span><strong>Pattern:</strong> {academic.pattern || '-'}</span>
          <span><strong>Papers Analysed:</strong> {paperCount}</span>
          <span><strong>Questions:</strong> {totalQuestions}</span>
        </div>

        {!result && (
          <p className="notice-text notice-info">
            No PYQ analysis is available for the current academic selection. Run the analysis again.
          </p>
        )}

        <QuestionTabs
          activeTab={activeTab}
          onChange={setActiveTab}
          counts={{ A: questions.A.length, B: questions.B.length }}
        />

        <div className="question-toolbar">
          <span>
            {activeTab === 'A'
              ? 'Section A questions are grouped from indexed question papers using text similarity.'
              : sectionB.status === 'completed'
                ? 'Section B questions are generated from the selected syllabus and checked against Section A to avoid PYQ copying.'
                : 'Section B questions are generated from the selected syllabus using the configured AI provider.'}
          </span>
          <span className="question-toolbar-actions">
            <strong style={{ color: 'var(--color-primary-dark)' }}>{selectedIds.length} selected</strong>
            <PrioritySelect
              options={priorityOptions}
              onToggle={togglePriority}
              onClear={clearSelection}
              hasSelection={selectedIds.length > 0}
            />
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => chooseAll(currentIds, !allCurrentSelected)}
              disabled={currentIds.length === 0}
            >
              {allCurrentSelected ? <RotateCcw size={13} /> : <CheckSquare size={13} />}
              {allCurrentSelected ? 'Clear section' : 'Select all'}
            </button>
          </span>
        </div>
        {notice && <p className="error-text" role="alert">{notice}</p>}

        {activeTab === 'B' && sectionB.status === 'completed' && (
          <p className="notice-text notice-success" style={{ marginTop: 8 }}>
            {sectionBQuestions.length} syllabus-based questions generated with {sectionB.model || 'the AI provider'}.
            Unit and topic references are included.
          </p>
        )}

        <div role="tabpanel" aria-label={activeTab === 'A' ? 'PYQ based questions' : 'Syllabus based questions'}>
          {activeTab === 'B' && sectionB.status !== 'completed' ? (
            <div className="section-b-state" role="status" aria-live="polite">
              {sectionBPending ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  <strong>
                    {sectionB.status === 'idle' || sectionB.status === 'checking'
                      ? 'Checking Section B questions'
                      : 'Generating Section B questions'}
                  </strong>
                  <p className="notice-text notice-info">
                    {sectionB.stage || 'Preparing the selected syllabus and AI provider.'}
                  </p>
                </>
              ) : sectionB.status === 'failed' ? (
                <>
                  <strong>Section B generation failed</strong>
                  <p className="notice-text notice-error">{sectionB.error}</p>
                  <Button variant="secondary" onClick={retrySectionB}>
                    Retry Section B generation
                  </Button>
                </>
              ) : (
                <>
                  <strong>Generate syllabus-based practice questions</strong>
                  <p className="notice-text">
                    This uses the selected syllabus and the configured AI provider ({sectionB.model || 'Gemini Flash'}).
                  </p>
                  <Button onClick={retrySectionB}>Generate Section B</Button>
                </>
              )}
            </div>
          ) : (
            <QuestionTable
              questions={currentQuestions}
              selectedIds={selectedIds}
              onToggle={toggleQuestion}
              section={activeTab}
            />
          )}
        </div>

        <div className="actions-right">
          <Button onClick={continueToSelection} disabled={savingSelection}>
            {savingSelection ? 'Saving selection...' : 'Continue to Selection'} <ArrowRight size={16} />
          </Button>
        </div>
      </section>
    </div>
  )
}
