// import axios from 'axios'

// const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL
// const browserBaseUrl =
//   typeof window === 'undefined'
//     ? 'http://127.0.0.1:8000'
//     : `${window.location.protocol}//${window.location.hostname}:8000`

// export const apiClient = axios.create({
//   baseURL: (configuredBaseUrl || browserBaseUrl).replace(/\/$/, ''),
//   timeout: 30000,
//   withCredentials: true,
// })




import axios from 'axios'

export const apiClient = axios.create({
  baseURL: 'https://ai-powered-exam-preparation-assistant.onrender.com',
  timeout: 30000,
  withCredentials: true,
})

