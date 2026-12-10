import { apiClient } from './apiClient'

export async function getAcademicProfile() {
  const { data } = await apiClient.get('/api/academic/profile')
  return data
}

export async function createAcademicProfile(payload) {
  const { data } = await apiClient.post('/api/academic/profile', payload)
  return data
}

export async function updateAcademicProfile(payload) {
  const { data } = await apiClient.put('/api/academic/profile', payload)
  return data
}

export async function saveAcademicProfile(payload, hasSavedProfile) {
  if (hasSavedProfile) {
    try {
      return await updateAcademicProfile(payload)
    } catch (error) {
      if (error?.response?.status !== 404) throw error
    }
  }

  try {
    return await createAcademicProfile(payload)
  } catch (error) {
    if (error?.response?.status !== 409) throw error
  }
  return updateAcademicProfile(payload)
}
