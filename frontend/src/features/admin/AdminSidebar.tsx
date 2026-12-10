import { BookOpen, ClipboardList, LayoutDashboard, LogOut, ScrollText, Settings, Shield } from 'lucide-react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { useAuth } from '../auth/useAuth'
import type { AdminAccess, AdminPermission } from './adminApi'

const navigation: { to: string; label: string; permission: AdminPermission; icon: typeof LayoutDashboard; end?: boolean }[] = [
  { to: '/admin-panel', label: 'Dashboard', permission: 'view_admin_dashboard', icon: LayoutDashboard, end: true },
  { to: '/admin-panel/users', label: 'Користувачі', permission: 'view_users', icon: ClipboardList },
  { to: '/admin-panel/audit-log', label: 'Журнал дій', permission: 'view_audit_logs', icon: ScrollText },
]

export function AdminSidebar({ access, open, onNavigate }: { access: AdminAccess; open: boolean; onNavigate: () => void }) {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const [leaving, setLeaving] = useState(false)
  const [error, setError] = useState('')
  const can = (permission: AdminPermission) => access.role === 'superuser' || access.permissions.includes(permission)

  async function signOut() {
    setLeaving(true)
    setError('')
    try { await logout() } catch { setError('Сесію завершено локально.') } finally { setLeaving(false); navigate('/login', { replace: true }) }
  }

  return <aside className={`fixed inset-y-0 left-0 z-40 flex w-[268px] flex-col overflow-y-auto overscroll-contain border-r border-white/10 bg-[#111827] px-4 py-5 text-white transition-transform lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
    <Link to="/admin-panel" onClick={onNavigate} className="mb-9 flex items-center gap-3 px-2"><span className="grid size-10 place-items-center rounded-xl bg-violet-500 text-white"><Shield size={20} /></span><span><span className="block text-lg font-bold tracking-tight">StudyMe</span><span className="block text-xs text-slate-400">Керування сервісом</span></span></Link>
    <p className="mb-2 px-3 text-[11px] font-bold uppercase tracking-[0.12em] text-slate-500">Адміністрування</p>
    <nav aria-label="Навігація адмінпанелі" className="space-y-1">{navigation.filter((item) => can(item.permission)).map(({ to, label, icon: Icon, end }) => <NavLink key={to} to={to} end={end} onClick={onNavigate} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${isActive ? 'bg-violet-400/15 text-violet-100' : 'text-slate-300 hover:bg-white/5 hover:text-white'}`}><Icon size={18} strokeWidth={1.9} />{label}</NavLink>)}</nav>
    <div className="mt-auto space-y-3">
      <Link to="/dashboard" onClick={onNavigate} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white"><BookOpen size={18} />Повернутися до StudyMe</Link>
      <div className="rounded-2xl border border-white/10 bg-white/5 p-3.5"><div className="flex items-center gap-3"><span className="grid size-9 shrink-0 place-items-center rounded-full bg-violet-400/15 text-sm font-bold text-violet-100">{(access.first_name || access.email).slice(0, 1).toUpperCase()}</span><div className="min-w-0"><p className="truncate text-sm font-semibold text-white">{`${access.first_name} ${access.last_name}`.trim() || 'Адміністратор'}</p><p className="truncate text-xs text-slate-400">{access.email}</p></div></div><div className="mt-3 flex items-center justify-between"><span className="rounded-full bg-violet-400/15 px-2.5 py-1 text-[11px] font-semibold text-violet-100">{access.role === 'superuser' ? 'Суперкористувач' : 'Адміністратор'}</span><Link to="/settings" aria-label="Налаштування профілю" className="text-slate-400 hover:text-white"><Settings size={16} /></Link></div>{error && <p role="alert" className="mt-2 text-xs text-rose-300">{error}</p>}</div>
      <button type="button" onClick={() => void signOut()} disabled={leaving} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white disabled:opacity-60"><LogOut size={18} />{leaving ? 'Виходимо…' : 'Вийти'}</button>
    </div>
  </aside>
}
