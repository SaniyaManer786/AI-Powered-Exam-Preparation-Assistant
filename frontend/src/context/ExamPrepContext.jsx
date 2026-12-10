import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { getAcademicProfile } from '../app/academicApi'
import { getApiMessage, getMe, login as loginRequest, logout as logoutRequest, signup as signupRequest } from '../app/authApi'
import { getSavedSelection, saveSelection } from '../app/questionSelectionApi'
import { clearPdfBlobs } from '../utils/pdfStorage'
import { ExamPrepContext } from './ExamPrepContextCore'

const emptyUser = { id: null, name: '', email: '' }

const emptyAcademic = {
  name: '',
  branchId: '',
  branchLabel: '',
  year: '',
  pattern: '',
  semester: '',
  subject: '',
}

function normalizeAcademic(profile) {
  return {
    name: profile?.name ?? '',
    branchId: profile?.branchId ?? '',
    branchLabel: profile?.branchLabel ?? '',
    year: profile?.year ?? '',
    pattern: profile?.pattern ?? '',
    semester: profile?.semester ?? '',
    subject: profile?.subject ?? '',
  }
}

function normalizeUser(user) {
  return {
    id: user?.id ?? null,
    name: user?.name ?? '',
    email: user?.email ?? '',
  }
}

function selectionStorageKey(userId, academic) {
  if (!userId || !academic.branchId || !academic.subject) return ''
  return [
    'examprep:selected',
    userId,
    academic.branchId,
    academic.year,
    academic.pattern,
    academic.semester,
    academic.subject,
  ].join(':')
}

function normalizeSelectionIds(value) {
  if (!Array.isArray(value)) return []
  const seen = new Set()
  const result = []
  for (const item of value) {
    if (typeof item !== 'string') continue
    const id = item.trim().toUpperCase()
    if (!id || seen.has(id)) continue
    seen.add(id)
    result.push(id)
  }
  return result
}

function readStoredSelection(key) {
  if (!key) return []
  try {
    return normalizeSelectionIds(JSON.parse(window.localStorage.getItem(key) || '[]'))
  } catch {
    return []
  }
}

