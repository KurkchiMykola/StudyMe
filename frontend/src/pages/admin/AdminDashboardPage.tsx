import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAdminDashboard } from '../../features/admin/adminQueries'
import { AdminStatsCards } from '../../features/admin/components/AdminStatsCards'
import { AdminEmpty, AdminError, AdminLoading } from '../../features/admin/components/AdminDataStates'
import { actionLabels, adminDateLabel, formatAdminDate, planStatusLabels } from '../../features/admin/adminPresentation'
import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Legend, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

const periods = [7, 30, 90] as const
export function AdminDashboardPage() {
  const [days, setDays] = useState<7 | 30 | 90>(30)
  const dashboard = useAdminDashboard(days)
  if (dashboard.isPending) return <AdminLoading text="Збираємо статистику системи…" />
  if (dashboard.isError) return <AdminError error={dashboard.error} retry={() => void dashboard.refetch()} />
  const data = dashboard.data
  const registrationData = data.registrations.map((row) => ({ ...row, label: adminDateLabel(row.date) }))
  const usageData = data.plan_usage.map((row) => ({ ...row, label: adminDateLabel(row.date) }))
  const planStates = data.plan_statuses.map((row) => ({ ...row, name: planStatusLabels[row.status] ?? row.status }))
  const accountPie = [
    { name: 'Активні', value: data.account_status.active, color: '#3659a2' },
    { name: 'Заблоковані', value: data.account_status.blocked, color: '#e11d48' },
  ].filter((item) => item.value > 0)

  return <section className="space-y-6">
    <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"><div><p className="mb-2 text-sm font-semibold text-violet-800">Контроль StudyMe</p><h1 className="text-3xl font-bold tracking-tight text-slate-950">Огляд системи</h1><p className="mt-2 text-slate-500">Реєстрації, використання навчальних планів та останні адміністративні події.</p></div><div className="inline-flex w-fit rounded-xl border border-slate-200 bg-white p-1 shadow-sm" aria-label="Період статистики">{periods.map((period) => <button key={period} type="button" aria-pressed={days === period} onClick={() => setDays(period)} className={`rounded-lg px-3 py-2 text-sm font-semibold ${days === period ? 'bg-violet-800 text-white' : 'text-slate-600 hover:bg-slate-50'}`}>{period} днів</button>)}</div></header>

    <AdminStatsCards stats={data.stats} />

    <div className="grid gap-5 xl:grid-cols-2">
      <ChartPanel title="Нові реєстрації" subtitle={`Кількість створених акаунтів за ${days} днів`}>
        <ResponsiveContainer width="100%" height="100%"><BarChart data={registrationData} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf4" /><XAxis dataKey="label" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={18} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip /><Bar dataKey="registrations" name="Реєстрації" fill="#7c3aed" radius={[5, 5, 0, 0]} maxBarSize={28} /></BarChart></ResponsiveContainer>
      </ChartPanel>
      <ChartPanel title="Загальна кількість користувачів" subtitle="Накопичувальний приріст акаунтів">
        <ResponsiveContainer width="100%" height="100%"><LineChart data={registrationData} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf4" /><XAxis dataKey="label" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={18} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip /><Line type="monotone" dataKey="cumulative_users" name="Усього" stroke="#3659a2" strokeWidth={2.5} dot={false} activeDot={{ r: 5 }} /></LineChart></ResponsiveContainer>
      </ChartPanel>
      <ChartPanel title="Стан акаунтів" subtitle={`${data.stats.total} акаунтів у системі`}>
        {accountPie.length ? <ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={accountPie} dataKey="value" nameKey="name" innerRadius={58} outerRadius={92} paddingAngle={4}>{accountPie.map((entry) => <Cell key={entry.name} fill={entry.color} />)}</Pie><Tooltip /><Legend /></PieChart></ResponsiveContainer> : <AdminEmpty title="Немає акаунтів" detail="Стан акаунтів відобразиться після реєстрації користувачів." />}
      </ChartPanel>
      <ChartPanel title="Використання навчальних планів" subtitle="Створені й активовані плани за вибраний період">
        <ResponsiveContainer width="100%" height="100%"><BarChart data={usageData} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf4" /><XAxis dataKey="label" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={18} /><YAxis allowDecimals={false} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip /><Legend /><Bar dataKey="created_plans" name="Створено" fill="#94a3b8" radius={[4, 4, 0, 0]} /><Bar dataKey="activated_plans" name="Активовано" fill="#7c3aed" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
      </ChartPanel>
    </div>

    <div className="grid gap-5 xl:grid-cols-[1.2fr_0.8fr]">
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><div className="mb-4 flex items-center justify-between gap-3"><div><h2 className="font-bold text-slate-900">Останні адміністративні дії</h2><p className="mt-1 text-sm text-slate-500">Операції з акаунтами та ролями.</p></div><Link to="/admin-panel/audit-log" className="shrink-0 text-sm font-semibold text-violet-800 hover:text-violet-950">Увесь журнал</Link></div>{data.recent_actions.length ? <div className="divide-y divide-slate-100">{data.recent_actions.map((event) => <div key={event.id} className="flex flex-wrap items-center justify-between gap-2 py-3"><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-800">{actionLabels[event.action]} · <Link to={`/admin-panel/users/${event.target_user_id}`} className="text-violet-800 hover:underline">{event.target_email}</Link></p><p className="mt-1 text-xs text-slate-500">{event.actor_name || event.actor_email_snapshot || 'Адміністратор видалений'} · {formatAdminDate(event.created_at)}</p></div><span className="max-w-full truncate text-xs text-slate-500">{event.reason || 'Причину не вказано'}</span></div>)}</div> : <AdminEmpty title="Адміністративних подій ще немає" detail="Блокування, зміни профілю та ролей з’являтимуться тут." />}</section>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><h2 className="font-bold text-slate-900">Статуси навчальних планів</h2><p className="mt-1 text-sm text-slate-500">Поточний розподіл планів усієї системи.</p>{planStates.length ? <div className="mt-5 space-y-3">{planStates.map((row) => <div key={row.status} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-3"><span className="text-sm font-medium text-slate-700">{row.name}</span><span className="text-sm font-bold text-slate-900">{row.count}</span></div>)}</div> : <div className="mt-5"><AdminEmpty title="Планів поки немає" detail="Статистика з’явиться після створення перших планів." /></div>}</section>
    </div>
    <p className="text-xs text-slate-400">Дані за період {data.start_date} — {data.end_date}; загальні лічильники відображають поточний стан PostgreSQL.</p>
  </section>
}

function ChartPanel({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><h2 className="font-bold text-slate-900">{title}</h2><p className="mt-1 text-sm text-slate-500">{subtitle}</p><div className="mt-4 h-64">{children}</div></section>
}
