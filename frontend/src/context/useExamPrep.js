import { useContext } from 'react'
import { ExamPrepContext } from './ExamPrepContextCore'

export function useExamPrep() {
  const context = useContext(ExamPrepContext)
  if (!context) throw new Error('useExamPrep must be used inside ExamPrepProvider')
  return context
}
