import type { ReactNode } from 'react'
import { Navigate, NavLink, Outlet, Route, Routes, useNavigate } from 'react-router-dom'
import { getToken, setToken } from './api'
import DashboardPage from './pages/DashboardPage'
import SettingsPage from './pages/SettingsPage'
import LogsPage from './pages/LogsPage'
import LoginPage from './pages/LoginPage'

function Shell() {
  const navigate = useNavigate()
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">VJ</span>
          <div>
            <strong>VIBE-JIN</strong>
            <small>Bybit Autobot</small>
          </div>
        </div>
        <nav>
          <NavLink to="/" end>
            대시보드
          </NavLink>
          <NavLink to="/settings">전략 설정</NavLink>
          <NavLink to="/logs">로그</NavLink>
        </nav>
        <button
          className="ghost"
          onClick={() => {
            setToken(null)
            navigate('/login')
          }}
        >
          로그아웃
        </button>
      </aside>
      <main className="main">
        <Outlet />
      </main>
    </div>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  if (!getToken()) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <RequireAuth>
            <Shell />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="logs" element={<LogsPage />} />
      </Route>
    </Routes>
  )
}
