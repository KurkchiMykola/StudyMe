import { useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { Activity, AlertTriangle, ArrowRight, CalendarDays, Check, CheckCircle2, Clock3, ClipboardList, LoaderCircle, Plus, RefreshCw, Sparkles } from 'lucide-react'
import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, Bar, BarChart, CartesianGrid, XAxis, YAxis } from 'recharts'
import { Link } from 'react-router-dom'
import { Modal } from '../components/ui/Modal'
import { useToast } from '../components/ui/useToast'
import { getApiErrorMessage } from '../features/auth/authErrors'
import { useAuth } from '../features/auth/useAuth'
import { SubjectForm } from '../features/subjects/SubjectForm'
import type { SubjectInput } from '../features/subjects/subjectApi'
import { useSaveSubject } from '../features/subjects/subjectQueries'
import { TaskForm, type TaskFormSubmission } from '../features/tasks/TaskForm'
import type { TaskInput } from '../features/tasks/taskApi'
import { useSaveTask } from '../features/tasks/taskQueries'
import { priorityColors, statusLabels } from '../features/tasks/taskPresentation'
import { useSubjects } from '../features/subjects/subjectQueries'
import { useCompleteStudySession } from '../features/calendar/calendarQueries'
import type { DashboardDeadline, DashboardSession } from '../features/dashboard/dashboardApi'
import { useDashboardSummary } from '../features/dashboard/dashboardQueries'

const chartColors = ['#1e3a8a', '#cbd5e1']
const sessionStatusLabels = { planned: 'Запланована', in_progress: 'У процесі', completed: 'Виконана' }

