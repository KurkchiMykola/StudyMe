import { Link } from 'react-router-dom'
import type { AdminAuditEntry, AdminPage } from '../adminApi'
import { actionLabels, formatAdminDate } from '../adminPresentation'
import { AdminEmpty } from './AdminDataStates'
import { AdminPaginationControls } from './AdminPaginationControls'

export function AuditLogTable({ data, entries, count, page = 1, pageSize = 10, onPageChange }: { data?: AdminPage<AdminAuditEntry>; entries?: AdminAuditEntry[]; count?: number; page?: number; pageSize?: number; onPageChange?: (page: number) => void }) {
  const rows = data?.results ?? entries ?? []
  const total = data?.count ?? count ?? rows.length
  return <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
    {rows.length ? <div className="overflow-x-auto"><table className="w-full min-w-[800px] text-left text-sm"><thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Час</th><th className="px-4 py-3">Дія</th><th className="px-4 py-3">Адміністратор</th><th className="px-4 py-3">Цільовий акаунт</th><th className="px-4 py-3">Причина</th></tr></thead><tbody className="divide-y divide-slate-100">{rows.map((entry) => <tr key={entry.id} className="align-top"><td className="whitespace-nowrap px-4 py-4 text-slate-600">{formatAdminDate(entry.created_at)}</td><td className="px-4 py-4"><span className="rounded-full bg-violet-50 px-2.5 py-1 text-xs font-semibold text-violet-800">{actionLabels[entry.action]}</span></td><td className="px-4 py-4"><p className="font-medium text-slate-800">{entry.actor_name || 'Адміністратор видалений'}</p><p className="text-xs text-slate-500">{entry.actor_email_snapshot}</p></td><td className="px-4 py-4"><Link to={`/admin-panel/users/${entry.target_user_id}`} className="font-medium text-violet-800 hover:underline">{entry.target_email}</Link><p className="text-xs text-slate-500">ID {entry.target_user_id}</p></td><td className="max-w-xs whitespace-normal px-4 py-4 text-slate-600">{entry.reason || '—'}</td></tr>)}</tbody></table></div> : <div className="p-6"><AdminEmpty title="Записів у журналі немає" detail="Адміністративні операції з’являться тут." /></div>}
    {onPageChange && <AdminPaginationControls count={total} page={page} pageSize={pageSize} onPageChange={onPageChange} />}
  </section>
}
