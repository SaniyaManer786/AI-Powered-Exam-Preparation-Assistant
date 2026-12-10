import { apiClient } from './apiClient'

export async function getSavedSelection(params) {
  const { data } = await apiClient.get('/api/question-selection', { params })
  return data
}

export async function saveSelection(payload) {
  const { data } = await apiClient.put('/api/question-selection', payload)
  return data
}
