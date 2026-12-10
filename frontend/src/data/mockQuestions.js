export const demoNotice = 'Illustrative demo questions for UI preview only. Not taken from real question papers.'

const pyqQuestions = [
  {
    id: 'A1',
    section: 'A',
    text: 'Explain the fundamental architecture of the system with the help of a neat labelled diagram.',
    marks: 8,
    papers: 7,
    totalPapers: 10,
    priority: 'High',
    years: ['2025', '2024', '2023'],
    topic: 'Architecture',
  },
  {
    id: 'A2',
    section: 'A',
    text: 'Describe the working principle of the process and list its main advantages and limitations.',
    marks: 5,
    papers: 5,
    totalPapers: 10,
    priority: 'Medium',
    years: ['2025', '2023'],
    topic: 'Working principle',
  },
  {
    id: 'A3',
    section: 'A',
    text: 'Differentiate between the two approaches with suitable examples and a comparison table.',
    marks: 5,
    papers: 4,
    totalPapers: 10,
    priority: 'Medium',
    years: ['2024', '2022'],
    topic: 'Comparison',
  },
  {
    id: 'A4',
    section: 'A',
    text: 'State and explain the important theorem. Mention one engineering application.',
    marks: 3,
    papers: 3,
    totalPapers: 10,
    priority: 'Low',
    years: ['2024'],
    topic: 'Theory',
  },
  {
    id: 'A5',
    section: 'A',
    text: 'Solve the given numerical using the standard method and interpret the result.',
    marks: 10,
    papers: 6,
    totalPapers: 10,
    priority: 'High',
    years: ['2025', '2024', '2022'],
    topic: 'Numericals',
  },
  {
    id: 'A6',
    section: 'A',
    text: 'Write a short note on the recent application of this concept in engineering practice.',
    marks: 3,
    papers: 2,
    totalPapers: 10,
    priority: 'Low',
    years: ['2023'],
    topic: 'Applications',
  },
]

const syllabusQuestions = [
  {
    id: 'B1',
    section: 'B',
    text: 'Draw a flowchart for the procedure and explain each step in your own words.',
    marks: 5,
    papers: 0,
    totalPapers: 10,
    priority: 'Not Found',
    years: [],
    topic: 'Syllabus topic 1',
  },
  {
    id: 'B2',
    section: 'B',
    text: 'Explain how the concept is applied in a simple real-world case study.',
    marks: 8,
    papers: 0,
    totalPapers: 10,
    priority: 'Not Found',
    years: [],
    topic: 'Syllabus topic 2',
  },
  {
    id: 'B3',
    section: 'B',
    text: 'List the key terms used in this unit and give one example for each term.',
    marks: 3,
    papers: 0,
    totalPapers: 10,
    priority: 'Not Found',
    years: [],
    topic: 'Syllabus topic 3',
  },
  {
    id: 'B4',
    section: 'B',
    text: 'Discuss the advantages, limitations and future scope of this technique.',
    marks: 10,
    papers: 0,
    totalPapers: 10,
    priority: 'Not Found',
    years: [],
    topic: 'Syllabus topic 4',
  },
]

export const mockQuestions = {
  A: pyqQuestions,
  B: syllabusQuestions,
}

export const allQuestions = [...pyqQuestions, ...syllabusQuestions]

export function getQuestionById(id) {
  return allQuestions.find((question) => question.id === id)
}

export function formatFrequency(question) {
  if (question.section === 'B') return 'Not in demo PYQs'
  const percent = Math.round((question.papers / question.totalPapers) * 100)
  return `${question.papers} / ${question.totalPapers} (${percent}%)`
}
