import catalog from './academic-catalog.json'

export const branches = [
  { id: 'FE', label: 'FE - First Year Engineering', folder: 'First Year' },
  { id: 'AIDs', label: 'AIDs - Artificial Intelligence and Data Science', folder: 'Artificial Intelligence and Data Science' },
  { id: 'AIML', label: 'AIML - Artificial Intelligence and Machine Learning', folder: 'Artificial Intelligence and Machine Learning' },
  { id: 'CIVIL', label: 'CIVIL - Civil Engineering', folder: 'Civil Engineering' },
  { id: 'COMP', label: 'COMP - Computer Engineering', folder: 'Computer Engineering' },
  { id: 'ENTC', label: 'ENTC - Electronics and Telecommunication', folder: 'E & TC Engineering' },
  { id: 'ELECTRICAL', label: 'ELECTRICAL - Electrical Engineering', folder: 'Electrical Engineering' },
  { id: 'ELECTRONICS & COMP', label: 'ELECTRONICS & COMP - Electronics and Computer Engineering', folder: 'Electronics & Computer Engineering' },
  { id: 'IT', label: 'IT - Information Technology', folder: 'IT Engineering' },
  { id: 'MECH', label: 'MECH - Mechanical Engineering', folder: 'Mechanical Engineering' },
  { id: 'ROBOTICS', label: 'ROBOTICS - Robotics Engineering', folder: 'Robotics and Automation' },
]

const displayedYears = ['FE', 'SE', 'TE', 'BE']

const semesterMap = {
  FE: ['Semester 1', 'Semester 2'],
  SE: ['Semester 3', 'Semester 4'],
  TE: ['Semester 5', 'Semester 6'],
  BE: ['Semester 7', 'Semester 8'],
}

function normalizeYear(year) {
  if (year === 'First Year') return 'FE'
  return year
}

function catalogFor(branchId, year, pattern) {
  const branch = branches.find((item) => item.id === branchId)
  if (!branch) return []
  return catalog.filter(
    (entry) =>
      entry.branchFolder === branch.folder &&
      (!year || normalizeYear(entry.year) === year) &&
      (!pattern || entry.pattern === pattern),
  )
}

export function getYears(branchId) {
  const available = new Set(catalogFor(branchId).map((entry) => normalizeYear(entry.year)))
  return displayedYears.filter((year) => available.has(year))
}

export function getPatterns(branchId, year) {
  const patterns = catalogFor(branchId, year).map((entry) => entry.pattern)
  return [...new Set(patterns)].sort()
}

export function getSemesters(year) {
  return semesterMap[year] ?? []
}

export function getSubjects(branchId, year, pattern, semester) {
  const entries = catalogFor(branchId, year, pattern)
  const matches = entries.flatMap((entry) =>
    entry.subjects.filter((subject) => !semester || subject.semesters.includes(semester)),
  )
  const source = matches.length > 0 ? matches : entries.flatMap((entry) => entry.subjects)
  const byName = new Map()
  source.forEach((subject) => {
    const existing = byName.get(subject.subject)
    if (existing) {
      existing.papers += subject.papers
      existing.semesters = [...new Set([...existing.semesters, ...subject.semesters])]
    } else {
      byName.set(subject.subject, {
        name: subject.subject,
        papers: subject.papers,
        semesters: [...subject.semesters],
      })
    }
  })
  return [...byName.values()].sort((a, b) => a.name.localeCompare(b.name))
}

export function findSubjectMeta(branchId, year, pattern, semester, subjectName) {
  return getSubjects(branchId, year, pattern, semester).find((item) => item.name === subjectName)
}

export function getPaperCount(selection) {
  return findSubjectMeta(
    selection.branchId,
    selection.year,
    selection.pattern,
    selection.semester,
    selection.subject,
  )?.papers ?? 0
}

export const demoNotice = 'Demo data for UI preview only - not real PYQ analysis.'
