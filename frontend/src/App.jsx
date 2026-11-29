import { Navigate, Route, Routes } from 'react-router-dom'

import MainLayout from './layouts/MainLayout'
import DashboardPage from './pages/DashboardPage'
import JobsPage from './pages/JobsPage'
import ScreeningPage from './pages/ScreeningPage'
import ScreeningResultsPage from './pages/ScreeningResultsPage'
import CandidateDetailPage from './pages/CandidateDetailPage'

function App() {
  return (
    <Routes>
      <Route path="/" element={<MainLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="screening" element={<ScreeningPage />} />
        <Route path="screening/:sessionId" element={<ScreeningResultsPage />} />
        <Route path="screening/result/:resultId" element={<CandidateDetailPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default App