export function DashboardPage() {
  const { user } = useAuth()
  const toast = useToast()
  const timezone = user?.profile.timezone ?? 'Europe/Kyiv'
  const [nowMs, setNowMs] = useState(() => Date.now())
  const dashboardQuery = useDashboardSummary()
  const subjectQuery = useSubjects({ page_size: 100 })
  const saveSubject = useSaveSubject()
  const saveTask = useSaveTask()
  const completeSession = useCompleteStudySession()
  const [creatingSubject, setCreatingSubject] = useState(false)
  const [creatingTask, setCreatingTask] = useState(false)
  const [completingSession, setCompletingSession] = useState<DashboardSession | null>(null)
  const [actualMinutes, setActualMinutes] = useState('')
  const subjects = subjectQuery.data?.results ?? []
  const summary = dashboardQuery.data
  const stats = summary?.task_stats
  const isEmpty = Boolean(summary && stats?.total === 0 && summary.today_sessions.length === 0 && summary.weekly_planned_minutes === 0)
  const progressData = stats ? [
    { name: 'Виконано', value: stats.completed },
    { name: 'Залишилось', value: Math.max(0, stats.total - stats.completed) },
  ] : []
  const weeklyChart = summary?.weekly_load.map((day) => ({
    ...day,
    day_label: shortWeekday(day.date),
  })) ?? []

  useEffect(() => {
    const timerId = window.setInterval(() => setNowMs(Date.now()), 30_000)
    return () => window.clearInterval(timerId)
  }, [])

  async function submitSubject(values: SubjectInput) {
    try {
      await saveSubject.mutateAsync({ input: values })
      setCreatingSubject(false)
      toast('Предмет додано.')
    } catch (error) {
      toast(getApiErrorMessage(error, 'Не вдалося додати предмет.'), 'error')
    }
  }

  async function submitTask(values: TaskFormSubmission) {
    const input: TaskInput = values
    try {
      await saveTask.mutateAsync({ input })
      setCreatingTask(false)
      toast('Завдання додано.')
    } catch (error) {
      toast(getApiErrorMessage(error, 'Не вдалося додати завдання.'), 'error')
    }
  }

  function openTaskForm() {
    if (subjectQuery.isLoading) return
    if (!subjects.length) {
      setCreatingSubject(true)
      toast('Спочатку додайте предмет, щоб прив’язати до нього завдання.', 'info')
      return
    }
    setCreatingTask(true)
  }

  function openCompletion(session: DashboardSession) {
    setCompletingSession(session)
    setActualMinutes(String(session.duration_minutes))
  }

  async function markSessionCompleted(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!completingSession) return
    const minutes = Number(actualMinutes)
    if (!Number.isInteger(minutes) || minutes < 1 || minutes > 1440) {
      toast('Фактичний час має бути цілим числом від 1 до 1440 хвилин.', 'error')
      return
    }
    try {
      await completeSession.mutateAsync({ id: completingSession.id, minutes })
      setCompletingSession(null)
      toast('Сесію позначено виконаною. Фактичний час збережено.')
    } catch (error) {
      toast(getApiErrorMessage(error, 'Не вдалося завершити сесію.'), 'error')
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
        <div>
          <p className="mb-2 inline-flex items-center gap-2 text-sm font-semibold text-blue-700"><Activity size={16} /> Особистий навчальний простір</p>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">Вітаємо{user?.first_name ? `, ${user.first_name}` : ''}!</h1>
          {summary && <p className="mt-2 text-sm font-medium capitalize text-slate-500">{formatLongDate(summary.today)} <span className="mx-1.5 text-slate-300">·</span> Навчальний тиждень: {formatShortDate(summary.week.start_date)} — {formatShortDate(summary.week.end_date)}</p>}
          <p className="mt-2 max-w-2xl text-slate-500">{greeting(timezone, nowMs)} Нехай сьогоднішні кроки наблизять вас до навчальних цілей.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ActionButton icon={Plus} label="Додати предмет" onClick={() => setCreatingSubject(true)} />
          <ActionButton icon={ClipboardList} label="Додати завдання" onClick={openTaskForm} disabled={subjectQuery.isLoading} />
          <Link to="/calendar" className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50"><CalendarDays size={16} />Календар</Link>
          <Link to="/optimization" className="inline-flex items-center gap-2 rounded-xl bg-blue-950 px-3.5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-900"><Sparkles size={16} />Створити план</Link>
        </div>
      </header>

      {dashboardQuery.isPending ? <DashboardLoading /> : dashboardQuery.isError ? (
        <section role="alert" className="rounded-2xl border border-rose-200 bg-white p-8 text-center">
          <AlertTriangle className="mx-auto text-rose-600" size={24} />
          <h2 className="mt-3 font-semibold text-slate-900">Не вдалося завантажити огляд</h2>
          <p className="mt-1 text-sm text-slate-500">{getApiErrorMessage(dashboardQuery.error, 'Перевірте з’єднання з сервером та повторіть спробу.')}</p>
          <button type="button" onClick={() => void dashboardQuery.refetch()} className="mt-4 inline-flex items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"><RefreshCw size={15} />Повторити</button>
        </section>
      ) : summary && stats ? (
        <>
          <section aria-label="Статистика навчання" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <StatCard icon={ClipboardList} label="Усього завдань" value={stats.total} accent="blue" />
            <StatCard icon={CheckCircle2} label="Виконано" value={stats.completed} accent="green" />
            <StatCard icon={Activity} label="У процесі" value={stats.in_progress} accent="violet" />
            <StatCard icon={AlertTriangle} label="Прострочено" value={stats.overdue} accent={stats.overdue ? 'red' : 'slate'} />
            <StatCard icon={Clock3} label="План на тиждень" value={formatHours(summary.weekly_planned_minutes)} accent="blue" />
          </section>

          {isEmpty && <GettingStarted onAddSubject={() => setCreatingSubject(true)} onAddTask={openTaskForm} taskDisabled={subjectQuery.isLoading} />}

          <section className="grid items-start gap-5 xl:grid-cols-2">
            <ContentPanel title="Найближчі дедлайни" icon={Clock3} action={<Link to="/tasks" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-900 hover:text-blue-700">Усі завдання <ArrowRight size={14} /></Link>}>
              {!summary.upcoming_deadlines.length ? <EmptyLine text={stats.total ? 'У активних завдань поки немає дедлайнів.' : 'Додайте завдання з дедлайнами, щоб бачити їх тут.'} /> : (
                <ul className="divide-y divide-slate-100">
                  {summary.upcoming_deadlines.map((task) => <DeadlineRow key={task.id} task={task} timezone={timezone} nowMs={nowMs} />)}
                </ul>
              )}
            </ContentPanel>

            <ContentPanel title="Завдання на сьогодні" icon={CalendarDays} action={<Link to="/calendar" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-900 hover:text-blue-700">Відкрити календар <ArrowRight size={14} /></Link>}>
              {!summary.today_sessions.length ? <EmptyLine text="На сьогодні навчальних сесій немає. Перегляньте календар або створіть новий план." /> : (
                <ul className="divide-y divide-slate-100">
                  {summary.today_sessions.map((session) => <TodaySessionRow key={session.id} session={session} timezone={timezone} nowMs={nowMs} onComplete={() => openCompletion(session)} />)}
                </ul>
              )}
            </ContentPanel>
          </section>

          {!isEmpty && (
            <section className="grid gap-5 xl:grid-cols-2" aria-label="Навчальний прогрес">
              <ContentPanel title="Навчальний прогрес" icon={Activity}>
                <div className="mb-3 flex flex-wrap gap-x-5 gap-y-2 text-sm">
                  <span className="text-slate-600">Виконано: <strong className="text-slate-900">{stats.completion_percent}%</strong></span>
                  <span className="text-slate-600">Активні: <strong className="text-slate-900">{stats.new + stats.in_progress}</strong></span>
                  <span className="text-slate-600">Прострочені: <strong className={stats.overdue ? 'text-rose-700' : 'text-slate-900'}>{stats.overdue}</strong></span>
                </div>
                {stats.total ? (
                  <div className="relative h-[250px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie data={progressData} dataKey="value" nameKey="name" innerRadius={62} outerRadius={92} paddingAngle={3} stroke="none">
                          {progressData.map((_entry, index) => <Cell key={index} fill={chartColors[index]} />)}
                        </Pie>
                        <Tooltip formatter={(value) => [`${value} завдань`, '']} />
                        <Legend verticalAlign="bottom" height={30} />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center pb-8"><span className="text-2xl font-bold text-slate-900">{stats.completion_percent}%</span><span className="text-xs text-slate-500">виконано</span></div>
                  </div>
                ) : <EmptyLine text="Додайте перші завдання, щоб побачити прогрес." />}
              </ContentPanel>

              <ContentPanel title="Заплановане навантаження" icon={Clock3} action={<span className="text-xs font-semibold text-slate-500">Цього тижня: {formatHours(summary.weekly_planned_minutes)}</span>}>
                {summary.weekly_planned_minutes === 0 ? <EmptyLine text="На цей тиждень ще не заплановано навчальних годин." /> : (
                  <div className="h-[280px] w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={weeklyChart} margin={{ top: 10, right: 8, left: -18, bottom: 4 }}>
                        <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="day_label" tickLine={false} axisLine={false} tick={{ fill: '#64748b', fontSize: 12 }} />
                        <YAxis tickLine={false} axisLine={false} tick={{ fill: '#64748b', fontSize: 11 }} tickFormatter={(value: number) => `${value / 60}г`} />
                        <Tooltip formatter={(value) => [formatHours(Number(value)), 'Навчання']} labelFormatter={(_label, payload) => payload?.[0]?.payload?.date ? formatShortDate(payload[0].payload.date) : ''} />
                        <Bar dataKey="planned_minutes" name="Навчання" fill="#1e3a8a" radius={[6, 6, 0, 0]} maxBarSize={38} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </ContentPanel>
            </section>
          )}
        </>
      ) : null}

      {creatingSubject && <Modal title="Додати предмет" onClose={() => setCreatingSubject(false)}><SubjectForm busy={saveSubject.isPending} onSubmit={submitSubject} /></Modal>}
      {creatingTask && <Modal title="Додати завдання" onClose={() => setCreatingTask(false)} size="max-w-2xl">
        {subjectQuery.isLoading ? <ModalLoading /> : subjectQuery.isError ? <ModalError message={getApiErrorMessage(subjectQuery.error, 'Не вдалося завантажити предмети.')} onRetry={() => void subjectQuery.refetch()} /> : <TaskForm subjects={subjects} timeZone={timezone} busy={saveTask.isPending} onSubmit={submitTask} />}
      </Modal>}
      {completingSession && <Modal title="Завершити навчальну сесію" onClose={() => setCompletingSession(null)}>
        <form className="space-y-4" onSubmit={markSessionCompleted}>
          <div className="rounded-xl bg-slate-50 p-4"><p className="font-semibold text-slate-900">{completingSession.task_title}</p><p className="mt-1 text-sm text-slate-500">{completingSession.subject_name} · заплановано {formatHours(completingSession.duration_minutes)}</p></div>
          <label className="block text-sm font-medium text-slate-700">Фактично витрачено, хвилин
            <input autoFocus type="number" min="1" max="1440" step="1" required value={actualMinutes} onChange={(event) => setActualMinutes(event.target.value)} className="mt-1.5 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10" />
          </label>
          <p className="text-xs leading-5 text-slate-500">Фактичний час буде записано в сесію й не змінить оцінку залишкової роботи завдання.</p>
          {new Date(completingSession.start_at).getTime() > nowMs && <p role="status" className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">Позначити сесію виконаною можна після її початку.</p>}
          <div className="flex justify-end border-t border-slate-100 pt-4"><button type="submit" disabled={completeSession.isPending || new Date(completingSession.start_at).getTime() > nowMs} className="inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:cursor-not-allowed disabled:opacity-50">{completeSession.isPending && <LoaderCircle size={16} className="animate-spin" />}{completeSession.isPending ? 'Зберігаємо…' : 'Позначити виконаною'}</button></div>
        </form>
      </Modal>}
    </div>
  )
}

function GettingStarted({ onAddSubject, onAddTask, taskDisabled }: { onAddSubject: () => void; onAddTask: () => void; taskDisabled: boolean }) {
  return <section className="rounded-2xl border border-blue-100 bg-gradient-to-br from-blue-50 to-white p-5 sm:p-6">
    <div className="flex items-start gap-3"><span className="grid size-10 shrink-0 place-items-center rounded-xl bg-white text-blue-900 shadow-sm"><Sparkles size={19} /></span><div><h2 className="font-bold text-slate-900">Розпочніть навчання у StudyMe</h2><p className="mt-1 max-w-2xl text-sm leading-6 text-slate-600">Створіть предмет, додайте до нього завдання, а потім налаштуйте доступний час і сформуйте персональний план.</p></div></div>
    <div className="mt-5 grid gap-3 sm:grid-cols-2">
      <button type="button" onClick={onAddSubject} className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-blue-200 hover:bg-blue-50/50"><span><span className="block text-sm font-semibold text-slate-900">Створити перший предмет</span><span className="mt-1 block text-xs text-slate-500">Наприклад, математика чи історія</span></span><Plus size={18} className="shrink-0 text-blue-900" /></button>
      <button type="button" onClick={onAddTask} disabled={taskDisabled} className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-blue-200 hover:bg-blue-50/50 disabled:opacity-60"><span><span className="block text-sm font-semibold text-slate-900">Додати перше завдання</span><span className="mt-1 block text-xs text-slate-500">Вкажіть тривалість і, за потреби, дедлайн</span></span><ClipboardList size={18} className="shrink-0 text-blue-900" /></button>
    </div>
  </section>
}

function StatCard({ icon: Icon, label, value, accent }: { icon: typeof ClipboardList; label: string; value: number | string; accent: 'blue' | 'green' | 'violet' | 'red' | 'slate' }) {
  const colors = {
    blue: 'bg-blue-50 text-blue-900',
    green: 'bg-emerald-50 text-emerald-800',
    violet: 'bg-violet-50 text-violet-800',
    red: 'bg-rose-50 text-rose-800',
    slate: 'bg-slate-100 text-slate-700',
  }
  return <article className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"><div className="flex items-start justify-between gap-2"><div><p className="text-xs font-medium text-slate-500 sm:text-sm">{label}</p><p className="mt-2 text-2xl font-bold tracking-tight text-slate-900">{value}</p></div><span className={`grid size-9 shrink-0 place-items-center rounded-xl ${colors[accent]}`}><Icon size={18} /></span></div></article>
}

function ContentPanel({ title, icon: Icon, action, children }: { title: string; icon: typeof Clock3; action?: ReactNode; children: ReactNode }) {
  return <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"><div className="mb-3 flex items-center justify-between gap-3"><div className="flex min-w-0 items-center gap-2.5"><span className="grid size-9 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-900"><Icon size={17} /></span><h2 className="truncate font-bold text-slate-900">{title}</h2></div>{action}</div>{children}</section>
}

function DeadlineRow({ task, timezone, nowMs }: { task: DashboardDeadline; timezone: string; nowMs: number }) {
  const timeUntilDue = new Date(task.deadline).getTime() - nowMs
  const urgent = task.is_overdue || timeUntilDue <= 24 * 60 * 60 * 1000
  const dueDescription = task.is_overdue ? 'Прострочено' : formatDateTime(task.deadline, timezone)
  return <li className={`flex flex-col justify-between gap-2 py-3 first:pt-1 last:pb-1 sm:flex-row sm:items-center ${task.is_overdue ? 'border-l-2 border-rose-400 pl-3' : ''}`}>
    <div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-900">{task.title}</p><p className="mt-1 truncate text-xs text-slate-500"><span className="mr-1.5 inline-block size-2 rounded-full" style={{ backgroundColor: task.subject_color }} />{task.subject_name}<span className="mx-1.5">·</span><span className={urgent ? 'font-semibold text-rose-700' : ''}>{dueDescription}</span></p></div>
    <div className="flex shrink-0 items-center gap-2"><span className={`rounded-lg px-2 py-1 text-[11px] font-semibold ring-1 ${priorityColors(task.priority)}`}>Пріоритет {task.priority}</span><span className="rounded-lg bg-slate-100 px-2 py-1 text-[11px] font-semibold text-slate-600">{statusLabels[task.status]}</span></div>
  </li>
}

function TodaySessionRow({ session, timezone, nowMs, onComplete }: { session: DashboardSession; timezone: string; nowMs: number; onComplete: () => void }) {
  const future = new Date(session.start_at).getTime() > nowMs
  return <li className="flex flex-col justify-between gap-3 py-3 first:pt-1 last:pb-1 sm:flex-row sm:items-center">
    <div className="flex min-w-0 items-start gap-3"><span className="mt-0.5 h-10 w-1 shrink-0 rounded-full" style={{ backgroundColor: session.subject_color }} /><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-900">{session.task_title}</p><p className="mt-1 truncate text-xs text-slate-500">{session.subject_name}<span className="mx-1.5">·</span>{formatTime(session.start_at, timezone)}–{formatTime(session.end_at, timezone)}<span className="mx-1.5">·</span>{formatHours(session.duration_minutes)}</p></div></div>
    <div className="flex shrink-0 items-center gap-2 pl-4 sm:pl-0"><span className={`rounded-lg px-2 py-1 text-[11px] font-semibold ${session.status === 'completed' ? 'bg-emerald-50 text-emerald-800' : session.status === 'in_progress' ? 'bg-blue-50 text-blue-800' : 'bg-slate-100 text-slate-600'}`}>{sessionStatusLabels[session.status]}</span>{session.status !== 'completed' && <button type="button" onClick={onComplete} disabled={future} title={future ? 'Доступно після початку сесії' : 'Позначити виконаною'} aria-label={`Позначити виконаною: ${session.task_title}`} className="grid size-8 place-items-center rounded-lg border border-slate-200 text-slate-600 hover:bg-emerald-50 hover:text-emerald-800 disabled:cursor-not-allowed disabled:opacity-40"><Check size={16} /></button>}</div>
  </li>
}

function ActionButton({ icon: Icon, label, onClick, disabled = false }: { icon: typeof Plus; label: string; onClick: () => void; disabled?: boolean }) {
  return <button type="button" onClick={onClick} disabled={disabled} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:cursor-wait disabled:opacity-60"><Icon size={16} />{label}</button>
}

function EmptyLine({ text }: { text: string }) {
  return <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">{text}</div>
}

function DashboardLoading() {
  return <div role="status" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5"><span className="sr-only">Завантажуємо дані Dashboard…</span>{Array.from({ length: 5 }, (_, index) => <div key={index} className="h-28 animate-pulse rounded-2xl border border-slate-200 bg-white" />)}<div className="h-64 animate-pulse rounded-2xl border border-slate-200 bg-white sm:col-span-2 lg:col-span-5" /></div>
}

function ModalLoading() {
  return <p className="flex items-center gap-2 text-sm text-slate-500"><LoaderCircle size={16} className="animate-spin" />Завантажуємо предмети…</p>
}

function ModalError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div role="alert" className="text-sm text-rose-700"><p>{message}</p><button type="button" onClick={onRetry} className="mt-3 inline-flex items-center gap-1.5 font-semibold"><RefreshCw size={14} />Повторити</button></div>
}

function greeting(timezone: string, nowMs: number) {
  const hour = Number(new Intl.DateTimeFormat('en', { hour: 'numeric', hourCycle: 'h23', timeZone: timezone }).format(new Date(nowMs)))
  if (hour < 12) return 'Доброго ранку!'
  if (hour < 18) return 'Добрий день!'
  return 'Добрий вечір!'
}

function formatLongDate(value: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(`${value}T12:00:00Z`))
}

function formatShortDate(value: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: 'UTC', day: 'numeric', month: 'short' }).format(new Date(`${value}T12:00:00Z`))
}

function shortWeekday(value: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: 'UTC', weekday: 'short' }).format(new Date(`${value}T12:00:00Z`))
}

function formatDateTime(value: string, timezone: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: timezone, dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

function formatTime(value: string, timezone: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: timezone, hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}

function formatHours(minutes: number) {
  const hours = minutes / 60
  return `${Number.isInteger(hours) ? hours : hours.toFixed(1)} год`
}
