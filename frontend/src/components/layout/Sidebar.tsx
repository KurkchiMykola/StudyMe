import { Activity, BarChart3, BookOpen, CalendarDays, ClipboardList, LayoutDashboard, Settings, Shield, Sparkles } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../../features/auth/useAuth'

interface SidebarProps {
  open: boolean
  onNavigate: () => void
}

const links = [
  { to: '/dashboard', label: 'Огляд', icon: LayoutDashboard, end: false },
  { to: '/analytics', label: 'Аналітика', icon: BarChart3, end: false },
  { to: '/subjects', label: 'Мої предмети', icon: BookOpen, end: false },
  { to: '/tasks', label: 'Мої завдання', icon: ClipboardList, end: false },
  { to: '/calendar', label: 'Календар', icon: CalendarDays, end: false },
  { to: '/optimization', label: 'Оптимізація плану', icon: Sparkles, end: false },
  { to: '/settings', label: 'Налаштування', icon: Settings, end: false },
  { to: '/api-check', label: 'Перевірка API', icon: Activity, end: false },
]

export function Sidebar({ open, onNavigate }: SidebarProps) {
  return (
    <aside className={`fixed inset-y-0 left-0 z-40 flex w-[260px] flex-col overflow-y-auto overscroll-contain border-r border-slate-200 bg-white px-4 py-5 transition-transform lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
      <NavLink to="/dashboard" onClick={onNavigate} className="mb-9 flex items-center gap-3 px-2">
        <span className="grid size-10 place-items-center rounded-xl bg-blue-950 text-white"><BookOpen size={20} /></span>
        <span>
          <span className="block text-lg font-bold tracking-tight text-slate-900">StudyMe</span>
          <span className="block text-xs text-slate-500">Навчальний простір</span>
        </span>
      </NavLink>

      <p className="mb-2 px-3 text-[11px] font-bold uppercase tracking-[0.12em] text-slate-400">Робочий простір</p>
      <nav aria-label="Головна навігація" className="space-y-1">
        {links.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${isActive ? 'bg-blue-50 text-blue-950' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'}`}
          >
            <Icon size={18} strokeWidth={1.9} />
            {label}
          </NavLink>
        ))}
        {/* The link is a convenience only; every admin API independently checks permissions. */}
        <AdminPanelLink onNavigate={onNavigate} />
      </nav>

      <div className="mt-auto rounded-2xl bg-slate-50 p-4">
        <p className="text-sm font-semibold text-slate-800">Основа готова</p>
        <p className="mt-1 text-xs leading-5 text-slate-500">Перевірте з’єднання з Backend у розділі API.</p>
      </div>
    </aside>
  )
}

function AdminPanelLink({ onNavigate }: { onNavigate: () => void }) {
  // Kept separate from route authorization; non-staff accounts never see this navigation item.
  const { user } = useAuth()
  if (!user?.is_staff) return null
  return <><div className="my-3 border-t border-slate-100" /><NavLink to="/admin-panel" onClick={onNavigate} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${isActive ? 'bg-violet-50 text-violet-950' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'}`}><Shield size={18} strokeWidth={1.9} />Адмінпанель</NavLink></>
}
