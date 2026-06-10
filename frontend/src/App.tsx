import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider, RequireAuth, useAuth } from './context/AuthContext'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { Button } from './components/ui/Button'

/** Placeholder workspace — replaced by the document workspace next. */
function WorkspacePlaceholder() {
  const { user, logout } = useAuth()
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4">
      <p className="text-slate-700">
        Signed in as <span className="font-semibold">{user?.email}</span>
      </p>
      <Button variant="secondary" onClick={logout}>
        Sign out
      </Button>
    </main>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <WorkspacePlaceholder />
              </RequireAuth>
            }
          />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
