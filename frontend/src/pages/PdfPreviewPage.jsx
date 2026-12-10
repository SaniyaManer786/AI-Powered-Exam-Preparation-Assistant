import { CheckCircle2, Download, Eye, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getAnswerGenerationResults } from '../app/answerApi'
import { getApiMessage } from '../app/authApi'
import PdfDocument from '../components/answers/PdfDocument'
import BackButton from '../components/common/BackButton'
import Button from '../components/common/Button'
import { useExamPrep } from '../context/useExamPrep'
import { downloadPdfBlob } from '../utils/pdf'
import { buildPdfStorageKey, loadPdfBlob } from '../utils/pdfStorage'

export default function PdfPreviewPage() {
  const navigate = useNavigate()
  const {
    user,
    academic,
    academicReady,
    generatedAnswers,
    setGeneratedAnswers,
    pdfBlob,
    setPdfBlob,
    pdfReady,
    setPdfReady,
    resetDemo,
  } = useExamPrep()
  const [downloading, setDownloading] = useState(false)
  const [downloaded, setDownloaded] = useState(false)
  const [restoringPdf, setRestoringPdf] = useState(true)
  const [error, setError] = useState('')
  const downloadingRef = useRef(false)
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

  useEffect(() => {
    if (!user.id || !academicReady) return undefined
    let active = true
    setRestoringPdf(true)
    loadPdfBlob(pdfStorageKey)
      .then((saved) => {
        if (!active || !saved) return
        setPdfBlob(saved)
        setPdfReady(true)
      })
      .catch(() => {})
      .finally(() => {
        if (active) setRestoringPdf(false)
      })
    return () => {
      active = false
    }
  }, [academicReady, pdfStorageKey, setPdfBlob, setPdfReady, user.id])

  const completedAnswers = useMemo(
    () => generatedAnswers.filter((item) => item.status === 'completed' && item.answer),
    [generatedAnswers],
  )

  const downloadPdf = () => {
    if (downloadingRef.current) return
    if (!pdfBlob) {
      setError('Create and preview the PDF before downloading it.')
      return
    }
    downloadingRef.current = true
    setDownloading(true)
    setError('')
    try {
      downloadPdfBlob(pdfBlob, academic)
      setDownloaded(true)
    } catch (requestError) {
      setError(getApiMessage(requestError, 'Could not download the PDF file.'))
    } finally {
      downloadingRef.current = false
      setDownloading(false)
    }
  }

  const startNewSession = () => {
    resetDemo()
    navigate('/login')
  }

  return (
    <div className="page page-pdf">
      <div className="page-heading-row">
        <BackButton to="/document-ready" />
        <div className="page-heading-copy">
          <h1 className="card-heading">PDF Preview</h1>
          <p className="card-subtitle">
            {restoringPdf
              ? 'Restoring the saved PDF...'
              : downloaded
                ? 'The PDF was downloaded to your device.'
                : pdfReady
                  ? 'Review the generated PDF, then download it when you are ready.'
                  : 'No saved PDF was found. Create and preview it again.'}
          </p>
        </div>
        {(downloaded || pdfReady) && (
          <span className="count-badge">
            <CheckCircle2 size={15} /> {downloaded ? 'PDF downloaded' : 'PDF ready'}
          </span>
        )}
      </div>

      {error && <p className="notice-text notice-error" role="alert">{error}</p>}

      <div style={{ marginTop: 20 }} className="pdf-stage">
        <div className="pdf-toolbar">
          <span className="demo-chip">RAG answer document</span>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <Button variant="secondary" onClick={() => navigate('/answers-preview')}>
              <Eye size={15} /> View Answers
            </Button>
            <Button variant="secondary" onClick={startNewSession}>
              <RotateCcw size={15} /> New Session
            </Button>
            <Button onClick={downloadPdf} disabled={downloading || !pdfBlob}>
              <Download size={15} /> {downloading ? 'Preparing...' : 'Download'}
            </Button>
          </div>
        </div>
        <div className="pdf-scroll">
          {restoringPdf ? (
            <div className="empty-state">Restoring the saved PDF...</div>
          ) : !pdfBlob ? (
            <div className="empty-state">
              <p>No saved PDF is available. Return to the success page to create it again.</p>
              <Button onClick={() => navigate('/document-ready')}>Create PDF</Button>
            </div>
          ) : completedAnswers.length === 0 ? (
            <div className="empty-state">No completed answers are available for the PDF.</div>
          ) : (
            <PdfDocument academic={academic} answers={completedAnswers} />
          )}
        </div>
      </div>
    </div>
  )
}
