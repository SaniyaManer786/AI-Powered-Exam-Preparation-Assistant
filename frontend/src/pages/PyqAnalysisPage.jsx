import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getApiMessage } from '../app/authApi'
import { runPyqAnalysis } from '../app/pyqAnalysisApi'
import BackButton from '../components/common/BackButton'
import ProgressBar from '../components/common/ProgressBar'
import StepList from '../components/common/StepList'
import ProcessingIllustration from '../components/illustrations/ProcessingIllustration'
import { useExamPrep } from '../context/useExamPrep'

const steps = [
  'Reading Question Papers',
  'Identifying & Grouping Questions',
  'Calculating Frequency & Priority',
  'Mapping with Syllabus',
]

export default function PyqAnalysisPage() {
  const navigate = useNavigate()
  const { academic, academicReady, setAnalysisResult } = useExamPrep()
  const [progress, setProgress] = useState(4)
  const [error, setError] = useState('')
  const started = useRef(false)

  useEffect(() => {
    if (!academicReady) return undefined
    if (!academic.branchId || !academic.year || !academic.pattern || !academic.semester || !academic.subject) {
      navigate('/academic-details', { replace: true })
      return undefined
    }
    if (started.current) return undefined
    started.current = true
    let active = true
    const timer = window.setInterval(() => {
      setProgress((current) => Math.min(92, current + 7))
    }, 350)

    runPyqAnalysis({
      branchId: academic.branchId,
      year: academic.year,
      pattern: academic.pattern,
      semester: academic.semester,
      subject: academic.subject,
    })
      .then((result) => {
        if (!active) return
        window.clearInterval(timer)
        setAnalysisResult(result)
        setProgress(100)
        window.setTimeout(() => {
          if (active) navigate('/questions')
        }, 500)
      })
      .catch((requestError) => {
        if (!active) return
        window.clearInterval(timer)
        setError(getApiMessage(requestError, 'Could not analyse PYQs for this subject.'))
      })

    return () => {
      active = false
      window.clearInterval(timer)
      started.current = false
    }
  }, [academic, academicReady, navigate, setAnalysisResult])

  const activeIndex = Math.min(3, Math.max(0, Math.floor((progress - 1) / 25)))

  return (
    <div className="page page-narrow">
      <div className="page-heading-row">
        <BackButton to="/academic-details" />
        <span className="page-kicker">Analysing PYQs</span>
      </div>
      <section className="card processing-card">
        <div className="mx-auto" style={{ width: 104 }}>
          <ProcessingIllustration />
        </div>
        <h2>Please Wait, We are Analysing the PYQ&apos;s ...</h2>
        <p>Extracting Section A questions from the indexed question papers.</p>
        <span className="demo-chip" style={{ marginTop: 10 }}>Actual source PDFs</span>
        <StepList steps={steps} activeIndex={activeIndex} />
        <ProgressBar value={progress} label={`Analysing ${academic.subject || 'selected subject'} question papers`} />
        {error && (
          <p className="notice-text notice-error" role="alert">
            {error}
          </p>
        )}
      </section>
    </div>
  )
}
