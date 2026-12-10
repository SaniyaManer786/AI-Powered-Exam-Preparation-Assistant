import { useEffect, useMemo, useState } from 'react'
import { ArrowRight, BookOpenCheck } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { saveAcademicProfile } from '../app/academicApi'
import { getApiMessage } from '../app/authApi'
import {
  getCatalogBranches,
  getCatalogPatterns,
  getCatalogSemesters,
  getCatalogSubjects,
  getCatalogYears,
} from '../app/catalogApi'
import BackButton from '../components/common/BackButton'
import Button from '../components/common/Button'
import { SelectField, TextField } from '../components/common/Field'
import { useExamPrep } from '../context/useExamPrep'

export default function AcademicDetailsPage() {
  const {
    academic,
    updateAcademic,
    authReturnPath,
    academicReady,
    academicLoadError,
    hasAcademicProfile,
    markAcademicProfileSaved,
    setAnalysisResult,
  } = useExamPrep()
  const navigate = useNavigate()
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState({ tone: '', text: '' })
  const [catalog, setCatalog] = useState({
    branches: [],
    years: [],
    patterns: [],
    semesters: [],
    subjects: [],
  })
  const [loading, setLoading] = useState({
    branches: false,
    years: false,
    patterns: false,
    semesters: false,
    subjects: false,
  })
  const [catalogError, setCatalogError] = useState('')

  useEffect(() => {
    let active = true
    setLoading((current) => ({ ...current, branches: true }))
    getCatalogBranches()
      .then((branches) => {
        if (!active) return
        setCatalog((current) => ({ ...current, branches }))
        setCatalogError('')
      })
      .catch((error) => {
        if (!active) return
        setCatalogError(getApiMessage(error, 'Could not load syllabus catalog. Run ingestion first.'))
      })
      .finally(() => active && setLoading((current) => ({ ...current, branches: false })))
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!academic.branchId) {
      setCatalog((current) => ({ ...current, years: [], patterns: [], semesters: [], subjects: [] }))
      return
    }
    let active = true
    setLoading((current) => ({ ...current, years: true }))
    getCatalogYears(academic.branchId)
      .then((years) => {
        if (!active) return
        setCatalog((current) => ({ ...current, years }))
        setCatalogError('')
      })
      .catch((error) => active && setCatalogError(getApiMessage(error, 'Could not load years.')))
      .finally(() => active && setLoading((current) => ({ ...current, years: false })))
    return () => {
      active = false
    }
  }, [academic.branchId])

  useEffect(() => {
    if (!academic.branchId || !academic.year) {
      setCatalog((current) => ({ ...current, patterns: [], semesters: [], subjects: [] }))
      return
    }
    let active = true
    setLoading((current) => ({ ...current, patterns: true }))
    getCatalogPatterns(academic.branchId, academic.year)
      .then((patterns) => {
        if (!active) return
        setCatalog((current) => ({ ...current, patterns }))
        setCatalogError('')
      })
      .catch((error) => active && setCatalogError(getApiMessage(error, 'Could not load patterns.')))
      .finally(() => active && setLoading((current) => ({ ...current, patterns: false })))
    return () => {
      active = false
    }
  }, [academic.branchId, academic.year])

  useEffect(() => {
    if (!academic.branchId || !academic.year || !academic.pattern) {
      setCatalog((current) => ({ ...current, semesters: [], subjects: [] }))
      return
    }
    let active = true
    setLoading((current) => ({ ...current, semesters: true }))
    getCatalogSemesters(academic.branchId, academic.year, academic.pattern)
      .then((semesters) => {
        if (!active) return
        setCatalog((current) => ({ ...current, semesters }))
        setCatalogError('')
      })
      .catch((error) => active && setCatalogError(getApiMessage(error, 'Could not load semesters.')))
      .finally(() => active && setLoading((current) => ({ ...current, semesters: false })))
    return () => {
      active = false
    }
  }, [academic.branchId, academic.year, academic.pattern])

  useEffect(() => {
    if (!academic.branchId || !academic.year || !academic.pattern || !academic.semester) {
      setCatalog((current) => ({ ...current, subjects: [] }))
      return
    }
    let active = true
    setLoading((current) => ({ ...current, subjects: true }))
    getCatalogSubjects(academic.branchId, academic.year, academic.pattern, academic.semester)
      .then((subjects) => {
        if (!active) return
        setCatalog((current) => ({ ...current, subjects }))
        setCatalogError('')
      })
      .catch((error) => active && setCatalogError(getApiMessage(error, 'Could not load subjects.')))
      .finally(() => active && setLoading((current) => ({ ...current, subjects: false })))
    return () => {
      active = false
    }
  }, [academic.branchId, academic.year, academic.pattern, academic.semester])

  const years = useMemo(() => catalog.years, [catalog.years])
  const patterns = useMemo(() => catalog.patterns, [catalog.patterns])
  const semesters = useMemo(() => catalog.semesters, [catalog.semesters])
  const subjects = useMemo(() => catalog.subjects, [catalog.subjects])
  const selectedSubject = useMemo(
    () => subjects.find((item) => item.name === academic.subject),
    [subjects, academic.subject],
  )

  const change = (field, value) => {
    const resets = {
      branchId: { year: '', pattern: '', semester: '', subject: '', branchLabel: '' },
      year: { pattern: '', semester: '', subject: '' },
      pattern: { semester: '', subject: '' },
      semester: { subject: '' },
    }
    const branchLabel =
      field === 'branchId'
        ? catalog.branches.find((item) => item.id === value)?.label ?? ''
        : undefined
    setCatalog((current) => {
      if (field === 'branchId') {
        return { ...current, years: [], patterns: [], semesters: [], subjects: [] }
      }
      if (field === 'year') {
        return { ...current, patterns: [], semesters: [], subjects: [] }
      }
      if (field === 'pattern') {
        return { ...current, semesters: [], subjects: [] }
      }
      if (field === 'semester') {
        return { ...current, subjects: [] }
      }
      return current
    })
    updateAcademic({ ...resets[field], ...(branchLabel ? { branchLabel } : {}), [field]: value })
    setAnalysisResult(null)
    setErrors({})
  }

  const submit = async (event) => {
    event.preventDefault()
    if (saving) return

    const nextErrors = {}
    if (!academic.name.trim()) nextErrors.name = 'Name is required.'
    if (!academic.branchId) nextErrors.branchId = 'Select your branch.'
    if (!academic.year) nextErrors.year = 'Select your academic year.'
    if (!academic.pattern) nextErrors.pattern = 'Select your pattern.'
    if (!academic.semester) nextErrors.semester = 'Select your semester.'
    if (!academic.subject) nextErrors.subject = 'Select your subject.'
    setErrors(nextErrors)
    setNotice({ tone: '', text: '' })
    if (Object.keys(nextErrors).length > 0) return

    const branchLabel =
      academic.branchLabel ||
      catalog.branches.find((branch) => branch.id === academic.branchId)?.label ||
      academic.branchId

    setSaving(true)
    try {
      await saveAcademicProfile(
        {
          name: academic.name.trim(),
          branchId: academic.branchId,
          branchLabel,
          year: academic.year,
          pattern: academic.pattern,
          semester: academic.semester,
          subject: academic.subject,
        },
        hasAcademicProfile,
      )
      markAcademicProfileSaved()
      setNotice({ tone: 'success', text: 'Academic details saved.' })
      await new Promise((resolve) => setTimeout(resolve, 450))
      navigate('/pyq-analysis')
    } catch (error) {
      setNotice({
        tone: 'error',
        text: getApiMessage(error, 'Could not save academic details. Please try again.'),
      })
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="page page-academic academic-page">
      <div className="page-heading-row">
        <BackButton to={authReturnPath} />
        <span className="page-kicker">Step 1 of 5</span>
      </div>
      <section className="card card-pad">
        <div className="academic-head">
          <span className="section-icon" aria-hidden="true">
            <BookOpenCheck size={22} />
          </span>
          <div className="academic-intro">
            <h1 className="card-heading">Set Your Academic Details</h1>
            <p className="card-subtitle">
              Select the required information to generate subject-wise important questions.
            </p>
          </div>
          <span className="demo-chip">Syllabus catalog</span>
        </div>

        <form onSubmit={submit} noValidate>
          <div className="academic-grid">
            <TextField
              label="Name"
              placeholder="Enter your full name"
              value={academic.name}
              onChange={(event) => updateAcademic({ name: event.target.value })}
              error={errors.name}
            />
            <SelectField
              label="Branch / Department"
              placeholder={loading.branches ? 'Loading branches...' : 'Select branch'}
              options={catalog.branches.map((branch) => ({ value: branch.id, label: branch.label }))}
              value={academic.branchId}
              onChange={(event) => change('branchId', event.target.value)}
              error={errors.branchId}
              disabled={loading.branches}
            />
            <SelectField
              label="Year"
              placeholder={loading.years ? 'Loading years...' : 'Select academic year'}
              options={years}
              value={academic.year}
              onChange={(event) => change('year', event.target.value)}
              error={errors.year}
              disabled={!academic.branchId || loading.years}
            />
            <SelectField
              label="Pattern"
              placeholder={loading.patterns ? 'Loading patterns...' : 'Select pattern'}
              options={patterns}
              value={academic.pattern}
              onChange={(event) => change('pattern', event.target.value)}
              error={errors.pattern}
              disabled={!academic.branchId || !academic.year || loading.patterns}
            />
            <SelectField
              label="Semester"
              placeholder={loading.semesters ? 'Loading semesters...' : 'Select semester'}
              options={semesters}
              value={academic.semester}
              onChange={(event) => change('semester', event.target.value)}
              error={errors.semester}
              disabled={!academic.pattern || loading.semesters}
            />
            <SelectField
              label="Subject"
              placeholder={loading.subjects ? 'Loading subjects...' : 'Select subject'}
              options={subjects.map((subject) => ({
                value: subject.name,
                label:
                  subject.hasSyllabus === false ? `${subject.name} (PYQ only)` : subject.name,
              }))}
              value={academic.subject}
              onChange={(event) => change('subject', event.target.value)}
              error={errors.subject}
              disabled={!academic.semester || loading.subjects}
            />
          </div>

          {academic.subject && (
            <div className="meta-strip">
              <span><strong>Selected subject:</strong> {academic.subject}</span>
              <span>
                <strong>Available PYQ papers:</strong>{' '}
                {loading.subjects
                  ? 'Loading...'
                  : catalogError
                    ? 'Unavailable'
                    : selectedSubject?.papers ?? 0}
              </span>
            </div>
          )}

          {academic.subject && !loading.subjects && !catalogError && selectedSubject?.papers === 0 && (
            <p className="notice-text notice-info academic-notice">
              No PYQ papers are indexed for this subject yet.
            </p>
          )}

          {academic.subject && !loading.subjects && !catalogError && selectedSubject?.hasSyllabus === false && (
            <p className="notice-text notice-info academic-notice">
              PYQ-only subject: papers are indexed from the source folders for this year but the
              subject is not in the parsed syllabus. It remains selectable for PYQ analysis.
            </p>
          )}

          {!academicReady && (
            <p className="notice-text notice-info academic-notice">Loading saved academic details...</p>
          )}
          {catalogError && (
            <p className="notice-text notice-error academic-notice" role="alert">
              {catalogError}
            </p>
          )}
          {academicLoadError && (
            <p className="notice-text notice-error academic-notice" role="alert">
              {academicLoadError}
            </p>
          )}
          {notice.text && (
            <p
              className={`notice-text notice-${notice.tone} academic-notice`}
              role={notice.tone === 'error' ? 'alert' : 'status'}
            >
              {notice.text}
            </p>
          )}

          <div className="academic-actions">
            <Button type="submit" disabled={saving || !academicReady}>
              {saving ? (
                <>
                  <span className="spinner" aria-hidden="true" /> Saving...
                </>
              ) : (
                <>
                  Submit &amp; Analyse PYQs <ArrowRight size={16} />
                </>
              )}
            </Button>
          </div>
        </form>
      </section>
    </div>
  )
}
