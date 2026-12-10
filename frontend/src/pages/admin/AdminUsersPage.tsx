import { useEffect, useState } from 'react'
import { Search, SlidersHorizontal, X } from 'lucide-react'
import { useAdminAccessContext } from '../../features/admin/adminAccessContext'
import type { AdminUser, AdminUserFilters } from '../../features/admin/adminApi'
import { useAdminUsers } from '../../features/admin/adminQueries'
import { AdminError, AdminLoading } from '../../features/admin/components/AdminDataStates'
import { AdminUserActionDialog } from '../../features/admin/components/AdminUserActionDialog'
import type { AdminUserAction } from '../../features/admin/components/AdminUserActionDialog'
import { UsersTable } from '../../features/admin/components/UsersTable'

const PAGE_SIZE = 20
const inputClass = 'rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none focus:border-violet-700 focus:ring-4 focus:ring-violet-900/10'

export function AdminUsersPage() {
  const access = useAdminAccessContext()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [filters, setFilters] = useState<Pick<AdminUserFilters, 'status' | 'role' | 'date_from' | 'date_to' | 'ordering'>>({ status: 'all', role: 'all', date_from: '', date_to: '', ordering: '-date_joined' })
  const [activeAction, setActiveAction] = useState<{ action: AdminUserAction; user: AdminUser } | null>(null)

  useEffect(() => {
    const timer = window.setTimeout(() => { setDebouncedSearch(search.trim()); setPage(1) }, 300)
    return () => window.clearTimeout(timer)
  }, [search])

  const query = useAdminUsers({
    page,
    page_size: PAGE_SIZE,
    search: debouncedSearch || undefined,
    status: filters.status,
    role: filters.role,
    date_from: filters.date_from || undefined,
    date_to: filters.date_to || undefined,
    ordering: filters.ordering,
  })

  function setFilter<K extends keyof typeof filters>(key: K, value: (typeof filters)[K]) {
    setPage(1)
    setFilters((current) => ({ ...current, [key]: value }))
  }

  function clearFilters() {
    setSearch('')
    setDebouncedSearch('')
    setFilters({ status: 'all', role: 'all', date_from: '', date_to: '', ordering: '-date_joined' })
    setPage(1)
  }

  if (query.isPending) return <AdminLoading text="Завантажуємо користувачів…" />
  if (query.isError) return <AdminError error={query.error} retry={() => void query.refetch()} />
  const data = query.data

  return <section className="space-y-5">
    <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"><div><p className="mb-2 text-sm font-semibold text-violet-800">Акаунти сервісу</p><h1 className="text-3xl font-bold tracking-tight text-slate-950">Користувачі</h1><p className="mt-2 text-slate-500">Пошук, статуси й адміністративні дії з серверною пагінацією.</p></div><p className="text-sm font-semibold text-slate-600">Знайдено: {data.count.toLocaleString('uk-UA')}</p></header>
    <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <label className="block text-xs font-semibold text-slate-500 sm:col-span-2">Пошук користувачів<div className="relative mt-1.5"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Пошук за email, ім’ям, прізвищем або ID" className={`${inputClass} w-full pl-9`} /></div></label>
        <label className="text-xs font-semibold text-slate-500">Статус<select value={filters.status} onChange={(event) => setFilter('status', event.target.value as typeof filters.status)} className={`${inputClass} mt-1.5 w-full`}><option value="all">Усі користувачі</option><option value="active">Активні</option><option value="blocked">Заблоковані</option></select></label>
        <label className="text-xs font-semibold text-slate-500">Роль<select value={filters.role} onChange={(event) => setFilter('role', event.target.value as typeof filters.role)} className={`${inputClass} mt-1.5 w-full`}><option value="all">Усі ролі</option><option value="user">Користувачі</option><option value="admin">Адміністратори</option><option value="superuser">Суперкористувачі</option></select></label>
        <label className="text-xs font-semibold text-slate-500">Реєстрація від<input type="date" value={filters.date_from} onChange={(event) => setFilter('date_from', event.target.value)} className={`${inputClass} mt-1.5 w-full`} /></label>
        <label className="text-xs font-semibold text-slate-500">Реєстрація до<input type="date" value={filters.date_to} onChange={(event) => setFilter('date_to', event.target.value)} className={`${inputClass} mt-1.5 w-full`} /></label>
        <label className="text-xs font-semibold text-slate-500">Сортувати<select value={filters.ordering} onChange={(event) => setFilter('ordering', event.target.value)} className={`${inputClass} mt-1.5 w-full`}><option value="-date_joined">Нові спочатку</option><option value="date_joined">Старі спочатку</option><option value="-last_login">Останній вхід</option><option value="last_login">Найдавніший вхід</option><option value="email">Email А–Я</option><option value="-email">Email Я–А</option><option value="first_name">Ім’я А–Я</option><option value="-first_name">Ім’я Я–А</option></select></label>
        <div className="flex items-end"><button type="button" onClick={clearFilters} className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50"><X size={15} />Очистити фільтри</button></div>
      </div>
      <p className="mt-3 flex items-center gap-1.5 text-xs text-slate-400"><SlidersHorizontal size={13} />Фільтри, пошук і сортування виконуються на сервері.</p>
    </section>

    <UsersTable users={data.results} count={data.count} page={page} pageSize={PAGE_SIZE} access={access} onPageChange={setPage} onAction={(action, user) => setActiveAction({ action, user })} />
    {activeAction && <AdminUserActionDialog key={`${activeAction.action}:${activeAction.user.id}`} action={activeAction.action} user={activeAction.user} onClose={() => setActiveAction(null)} onCompleted={() => { if (activeAction.action === 'delete' && data.results.length === 1 && page > 1) setPage((current) => current - 1) }} />}
  </section>
}
