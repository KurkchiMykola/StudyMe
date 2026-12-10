import { useState } from 'react'
import { Activity, AlertCircle, BarChart3, CheckCircle2, Clock3, RefreshCw, Target } from 'lucide-react'
import {
  Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Link } from 'react-router-dom'
import { getApiErrorMessage } from '../features/auth/authErrors'
import type { AnalyticsPeriod } from '../features/analytics/analyticsApi'
import { useActivityReport } from '../features/analytics/analyticsQueries'

const periods: { value: AnalyticsPeriod; label: string }[] = [
  { value: 7, label: '7 днів' },
  { value: 30, label: '30 днів' },
  { value: 90, label: '90 днів' },
]

export function AnalyticsPage() {
  const [period, setPeriod] = useState<AnalyticsPeriod>(30)
  const reportQuery = useActivityReport(period)

  if (reportQuery.isPending) return <PageState title="Завантажуємо аналітику…" detail="Отримуємо агреговані дані навчання." />
  if (reportQuery.isError) return <PageError message={getApiErrorMessage(reportQuery.error, 'Не вдалося завантажити аналітику.')} onRetry={() => void reportQuery.refetch()} />

  const report = reportQuery.data
  const stats = report.task_stats
  const efficiency = report.planning_efficiency
  const hasActivity = efficiency.planned_minutes > 0 || efficiency.actual_minutes > 0
  const dailyData = report.daily_activity.map((row) => ({
    ...row,
    label: new Intl.DateTimeFormat('uk-UA', { day: 'numeric', month: period === 7 ? 'short' : undefined, timeZone: 'UTC' }).format(new Date(`${row.date}T12:00:00Z`)),
    hours: Number((row.actual_minutes / 60).toFixed(2)),
  }))
  const weeklyData = report.weekly_activity.map((row) => ({
    ...row,
    label: new Intl.DateTimeFormat('uk-UA', { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(`${row.week_start}T12:00:00Z`)),
    actual_hours: Number((row.actual_minutes / 60).toFixed(2)),
  }))
  const subjectData = report.subject_distribution.map((row) => ({
    ...row,
    planned_hours: Number((row.planned_minutes / 60).toFixed(2)),
    actual_hours: Number((row.actual_minutes / 60).toFixed(2)),
  }))

  return (
    <section className="space-y-6">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="mb-2 text-sm font-semibold text-blue-700">Ваш навчальний прогрес</p>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">Аналітика</h1>
          <p className="mt-2 max-w-2xl text-slate-500">Переглядайте фактичну навчальну активність та порівнюйте її із запланованим часом.</p>
        </div>
        <div className="inline-flex w-fit rounded-xl border border-slate-200 bg-white p-1 shadow-sm" aria-label="Період аналітики">
          {periods.map((option) => <button key={option.value} type="button" onClick={() => setPeriod(option.value)} aria-pressed={period === option.value} className={`rounded-lg px-3 py-2 text-sm font-semibold transition ${period === option.value ? 'bg-blue-950 text-white' : 'text-slate-600 hover:bg-slate-50'}`}>{option.label}</button>)}
        </div>
      </header>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <MetricCard label="Усього завдань" value={stats.total} icon={Target} tone="blue" />
        <MetricCard label="Виконано" value={stats.completed} icon={CheckCircle2} tone="green" />
        <MetricCard label="Активні" value={stats.active} icon={Activity} tone="indigo" />
        <MetricCard label="Прострочені" value={stats.overdue} icon={Clock3} tone="rose" />
        <MetricCard label="Виконання" value={`${stats.completion_percent}%`} icon={BarChart3} tone="violet" />
      </div>

      {!hasActivity ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center shadow-sm">
          <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-blue-50 text-blue-900"><Activity size={22} /></span>
          <h2 className="mt-4 text-lg font-bold text-slate-900">Поки недостатньо даних</h2>
          <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-500">Планові години з’являться після створення навчального плану або ручних сесій. Фактичний час враховується лише для завершених сесій; скасовані сесії не включаються.</p>
          <div className="mt-5 flex flex-wrap justify-center gap-3"><Link to="/optimization" className="rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900">Створити навчальний план</Link><Link to="/calendar" className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Відкрити календар</Link></div>
        </div>
      ) : (
        <>
          <div className="grid gap-5 xl:grid-cols-2">
            <ChartCard title="Фактична активність за днями" subtitle={`Години завершених сесій за останні ${period} днів`}>
              <ResponsiveContainer width="100%" height="100%"><LineChart data={dailyData} margin={{ top: 8, right: 12, left: -15, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf4" /><XAxis dataKey="label" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} minTickGap={16} /><YAxis allowDecimals tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip formatter={(value) => [`${Number(value).toFixed(1)} год`, 'Фактично']} /><Line type="monotone" dataKey="hours" name="Фактично" stroke="#1e3a8a" strokeWidth={2.5} dot={{ r: 2.5, fill: '#1e3a8a' }} activeDot={{ r: 5 }} /></LineChart></ResponsiveContainer>
            </ChartCard>
            <ChartCard title="Активність за тижнями" subtitle="Фактично витрачений час, згрупований від понеділка">
              <ResponsiveContainer width="100%" height="100%"><BarChart data={weeklyData} margin={{ top: 8, right: 12, left: -15, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf4" /><XAxis dataKey="label" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><YAxis allowDecimals tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip formatter={(value) => [`${Number(value).toFixed(1)} год`, 'Фактично']} /><Bar dataKey="actual_hours" name="Фактично" fill="#3659a2" radius={[6, 6, 0, 0]} maxBarSize={44} /></BarChart></ResponsiveContainer>
            </ChartCard>
          </div>

          <div className="grid gap-5 xl:grid-cols-[1.2fr_0.8fr]">
            <ChartCard title="Заплановано та фактично за предметами" subtitle="Окреме порівняння планового і виконаного часу">
              {subjectData.length ? <ResponsiveContainer width="100%" height="100%"><ComposedChart data={subjectData} margin={{ top: 8, right: 12, left: -15, bottom: 4 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf4" /><XAxis dataKey="subject_name" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} interval={0} angle={-12} textAnchor="end" height={48} /><YAxis allowDecimals tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip formatter={(value, name) => [`${Number(value).toFixed(1)} год`, name]} /><Legend /><Bar dataKey="planned_hours" name="Заплановано" fill="#94a3b8" radius={[5, 5, 0, 0]} /><Bar dataKey="actual_hours" name="Фактично" fill="#1e3a8a" radius={[5, 5, 0, 0]} /></ComposedChart></ResponsiveContainer> : <ChartEmpty text="За цей період сесій за предметами немає." />}
              {subjectData.length > 0 && <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">{subjectData.map((subject) => <div key={subject.subject_id} className="flex flex-wrap items-center justify-between gap-2 text-sm"><span className="inline-flex items-center gap-2 font-medium text-slate-700"><i className="size-2.5 rounded-full" style={{ backgroundColor: subject.color }} />{subject.subject_name}</span><span className="text-slate-500">План {subject.planned_share_percent}% · факт {subject.actual_share_percent}%</span></div>)}</div>}
            </ChartCard>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
              <h2 className="font-bold text-slate-900">Ефективність планування</h2>
              <p className="mt-1 text-sm text-slate-500">Порівняння тривалості в розкладі та зареєстрованого факту.</p>
              <div className="mt-6 grid grid-cols-2 gap-3">
                <EfficiencyValue label="Заплановано" value={efficiency.planned_minutes} tone="slate" />
                <EfficiencyValue label="Фактично" value={efficiency.actual_minutes} tone="blue" />
                <EfficiencyValue label="Різниця факт − план" value={efficiency.difference_minutes} signed tone={efficiency.difference_minutes >= 0 ? 'green' : 'rose'} />
                <EfficiencyValue label="Виконані сесії плану" value={efficiency.completed_planned_sessions} count />
              </div>
              <div className="mt-5 h-52">
                <ResponsiveContainer width="100%" height="100%"><BarChart data={[{ name: 'Час', planned: Number((efficiency.planned_minutes / 60).toFixed(2)), actual: Number((efficiency.actual_minutes / 60).toFixed(2)) }]} margin={{ top: 12, right: 8, left: -12, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e8edf4" /><XAxis dataKey="name" hide /><YAxis allowDecimals tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip formatter={(value, name) => [`${Number(value).toFixed(1)} год`, name]} /><Legend /><Bar dataKey="planned" name="Заплановано" fill="#94a3b8" radius={[6, 6, 0, 0]} /><Bar dataKey="actual" name="Фактично" fill="#1e3a8a" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer>
              </div>
              <p className="mt-1 text-xs leading-5 text-slate-500">Фактичні години додаються тільки із завершених сесій, окремо від їхньої тривалості у календарі.</p>
            </div>
          </div>
        </>
      )}
      <p className="text-xs text-slate-400">Період: {report.start_date} — {report.end_date}. Часові межі розраховано у часовому поясі {report.timezone}.</p>
    </section>
  )
}

function MetricCard({ label, value, icon: Icon, tone }: { label: string; value: string | number; icon: typeof Target; tone: string }) {
  const tones: Record<string, string> = { blue: 'bg-blue-50 text-blue-900', green: 'bg-emerald-50 text-emerald-700', indigo: 'bg-indigo-50 text-indigo-700', rose: 'bg-rose-50 text-rose-700', violet: 'bg-violet-50 text-violet-700' }
  return <article className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><div className="flex items-start justify-between gap-2"><span className="text-sm font-medium text-slate-500">{label}</span><span className={`grid size-9 place-items-center rounded-xl ${tones[tone]}`}><Icon size={17} /></span></div><p className="mt-3 text-2xl font-bold tracking-tight text-slate-900">{value}</p></article>
}

function ChartCard({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><h2 className="font-bold text-slate-900">{title}</h2><p className="mt-1 text-sm text-slate-500">{subtitle}</p><div className="mt-5 h-64">{children}</div></section>
}

function EfficiencyValue({ label, value, tone = 'slate', count = false, signed = false }: { label: string; value: number; tone?: string; count?: boolean; signed?: boolean }) {
  const tones: Record<string, string> = { slate: 'text-slate-900', blue: 'text-blue-950', green: 'text-emerald-700', rose: 'text-rose-700' }
  const hours = `${signed && value > 0 ? '+' : ''}${(value / 60).toFixed(1)} год`
  return <div className="rounded-xl bg-slate-50 p-3"><p className="text-xs font-medium text-slate-500">{label}</p><p className={`mt-1 text-lg font-bold ${tones[tone]}`}>{count ? value : hours}</p></div>
}

function ChartEmpty({ text }: { text: string }) { return <div className="grid h-full place-items-center rounded-xl border border-dashed border-slate-200 px-4 text-center text-sm text-slate-500">{text}</div> }
function PageState({ title, detail }: { title: string; detail: string }) { return <div className="grid min-h-80 place-items-center rounded-2xl border border-slate-200 bg-white p-6 text-center"><div><Activity className="mx-auto animate-pulse text-blue-900" /><p className="mt-3 font-semibold text-slate-800">{title}</p><p className="mt-1 text-sm text-slate-500">{detail}</p></div></div> }
function PageError({ message, onRetry }: { message: string; onRetry: () => void }) { return <div className="rounded-2xl border border-rose-200 bg-white p-8 text-center"><AlertCircle className="mx-auto text-rose-600" /><h1 className="mt-3 text-xl font-bold text-slate-900">Аналітика недоступна</h1><p role="alert" className="mt-2 text-sm text-slate-600">{message}</p><button type="button" onClick={onRetry} className="mt-5 inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white"><RefreshCw size={16} />Спробувати ще раз</button></div> }
