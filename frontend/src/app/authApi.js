import { apiClient } from './apiClient'

export async function signup(payload) {
  const { data } = await apiClient.post('/api/auth/signup', payload)
  return data
}

export async function login(payload) {
  const { data } = await apiClient.post('/api/auth/login', payload)
  return data
}

export async function logout() {
  const { data } = await apiClient.post('/api/auth/logout')
  return data
}

export async function getMe() {
  const { data } = await apiClient.get('/api/auth/me')
  return data
}

export function getApiMessage(error, fallback = 'Something went wrong. Please try again.') {
  const data = error?.response?.data
  const detail = data?.detail ?? data?.message

  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (typeof item === 'string' ? item : item?.msg))
      .filter(Boolean)
    if (messages.length > 0) return messages.join(' ')
  }
  if (typeof data === 'string' && data.trim()) return data
  if (error?.code === 'ERR_NETWORK') return 'Cannot connect to the local server. Start the backend and try again.'
  return fallback
}
