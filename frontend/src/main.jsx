import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { ExamPrepProvider } from './context/ExamPrepContext'
import './styles/tokens.css'
import './styles/global.css'

const queryClient = new QueryClient()

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <ExamPrepProvider>
          <App />
        </ExamPrepProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
