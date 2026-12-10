import { AlertTriangle, LoaderCircle, RefreshCw } from 'lucide-react'
import axios from 'axios'
import { Link, Navigate, Outlet } from 'react-router-dom'
import { useAdminAccess } from './adminQueries'

export function AdminRoute() {
  const accessQuery = useAdminAccess()

  if (accessQuery.isPending) return <div className="grid min-h-screen place-items-center bg-slate-950 text-sm font-medium text-slate-300"><span className="inline-flex items-center gap-2"><LoaderCircle size={18} className="animate-spin" />Перевіряємо адміністративні права…</span></div>
  if (accessQuery.isError) {
    const status = axios.isAxiosError(accessQuery.error) ? accessQuery.error.response?.status : undefined
    if (status === 401) return <Navigate to="/login" replace />
    return <AdminAccessDenied retry={() => void accessQuery.refetch()} />
  }
  return <Outlet context={accessQuery.data} />
}

function AdminAccessDenied({ retry }: { retry: () => void }) {
  return <main className="grid min-h-screen place-items-center bg-slate-950 px-5 py-10"><section className="max-w-md rounded-3xl border border-white/10 bg-white p-8 text-center shadow-2xl"><span className="mx-auto grid size-12 place-items-center rounded-2xl bg-rose-50 text-rose-700"><AlertTriangle size={22} /></span><h1 className="mt-4 text-2xl font-bold text-slate-950">Доступ заборонено</h1><p role="alert" className="mt-2 text-sm leading-6 text-slate-600">Ваш обліковий запис не має адміністративних дозволів для цієї панелі.</p><div className="mt-6 flex justify-center gap-3"><button type="button" onClick={retry} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700"><RefreshCw size={15} />Повторити</button><Link to="/dashboard" className="rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white">До кабінету</Link></div></section></main>
}
