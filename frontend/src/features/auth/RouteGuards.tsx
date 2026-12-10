import { LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from './useAuth'

function AuthLoading() {
  return (
    <main className="grid min-h-screen place-items-center bg-[#f5f7fb] text-sm font-medium text-slate-500">
      <span className="inline-flex items-center gap-2"><LoaderCircle size={18} className="animate-spin" /> Перевіряємо сесію…</span>
    </main>
  )
}

export function ProtectedRoute() {
  const { status } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <AuthLoading />
  if (status === 'unauthenticated') return <Navigate to="/login" replace state={{ from: location }} />
  return <Outlet />
}

export function GuestRoute({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  if (status === 'loading') return <AuthLoading />
  if (status === 'authenticated') return <Navigate to="/dashboard" replace />
  return children
}
