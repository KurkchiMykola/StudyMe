import { useEffect, useState } from 'react'
import { Search, ScrollText, X } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import type { AdminAction, AdminAuditFilters } from '../../features/admin/adminApi'
import { useAdminAudit } from '../../features/admin/adminQueries'
import { AdminError, AdminLoading } from '../../features/admin/components/AdminDataStates'
import { AuditLogTable } from '../../features/admin/components/AuditLogTable'

const PAGE_SIZE = 25
const inputClass = 'rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none focus:border-violet-700 focus:ring-4 focus:ring-violet-900/10'

export function AdminAuditLogPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const targetId = searchParams.get('target_user_id') || ''
  const [page, setPage] = useState(1)
  const [email, setEmail] = useState('')
  const [debouncedEmail, setDebouncedEmail] = useState('')
  const [filters, setFilters] = useState({ action: '' as AdminAction | '', actor_id: '', date_from: '', date_to: '' })
  useEffect(() => { const timer = window.setTimeout(() => { setDebouncedEmail(email.trim()); setPage(1) }, 300); return () => window.clearTimeout(timer) }, [email])
  const queryFilters: AdminAuditFilters = { page, page_size: PAGE_SIZE, action: filters.action, actor_id: filters.actor_id || undefined, target_user_id: targetId ? Number(targetId) : undefined, search: debouncedEmail || undefined, date_from: filters.date_from || undefined, date_to: filters.date_to || undefined }
  const query = useAdminAudit(queryFilters)
  function setFilter<K extends keyof typeof filters>(key: K, value: (typeof filters)[K]) { setPage(1); setFilters((current) => ({ ...current, [key]: value })) }
  function clearFilters() { setEmail(''); setDebouncedEmail(''); setFilters({ action: '', actor_id: '', date_from: '', date_to: '' }); setPage(1); setSearchParams({}) }
  if (query.isPending) return <AdminLoading text="Завантажуємо незмінний журнал дій…" />
  if (query.isError) return <AdminError error={query.error} retry={() => void query.refetch()} />
  const data = query.data

  return <section className="space-y-5"><header><p className="mb-2 flex items-center gap-2 text-sm font-semibold text-violet-800"><ScrollText size={16} />Аудит системи</p><h1 className="text-3xl font-bold tracking-tight text-slate-950">Журнал адміністративних дій</h1><p className="mt-2 text-slate-500">Історія блокувань, змін облікових записів, ролей і видалень.</p></header>
    <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <label className="block text-xs font-semibold text-slate-500 sm:col-span-2">Email цільового користувача<div className="relative mt-1.5"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input aria-label="Пошук за email цільового користувача" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="Введіть email" className={`${inputClass} w-full pl-9`} /></div></label>
        <label className="text-xs font-semibold text-slate-500">Тип дії<select value={filters.action} onChange={(event) => setFilter('action', event.target.value as AdminAction | '')} className={`${inputClass} mt-1.5 w-full`}><option value="">Усі дії</option><option value="USER_CREATED">Створення</option><option value="USER_BLOCKED">Блокування</option><option value="USER_UNBLOCKED">Розблокування</option><option value="USER_UPDATED">Редагування</option><option value="USER_DELETED">Видалення</option><option value="USER_ROLE_CHANGED">Зміна ролі</option></select></label>
        <label className="text-xs font-semibold text-slate-500">ID адміністратора<input type="number" min="1" value={filters.actor_id} onChange={(event) => setFilter('actor_id', event.target.value)} placeholder="Усі" className={`${inputClass} mt-1.5 w-full`} /></label>
        <label className="text-xs font-semibold text-slate-500">Від<input type="date" value={filters.date_from} onChange={(event) => setFilter('date_from', event.target.value)} className={`${inputClass} mt-1.5 w-full`} /></label>
        <label className="text-xs font-semibold text-slate-500">До<input type="date" value={filters.date_to} onChange={(event) => setFilter('date_to', event.target.value)} className={`${inputClass} mt-1.5 w-full`} /></label>
        <div className="flex items-end sm:col-span-2">
          <button type="button" onClick={clearFilters} className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50 sm:w-auto"><X size={15} />Очистити фільтри</button>
        </div>
      </div>
      {targetId && <p className="mt-3 text-xs text-violet-800">Фільтр за історичним ID користувача {targetId} <button type="button" onClick={() => setSearchParams({})} className="font-semibold underline">Скинути</button></p>}
    </section>
    <AuditLogTable entries={data.results} count={data.count} page={page} pageSize={PAGE_SIZE} onPageChange={setPage} />
  </section>
}
