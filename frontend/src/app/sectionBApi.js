import { apiClient } from './apiClient'

export async function startSectionBGeneration(payload) {
  const { data } = await apiClient.post('/api/section-b/generate', payload)
  return data
}

export async function getSectionBStatus(params) {
  const { data } = await apiClient.get('/api/section-b/status', { params })
  return data
}

export async function getSectionBResults(params) {
  const { data } = await apiClient.get('/api/section-b/results', { params })
  return data
}
