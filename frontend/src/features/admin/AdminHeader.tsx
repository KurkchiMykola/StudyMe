import { Menu } from 'lucide-react'
import { useLocation } from 'react-router-dom'

const headings: [string, string][] = [
  ['/admin-panel/users/', 'Користувач'],
  ['/admin-panel/users', 'Користувачі'],
  ['/admin-panel/audit-log', 'Журнал адміністративних дій'],
  ['/admin-panel', 'Огляд системи'],
]

export function AdminHeader({ onMenuClick, name, email }: { onMenuClick: () => void; name: string; email: string }) {
  const location = useLocation()
  const title = headings.find(([prefix]) => location.pathname.startsWith(prefix))?.[1] ?? 'Адмінпанель'
  return <header className="sticky top-0 z-20 flex h-[68px] items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-7 lg:px-9"><button type="button" aria-label="Відкрити меню адміністратора" onClick={onMenuClick} className="grid size-10 place-items-center rounded-xl text-slate-600 hover:bg-slate-100 lg:hidden"><Menu size={20} /></button><div className="hidden lg:block"><p className="text-[11px] font-bold uppercase tracking-[0.12em] text-violet-700">Адміністративна панель</p><p className="text-sm font-semibold text-slate-800">{title}</p></div><div className="ml-auto flex items-center gap-3"><div className="hidden text-right sm:block"><p className="text-sm font-semibold text-slate-800">{name || 'Адміністратор'}</p><p className="text-xs text-slate-500">{email}</p></div><span className="grid size-9 place-items-center rounded-full bg-violet-50 text-sm font-bold text-violet-900">{(name || email).slice(0, 1).toUpperCase()}</span></div></header>
}
