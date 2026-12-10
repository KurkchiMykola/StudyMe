import { Ban, Eye, Pencil, ShieldCheck, Trash2, UserRoundCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { AdminAccess, AdminUser } from '../adminApi'
import { formatAdminDate, roleLabels } from '../adminPresentation'
import { AdminEmpty } from './AdminDataStates'
import { AdminPaginationControls } from './AdminPaginationControls'
import type { AdminUserAction } from './AdminUserActionDialog'

export function UsersTable({ users, count, page, pageSize, access, onPageChange, onAction }: {
  users: AdminUser[]
  count: number
  page: number
  pageSize: number
  access: AdminAccess
  onPageChange: (page: number) => void
  onAction: (action: AdminUserAction, user: AdminUser) => void
}) {
  const can = (permission: AdminAccess['permissions'][number]) => access.role === 'superuser' || access.permissions.includes(permission)
  return <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
    {users.length ? <div className="overflow-x-auto"><table className="w-full min-w-[980px] text-left text-sm"><thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">ID</th><th className="px-4 py-3">Користувач</th><th className="px-4 py-3">Реєстрація</th><th className="px-4 py-3">Останній вхід</th><th className="px-4 py-3">Статус</th><th className="px-4 py-3">Роль</th><th className="px-4 py-3">Дії</th></tr></thead><tbody className="divide-y divide-slate-100">{users.map((user) => {
      const protectedTarget = user.role === 'superuser' && access.role !== 'superuser'
      const self = user.id === access.id
      return <tr key={user.id} className="align-top hover:bg-slate-50/60"><td className="px-4 py-4 font-mono text-xs text-slate-500">{user.id}</td><td className="px-4 py-4"><p className="font-semibold text-slate-900">{`${user.first_name} ${user.last_name}`.trim() || 'Без імені'}</p><p className="mt-0.5 text-xs text-slate-500">{user.email}</p></td><td className="px-4 py-4 text-slate-600">{formatAdminDate(user.date_joined)}</td><td className="px-4 py-4 text-slate-600">{formatAdminDate(user.last_login)}</td><td className="px-4 py-4"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${user.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'}`}>{user.is_active ? 'Активний' : 'Заблокований'}</span></td><td className="px-4 py-4"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${user.role === 'superuser' ? 'bg-violet-100 text-violet-900' : user.role === 'admin' ? 'bg-blue-50 text-blue-800' : 'bg-slate-100 text-slate-600'}`}>{roleLabels[user.role]}</span></td><td className="px-4 py-3"><div className="flex items-center gap-1"><Link to={`/admin-panel/users/${user.id}`} aria-label={`Переглянути ${user.email}`} title="Переглянути" className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-900"><Eye size={16} /></Link>{can('manage_users') && !protectedTarget && <button type="button" aria-label={`Редагувати ${user.email}`} title="Редагувати" onClick={() => onAction('edit', user)} className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-blue-50 hover:text-blue-800"><Pencil size={15} /></button>}{can('block_users') && !protectedTarget && !self && <button type="button" aria-label={`${user.is_active ? 'Заблокувати' : 'Розблокувати'} ${user.email}`} title={user.is_active ? 'Заблокувати' : 'Розблокувати'} onClick={() => onAction(user.is_active ? 'block' : 'unblock', user)} className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-amber-50 hover:text-amber-800">{user.is_active ? <Ban size={15} /> : <UserRoundCheck size={15} />}</button>}{can('manage_admin_roles') && access.role === 'superuser' && !self && <button type="button" aria-label={`Змінити роль ${user.email}`} title="Змінити роль" onClick={() => onAction('role', user)} className="grid size-8 place-items-center rounded-lg text-violet-700 hover:bg-violet-50"><ShieldCheck size={15} /></button>}{can('delete_users') && !protectedTarget && !self && <button type="button" aria-label={`Видалити ${user.email}`} title="Видалити" onClick={() => onAction('delete', user)} className="grid size-8 place-items-center rounded-lg text-rose-600 hover:bg-rose-50"><Trash2 size={15} /></button>}</div></td></tr>
    })}</tbody></table></div> : <div className="p-6"><AdminEmpty title="Користувачів не знайдено" detail="Спробуйте змінити пошуковий запит або фільтри." /></div>}
    <AdminPaginationControls count={count} page={page} pageSize={pageSize} onPageChange={onPageChange} />
  </section>
}
