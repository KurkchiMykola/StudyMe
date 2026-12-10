import { LogOut, Menu, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useState } from 'react'
import { useAuth } from '../../features/auth/useAuth'

interface HeaderProps {
  onMenuClick: () => void
}

export function Header({ onMenuClick }: HeaderProps) {
  const { user, logout } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function handleLogout() {
    setBusy(true)
    setError('')
    try {
      await logout()
    } catch {
      setError('Сесію завершено локально, але сервер не підтвердив вихід.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <header className="sticky top-0 z-20 flex h-[68px] items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-7 lg:px-10">
      <button
        type="button"
        aria-label="Відкрити меню"
        onClick={onMenuClick}
        className="grid size-10 place-items-center rounded-xl text-slate-600 hover:bg-slate-100 lg:hidden"
      >
        <Menu size={20} />
      </button>
      <p className="hidden text-sm font-medium text-slate-500 lg:block">Особистий кабінет</p>
      {error && <span role="alert" className="mr-3 hidden text-xs text-rose-700 md:inline">{error}</span>}
      <div className="ml-auto flex items-center gap-2 sm:gap-4">
        <Link to="/settings" className="hidden items-center gap-2 text-sm font-medium text-slate-600 hover:text-blue-950 sm:flex">
          <span className="grid size-8 place-items-center rounded-full bg-blue-50 text-blue-900"><UserRound size={16} /></span>
          <span className="max-w-40 truncate">{user?.first_name || user?.email}</span>
        </Link>
        <button type="button" onClick={() => void handleLogout()} disabled={busy} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-50 hover:text-slate-900 disabled:opacity-60" title="Вийти з акаунта">
          <LogOut size={16} /><span className="hidden sm:inline">{busy ? 'Вихід…' : 'Вийти'}</span>
        </button>
      </div>
    </header>
  )
}
