import { apiClient } from './apiClient'

export async function getCatalogBranches() {
  const { data } = await apiClient.get('/api/catalog/branches')
  return data
}

export async function getCatalogYears(branchId) {
  const { data } = await apiClient.get('/api/catalog/years', { params: { branchId } })
  return data
}

export async function getCatalogPatterns(branchId, year) {
  const { data } = await apiClient.get('/api/catalog/patterns', { params: { branchId, year } })
  return data
}

export async function getCatalogSemesters(branchId, year, pattern) {
  const { data } = await apiClient.get('/api/catalog/semesters', {
    params: { branchId, year, pattern },
  })
  return data
}

export async function getCatalogSubjects(branchId, year, pattern, semester) {
  const { data } = await apiClient.get('/api/catalog/subjects', {
    params: { branchId, year, pattern, semester },
  })
  return data
}

export async function getIngestionStatus() {
  const { data } = await apiClient.get('/api/ingestion/status')
  return data
}