import { branches } from '../data/branches'

export function buildDocumentData(academic, selectedQuestions, answers) {
  const branchLabel = branches.find((branch) => branch.id === academic.branchId)?.label ?? '-'
  return {
    academic: {
      ...academic,
      branchLabel,
    },
    selectedQuestions,
    answers,
  }
}
