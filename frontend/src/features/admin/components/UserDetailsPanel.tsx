import { Activity, Ban, CalendarDays, Pencil, ShieldCheck, Trash2, UserRoundCheck } from 'lucide-react'
import type { ReactNode } from 'react'
import type { AdminAccess, AdminUser, AdminUserActivity } from '../adminApi'
import { formatAdminDate, roleLabels } from '../adminPresentation'
import type { AdminUserAction } from './AdminUserActionDialog'

export function UserDetailsPanel({ user, activity, access, onAction, children }: { user: AdminUser; activity: AdminUserActivity; access: AdminAccess; onAction: (action: AdminUserAction) => void; children?: ReactNode }) {
  const can = (permission: AdminAccess['permissions'][number]) => access.role === 'superuser' || access.permissions.includes(permission)
  const protectedTarget = user.role === 'superuser' && access.role !== 'superuser'
  const self = user.id === access.id
  const statItems = [
    ['Предмети', activity.subject_count],
    ['Завдання', activity.task_count],
    ['Виконані завдання', activity.completed_task_count],
    ['Навчальні плани', activity.plan_count],
    ['Навчальні сесії', activity.session_count],
    ['Фактичний час', `${(activity.actual_study_minutes / 60).toFixed(1)} год`],
  ] as const

  return <div className="space-y-5">
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><div className="flex flex-col gap-5 md:flex-row md:items-start md:justify-between"><div className="flex min-w-0 items-center gap-4"><span className="grid size-14 shrink-0 place-items-center rounded-2xl bg-violet-50 text-lg font-bold text-violet-900">{(user.first_name || user.email).slice(0, 1).toUpperCase()}</span><div className="min-w-0"><p className="text-xs font-semibold uppercase tracking-wide text-violet-700">Обліковий запис · ID {user.id}</p><h1 className="mt-1 truncate text-2xl font-bold text-slate-950">{`${user.first_name} ${user.last_name}`.trim() || 'Без імені'}</h1><p className="mt-1 truncate text-sm text-slate-500">{user.email}</p></div></div><div className="flex flex-wrap gap-2">{can('manage_users') && !protectedTarget && <ActionButton icon={Pencil} label="Редагувати" onClick={() => onAction('edit')} />}{can('block_users') && !protectedTarget && !self && <ActionButton icon={user.is_active ? Ban : UserRoundCheck} label={user.is_active ? 'Заблокувати' : 'Розблокувати'} onClick={() => onAction(user.is_active ? 'block' : 'unblock')} />}{access.role === 'superuser' && !self && <ActionButton icon={ShieldCheck} label="Роль" onClick={() => onAction('role')} />}{can('delete_users') && !protectedTarget && !self && <ActionButton icon={Trash2} label="Видалити" danger onClick={() => onAction('delete')} />}</div></div>
      <div className="mt-6 grid gap-3 border-t border-slate-100 pt-5 sm:grid-cols-2 lg:grid-cols-4"><Info label="Статус" value={user.is_active ? 'Активний' : 'Заблокований'} /><Info label="Роль" value={roleLabels[user.role]} /><Info label="Дата реєстрації" value={formatAdminDate(user.date_joined)} /><Info label="Останній вхід" value={formatAdminDate(user.last_login)} /></div>
    </section>
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><div className="flex items-center gap-2"><Activity size={18} className="text-violet-800" /><h2 className="font-bold text-slate-900">Навчальна активність</h2></div><p className="mt-1 text-sm text-slate-500">Лише агреговані лічильники. Тексти завдань, описи й нотатки не показуються.</p><div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{statItems.map(([label, value]) => <div key={label} className="rounded-xl bg-slate-50 p-4"><p className="text-sm text-slate-500">{label}</p><p className="mt-1 text-xl font-bold text-slate-900">{value}</p></div>)}</div></section>
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><div className="mb-4 flex items-center gap-2"><CalendarDays size={18} className="text-violet-800" /><h2 className="font-bold text-slate-900">Адміністративна історія</h2></div>{children}</section>
  </div>
}

function Info({ label, value }: { label: string; value: string }) { return <div className="rounded-xl bg-slate-50 px-3.5 py-3"><p className="text-xs font-medium text-slate-500">{label}</p><p className="mt-1 text-sm font-semibold text-slate-800">{value}</p></div> }
function ActionButton({ icon: Icon, label, onClick, danger = false }: { icon: typeof Pencil; label: string; onClick: () => void; danger?: boolean }) { return <button type="button" onClick={onClick} className={`inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-semibold ${danger ? 'border-rose-200 text-rose-700 hover:bg-rose-50' : 'border-slate-200 text-slate-700 hover:bg-slate-50'}`}><Icon size={15} />{label}</button> }
