import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Contracts from './pages/Contracts'
import Upload from './pages/Upload'
import ContractDetail from './pages/ContractDetail'
import Obligations from './pages/Obligations'
import Timeline from './pages/Timeline'
import ReviewQueue from './pages/ReviewQueue'
import Compare from './pages/Compare'
import Assistant from './pages/Assistant'
import TrustEval from './pages/TrustEval'
import AuditTrail from './pages/AuditTrail'
import Settings from './pages/Settings'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/contracts" element={<Contracts />} />
          <Route path="/upload" element={<Upload />} />
          <Route path="/contracts/:id" element={<ContractDetail />} />
          <Route path="/obligations" element={<Obligations />} />
          <Route path="/timeline" element={<Timeline />} />
          <Route path="/review" element={<ReviewQueue />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/assistant" element={<Assistant />} />
          <Route path="/trust" element={<TrustEval />} />
          <Route path="/audit" element={<AuditTrail />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
