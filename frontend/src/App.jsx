
import { Navigate, Route, Routes } from 'react-router-dom'

import HomePage from './pages/HomePage'
import WorkspacePage from './pages/WorkspacePage'
import FindingsPage from './pages/FindingsPage'
import FactCheckPage from './pages/FactCheckPage'
import ReportPage from './pages/ReportPage'

import {
  ResearchMemoryPage,
  SavedReportsPage,
  SettingsPage,
} from './pages/CollectionPages'

import { NotFoundState } from './components/EmptyStates'
import AppShell from './components/AppShell'

function NotFoundPage() {
  return (
    <AppShell>
      <NotFoundState />
    </AppShell>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/research/:id" element={<WorkspacePage />} />
      <Route path="/research/:id/findings" element={<FindingsPage />} />
      <Route path="/research/:id/fact-check" element={<FactCheckPage />} />
      <Route path="/research/:id/report" element={<ReportPage />} />

      <Route path="/saved" element={<SavedReportsPage />} />
      <Route path="/memory" element={<ResearchMemoryPage />} />
      <Route path="/settings" element={<SettingsPage />} />

      <Route path="/research" element={<Navigate to="/" replace />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
