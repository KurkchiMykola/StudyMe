import { useState, type ReactNode } from 'react'
import { ArrowLeft, Ban, CalendarDays, ClipboardList, Clock3, Pencil, ShieldCheck, Trash2, UserRoundCheck } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useAdminAccessContext } from '../../features/admin/adminAccessContext'
import type { AdminUser } from '../../features/admin/adminApi'
import { useAdminAudit, useAdminUser, useAdminUserActivity } from '../../features/admin/adminQueries'
import { formatAdminDate, roleLabels } from '../../features/admin/adminPresentation'
import { AdminError, AdminLoading, AdminEmpty } from '../../features/admin/components/AdminDataStates'
import { AdminUserActionDialog } from '../../features/admin/components/AdminUserActionDialog'
import type { AdminUserAction } from '../../features/admin/components/AdminUserActionDialog'
import { AuditLogTable } from '../../features/admin/components/AuditLogTable'

export function AdminUserDetailsPage() {
  const { id = '' } = useParams()
  const userId = Number(id)
  const access = useAdminAccessContext()
  const navigate = useNavigate()
  const [action, setAction] = useState<AdminUserAction | null>(null)
  const userQuery = useAdminUser(userId)
  const activityQuery = useAdminUserActivity(userId)
  const auditQuery = useAdminAudit({ page: 1, page_size: 5, target_user_id: userId }, userId > 0)

  if (!Number.isSafeInteger(userId) || userId < 1) return <AdminEmpty title="Користувача не знайдено" detail="Перевірте ідентифікатор облікового запису." />
  if (userQuery.isPending || activityQuery.isPending || auditQuery.isPending) return <AdminLoading text="Завантажуємо профіль та агреговану активність…" />
  if (userQuery.isError) return <AdminError error={userQuery.error} retry={() => void userQuery.refetch()} />
  if (activityQuery.isError) return <AdminError error={activityQuery.error} retry={() => void activityQuery.refetch()} />
  const user = userQuery.data
  const activity = activityQuery.data
  const can = (permission: typeof access.permissions[number]) => access.role === 'superuser' || access.permissions.includes(permission)
  const protectedTarget = user.role === 'superuser' && access.role !== 'superuser'
  const self = user.id === access.id

  const actions: { key: AdminUserAction; title: string; icon: typeof Pencil; enabled: boolean; style: string }[] = [
    { key: 'edit', title: 'Редагувати', icon: Pencil, enabled: can('manage_users') && !protectedTarget, style: 'border-slate-200 text-slate-700' },
    { key: user.is_active ? 'block' : 'unblock', title: user.is_active ? 'Заблокувати' : 'Розблокувати', icon: user.is_active ? Ban : UserRoundCheck, enabled: can('block_users') && !protectedTarget && !self, style: 'border-amber-200 text-amber-800' },
    { key: 'role', title: 'Змінити роль', icon: ShieldCheck, enabled: access.role === 'superuser' && can('manage_admin_roles') && !self, style: 'border-violet-200 text-violet-800' },
    { key: 'delete', title: 'Видалити', icon: Trash2, enabled: can('delete_users') && !protectedTarget && !self, style: 'border-rose-200 text-rose-700' },
  ]

  return <section className="space-y-5">
    <Link to="/admin-panel/users" className="inline-flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-violet-800"><ArrowLeft size={16} />До списку користувачів</Link>
    <header className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-start sm:justify-between sm:p-7"><div><p className="text-sm font-semibold text-violet-800">Акаунт · ID {user.id}</p><h1 className="mt-1 text-2xl font-bold text-slate-950">{`${user.first_name} ${user.last_name}`.trim() || 'Без імені'}</h1><p className="mt-1 text-slate-500">{user.email}</p><div className="mt-4 flex flex-wrap gap-2"><Badge color={user.is_active ? 'green' : 'red'}>{user.is_active ? 'Активний' : 'Заблокований'}</Badge><Badge color="violet">{roleLabels[user.role]}</Badge><Badge color="slate">Реєстрація: {formatAdminDate(user.date_joined)}</Badge><Badge color="slate">Останній вхід: {formatAdminDate(user.last_login)}</Badge></div></div><div className="flex flex-wrap gap-2">{actions.filter((item) => item.enabled).map(({ key, title, icon: Icon, style }) => <button key={key} type="button" onClick={() => setAction(key)} className={`inline-flex items-center gap-2 rounded-xl border bg-white px-3 py-2.5 text-sm font-semibold hover:bg-slate-50 ${style}`}><Icon size={15} />{title}</button>)}</div></header>

    <section><div className="mb-3 flex items-center gap-2"><ClipboardList size={17} className="text-violet-800" /><h2 className="font-bold text-slate-900">Навчальна активність</h2></div><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{[
      { label: 'Предмети', value: activity.subject_count, Icon: ClipboardList }, { label: 'Завдання', value: activity.task_count, Icon: CalendarDays }, { label: 'Виконані завдання', value: activity.completed_task_count, Icon: ShieldCheck }, { label: 'Навчальні плани', value: activity.plan_count, Icon: CalendarDays }, { label: 'Навчальні сесії', value: activity.session_count, Icon: Clock3 }, { label: 'Фактичний час', value: `${(activity.actual_study_minutes / 60).toFixed(1)} год`, Icon: Clock3 },
    ].map(({ label, value, Icon }) => <div key={label} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><Icon size={18} className="text-violet-700" /><p className="mt-3 text-xs font-semibold text-slate-500">{label}</p><p className="mt-1 text-2xl font-bold text-slate-950">{typeof value === 'number' ? value.toLocaleString('uk-UA') : value}</p></div>)}</div><p className="mt-3 text-xs text-slate-400">Показано лише агрегати. Назви завдань, описи й особисті нотатки приховані.</p></section>

    <section className="rounded-2xl border border-slate-200 bg-white shadow-sm"><div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-5"><div><h2 className="font-bold text-slate-900">Адміністративна історія цього акаунта</h2><p className="mt-1 text-sm text-slate-500">Події прив’язані до історичного ID користувача.</p></div><Link to={`/admin-panel/audit-log?target_user_id=${user.id}`} className="text-sm font-semibold text-violet-800 hover:underline">Увесь журнал</Link></div>{auditQuery.isError ? <div className="p-5"><AdminError error={auditQuery.error} retry={() => void auditQuery.refetch()} /></div> : auditQuery.data?.results.length ? <AuditLogTable entries={auditQuery.data.results} /> : <div className="p-5"><AdminEmpty title="Адміністративних дій ще не було" detail="Блокування, зміни профілю та ролей з’являться в цьому списку." /></div>}</section>
    {action && <AdminUserActionDialog action={action} user={user as AdminUser} onClose={() => setAction(null)} onCompleted={() => { if (action === 'delete') navigate('/admin-panel/users', { replace: true }) }} />}
  </section>
}

function Badge({ children, color }: { children: ReactNode; color: 'green' | 'red' | 'violet' | 'slate' }) {
  const colors = { green: 'bg-emerald-50 text-emerald-700', red: 'bg-rose-50 text-rose-700', violet: 'bg-violet-50 text-violet-800', slate: 'bg-slate-100 text-slate-600' }
  return <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${colors[color]}`}>{children}</span>
}
