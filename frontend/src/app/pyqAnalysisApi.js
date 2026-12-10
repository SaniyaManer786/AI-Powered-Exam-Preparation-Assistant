import { apiClient } from './apiClient'

export async function runPyqAnalysis(payload) {
  const { data } = await apiClient.post('/api/pyq-analysis/run', payload)
  return data
}

export async function getPyqAnalysisResults(params) {
  const { data } = await apiClient.get('/api/pyq-analysis/results', { params })
  return data
}

export async function getPyqAnalysisStatus(params) {
  const { data } = await apiClient.get('/api/pyq-analysis/status', { params })
  return data
}
