import type { ReactNode } from 'react'
import { Route, Routes } from 'react-router-dom'
import { AppShell } from './components/AppShell'
import { ToastProvider } from './components/ToastProvider'
import CandidateDetail from './pages/CandidateDetail'
import Candidates from './pages/Candidates'
import Dashboard from './pages/Dashboard'
import Discovery from './pages/Discovery'
import Export from './pages/Export'
import Jobs from './pages/Jobs'
import Landing from './pages/Landing'

function Console({ children }: { children: ReactNode }) {
  return <AppShell>{children}</AppShell>
}

export default function App() {
  return (
    <ToastProvider>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/dashboard" element={<Console><Dashboard /></Console>} />
        <Route path="/discovery" element={<Console><Discovery /></Console>} />
        <Route path="/jobs" element={<Console><Jobs /></Console>} />
        <Route path="/candidates" element={<Console><Candidates /></Console>} />
        <Route path="/candidates/:id" element={<Console><CandidateDetail /></Console>} />
        <Route path="/export" element={<Console><Export /></Console>} />
        <Route path="*" element={<Landing />} />
      </Routes>
    </ToastProvider>
  )
}