export function ExamPrepProvider({ children }) {
  const [user, setUser] = useState(emptyUser)
  const [authStatus, setAuthStatus] = useState('loading')
  const [authReturnPath, setAuthReturnPath] = useState('/login')
  const [academic, setAcademic] = useState(emptyAcademic)
  const [academicReady, setAcademicReady] = useState(false)
  const [academicLoadError, setAcademicLoadError] = useState('')
  const [hasAcademicProfile, setHasAcademicProfile] = useState(false)
  const [activeTab, setActiveTab] = useState('A')
  const [selectedIds, setSelectedIds] = useState([])
  const [selectionHydrated, setSelectionHydrated] = useState(false)
  const [selectionReady, setSelectionReady] = useState(false)
  const [selectionPersisted, setSelectionPersisted] = useState(true)
  const selectionSaveTimer = useRef(null)
  const [generatedAnswers, setGeneratedAnswers] = useState([])
  const [analysisResult, setAnalysisResult] = useState(null)
  const [pdfBlob, setPdfBlob] = useState(null)
  const [pdfReady, setPdfReady] = useState(false)

  const selectionKey = useMemo(
    () => selectionStorageKey(user.id, academic),
    [user.id, academic],
  )

  const selectionParams = useMemo(() => {
    if (!user.id || !academic.branchId || !academic.subject) return null
    return {
      branchId: academic.branchId,
      year: academic.year,
      pattern: academic.pattern,
      semester: academic.semester,
      subject: academic.subject,
    }
  }, [user.id, academic])

  const clearWorkflow = useCallback(() => {
    setAcademic(emptyAcademic)
    setAcademicReady(false)
    setAcademicLoadError('')
    setHasAcademicProfile(false)
    setActiveTab('A')
    setSelectedIds([])
    setGeneratedAnswers([])
    setAnalysisResult(null)
    setPdfBlob(null)
    setPdfReady(false)
    clearPdfBlobs().catch(() => {})
  }, [])

  const resetDemo = useCallback(() => {
    if (selectionKey) {
      try {
        window.localStorage.removeItem(selectionKey)
      } catch {
        // Local storage is optional; the in-memory workflow still resets.
      }
    }
    clearWorkflow()
    setUser(emptyUser)
    setAuthStatus('unauthenticated')
    setAuthReturnPath('/login')
  }, [clearWorkflow, selectionKey])

  const loadAcademicProfile = useCallback(async () => {
    setAcademicReady(false)
    setAcademicLoadError('')
    try {
      const profile = await getAcademicProfile()
      setAcademic(normalizeAcademic(profile))
      setHasAcademicProfile(true)
    } catch (error) {
      setAcademic(emptyAcademic)
      setHasAcademicProfile(false)
      if (error?.response?.status !== 404) {
        setAcademicLoadError(getApiMessage(error, 'Could not load saved academic details.'))
      }
    } finally {
      setAcademicReady(true)
    }
  }, [])

  const markAcademicProfileSaved = useCallback(() => {
    setHasAcademicProfile(true)
    setAcademicLoadError('')
  }, [])

  const login = useCallback(
    async (credentials) => {
      const data = await loginRequest(credentials)
      const nextUser = normalizeUser(data.user)
      setUser(nextUser)
      setAuthStatus('authenticated')
      await loadAcademicProfile()
      return nextUser
    },
    [loadAcademicProfile],
  )

  const signup = useCallback(async (payload) => {
    return signupRequest(payload)
  }, [])

  const logout = useCallback(async () => {
    try {
      await logoutRequest()
    } finally {
      resetDemo()
    }
  }, [resetDemo])

  useEffect(() => {
    let active = true
    getMe()
      .then(async (data) => {
        if (!active) return
        setUser(normalizeUser(data.user))
        await loadAcademicProfile()
        if (!active) return
        setAuthStatus('authenticated')
      })
      .catch(() => {
        if (!active) return
        setUser(emptyUser)
        setAuthStatus('unauthenticated')
      })
    return () => {
      active = false
    }
  }, [loadAcademicProfile])

  useEffect(() => {
    let active = true
    setSelectionHydrated(false)
    setSelectionReady(false)

    const stored = academicReady ? readStoredSelection(selectionKey) : []
    setSelectedIds(stored)
    setSelectionHydrated(true)

    if (!academicReady || !selectionKey || !selectionParams) {
      setSelectionReady(true)
      return () => {
        active = false
      }
    }

    getSavedSelection(selectionParams)
      .then((result) => {
        if (!active) return
        const saved = normalizeSelectionIds(result?.questionIds)
        if (saved.length > 0) {
          setSelectedIds(saved)
        } else if (stored.length > 0) {
          saveSelection({ ...selectionParams, questionIds: stored }).catch(() => {})
        }
        setSelectionReady(true)
      })
      .catch(() => {
        if (active) setSelectionReady(true)
      })

    return () => {
      active = false
    }
  }, [academicReady, selectionKey, selectionParams])

  useEffect(() => {
    if (!selectionHydrated || !selectionReady || !selectionKey || !selectionParams) return undefined
    try {
      window.localStorage.setItem(selectionKey, JSON.stringify(selectedIds))
      setSelectionPersisted(true)
    } catch {
      setSelectionPersisted(false)
      // Persistence is best-effort; the backend copy still keeps the selection.
    }

    if (selectionSaveTimer.current) window.clearTimeout(selectionSaveTimer.current)
    selectionSaveTimer.current = window.setTimeout(() => {
      selectionSaveTimer.current = null
      saveSelection({ ...selectionParams, questionIds: selectedIds }).catch(() => {})
    }, 300)

    return () => {
      if (selectionSaveTimer.current) {
        window.clearTimeout(selectionSaveTimer.current)
        selectionSaveTimer.current = null
      }
    }
  }, [selectedIds, selectionHydrated, selectionReady, selectionKey, selectionParams])

  const value = useMemo(() => {
    const toggleQuestion = (id) => {
      const clean = String(id || '').trim().toUpperCase()
      if (!clean) return
      setSelectedIds((current) =>
        current.includes(clean)
          ? current.filter((item) => item !== clean)
          : [...new Set([...current, clean])],
      )
    }

    const chooseAll = (ids, shouldSelect) => {
      const cleanIds = [...new Set((ids || []).map((id) => String(id || '').trim().toUpperCase()).filter(Boolean))]
      setSelectedIds((current) => {
        const base = shouldSelect
          ? [...new Set([...current, ...cleanIds])]
          : current.filter((id) => !cleanIds.includes(id))
        return base
      })
    }

    const updateAcademic = (updates) => {
      setAcademic((current) => ({ ...current, ...updates }))
    }

    return {
      user,
      authStatus,
      isAuthenticated: authStatus === 'authenticated' && Boolean(user.id),
      login,
      signup,
      logout,
      authReturnPath,
      setAuthReturnPath,
      academic,
      setAcademic,
      updateAcademic,
      academicReady,
      academicLoadError,
      hasAcademicProfile,
      loadAcademicProfile,
      markAcademicProfileSaved,
      activeTab,
      setActiveTab,
      selectedIds,
      setSelectedIds,
      selectionReady,
      selectionPersisted,
      toggleQuestion,
      chooseAll,
      generatedAnswers,
      setGeneratedAnswers,
      analysisResult,
      setAnalysisResult,
      pdfBlob,
      setPdfBlob,
      pdfReady,
      setPdfReady,
      paperCount: analysisResult?.summary?.eligiblePapers ?? 0,
      totalQuestions: analysisResult?.summary?.totalQuestions ?? 0,
      resetDemo,
    }
  }, [
    user,
    authStatus,
    login,
    signup,
    logout,
    authReturnPath,
    academic,
    academicReady,
    academicLoadError,
    hasAcademicProfile,
    loadAcademicProfile,
    markAcademicProfileSaved,
    activeTab,
    selectedIds,
    selectionReady,
    selectionPersisted,
    generatedAnswers,
    analysisResult,
    pdfBlob,
    pdfReady,
    resetDemo,
  ])

  return <ExamPrepContext.Provider value={value}>{children}</ExamPrepContext.Provider>
}







