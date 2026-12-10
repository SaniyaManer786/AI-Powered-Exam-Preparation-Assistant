import { Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute, PublicOnlyRoute } from './components/auth/AuthGuards'
import AppLayout from './components/layout/AppLayout'
import GlobalBackground from './components/layout/GlobalBackground'
import AcademicDetailsPage from './pages/AcademicDetailsPage'
import AnswersPreviewPage from './pages/AnswersPreviewPage'
import DocumentReadyPage from './pages/DocumentReadyPage'
import GeneratingAnswersPage from './pages/GeneratingAnswersPage'
import LoginPage from './pages/LoginPage'
import PdfPreviewPage from './pages/PdfPreviewPage'
import PyqAnalysisPage from './pages/PyqAnalysisPage'
import QuestionsPage from './pages/QuestionsPage'
import SelectQuestionsPage from './pages/SelectQuestionsPage'
import SignupPage from './pages/SignupPage'

export default function App() {
  return (
    <>
      <GlobalBackground />
      <div className="app-content">
        <Routes>
          <Route path="/" element={<Navigate to="/login" replace />} />
          <Route path="/login" element={<PublicOnlyRoute><LoginPage /></PublicOnlyRoute>} />
          <Route path="/signup" element={<PublicOnlyRoute><SignupPage /></PublicOnlyRoute>} />
          <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
            <Route path="/academic-details" element={<AcademicDetailsPage />} />
            <Route path="/pyq-analysis" element={<PyqAnalysisPage />} />
            <Route path="/questions" element={<QuestionsPage />} />
            <Route path="/select-questions" element={<SelectQuestionsPage />} />
            <Route path="/generating-answers" element={<GeneratingAnswersPage />} />
            <Route path="/answers-preview" element={<AnswersPreviewPage />} />
            <Route path="/document-ready" element={<DocumentReadyPage />} />
            <Route path="/pdf-preview" element={<PdfPreviewPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </div>
    </>
  )
}
