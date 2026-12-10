import { apiClient } from './apiClient'

export async function getAnswerQuestions(params) {
  const { data } = await apiClient.get('/api/answer-generation/questions', { params })
  return data
}

export async function startAnswerGeneration(payload) {
  const { data } = await apiClient.post('/api/answer-generation/generate', payload)
  return data
}

export async function getAnswerGenerationStatus(params) {
  const { data } = await apiClient.get('/api/answer-generation/status', { params })
  return data
}

export async function getAnswerGenerationResults(params) {
  const { data } = await apiClient.get('/api/answer-generation/results', { params })
  return data
}

export async function regenerateAnswer(itemId) {
  const { data } = await apiClient.post(
    `/api/answer-generation/items/${itemId}/regenerate`,
  )
  return data
}

export async function saveAnswer(itemId, answer) {
  const { data } = await apiClient.patch(
    `/api/answer-generation/items/${itemId}`,
    { answer },
  )
  return data
}

export async function getAnswerAsset(itemId, assetIndex) {
  const { data } = await apiClient.get(
    `/api/answer-generation/items/${itemId}/assets/${assetIndex}`,
    { responseType: 'blob' },
  )
  return data
}
