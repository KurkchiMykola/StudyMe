import { useMemo, useState } from 'react'
import { ArrowRight, BookOpen, CalendarClock, CalendarDays, Check, ChevronRight, CircleAlert, Clock3, ExternalLink, History, LoaderCircle, RefreshCw, Sparkles, Target, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { getApiErrorMessage } from '../auth/authErrors'
import { useAuth } from '../auth/useAuth'
import { useAvailabilityRules, useAvailableSlots } from '../availability/availabilityQueries'
import type { AvailabilityRule, AvailableInterval } from '../availability/availabilityApi'
import { useToast } from '../../components/ui/useToast'
import { useOptimizationTasks, usePlan, usePlanHistory, useOptimizePlan, useActivatePlan, useDeleteDraftPlan } from './optimizationQueries'
import type { DailyLoad, PlanDiagnostic, PlannedTask, StudyPlan } from './optimizationApi'
import type { Task } from '../tasks/taskApi'

const weekDays = ['Понеділок', 'Вівторок', 'Середа', 'Четвер', 'П’ятниця', 'Субота', 'Неділя']
const EMPTY_TASKS: Task[] = []
const EMPTY_RULES: AvailabilityRule[] = []
const EMPTY_INTERVALS: AvailableInterval[] = []
const statusNames: Record<string, string> = {
  scheduled: 'Повністю заплановане',
  partially_scheduled: 'Заплановане частково',
  unscheduled: 'Не заплановане',
}
const solverNames: Record<string, string> = {
  optimal: 'Оптимальне рішення',
  feasible: 'Допустиме рішення',
  infeasible: 'Немає допустимого рішення',
  not_solved: 'Розрахунок не завершено',
}
const planNames: Record<string, string> = {
  draft: 'Чернетка',
  active: 'Активний',
  completed: 'Завершений',
  archived: 'Архівований',
}

export function OptimizationPage() {
  const { user } = useAuth()
  const toast = useToast()
  const timezone = user?.profile.timezone ?? 'Europe/Kyiv'
  const [periodDays, setPeriodDays] = useState<7 | 14>(7)
  const [alpha, setAlpha] = useState(() => Number(user?.profile.default_priority_weight ?? 0.6))
  const [maxDailyMinutes, setMaxDailyMinutes] = useState(() => roundToHalfHour(user?.profile.max_daily_minutes ?? 240))
  const [maxSessionMinutes, setMaxSessionMinutes] = useState(() => Math.min(
    roundToHalfHour(user?.profile.max_session_minutes ?? 90),
    roundToHalfHour(user?.profile.max_daily_minutes ?? 240),
  ))
  const [currentPlan, setCurrentPlan] = useState<StudyPlan | null>(null)
  const [historyPlanId, setHistoryPlanId] = useState<number | null>(null)
  const startDate = todayInTimezone(timezone)
  const endDate = addDays(startDate, periodDays - 1)

  const tasksQuery = useOptimizationTasks()
  const rulesQuery = useAvailabilityRules()
  const slotsQuery = useAvailableSlots(startDate, endDate)
  const historyQuery = usePlanHistory()
  const detailQuery = usePlan(historyPlanId)
  const optimizeMutation = useOptimizePlan()
  const activateMutation = useActivatePlan()
  const deleteMutation = useDeleteDraftPlan()

  const tasks = tasksQuery.data ?? EMPTY_TASKS
  const activeTasks = tasks.filter((task) => (task.status === 'new' || task.status === 'in_progress') && task.estimated_remaining_minutes > 0)
  const remainingMinutes = activeTasks.reduce((sum, task) => sum + task.estimated_remaining_minutes, 0)
  const rules = rulesQuery.data ?? EMPTY_RULES
  const intervals = slotsQuery.data?.intervals ?? EMPTY_INTERVALS
  const availableMinutes = slotsQuery.data?.total_minutes ?? intervals.reduce((sum, interval) => sum + interval.duration_minutes, 0)
  const weeklyByDay = useMemo(() => makeWeeklyAvailability(rules), [rules])
  const periodByDay = useMemo(() => makeDailyAvailability(intervals, timezone, startDate, periodDays), [intervals, timezone, startDate, periodDays])
  const taskMap = useMemo(() => new Map(tasks.map((task) => [String(task.id), task])), [tasks])
  const shownPlan = currentPlan ?? detailQuery.data ?? null
  const planLoading = !currentPlan && historyPlanId !== null && detailQuery.isLoading
  const canActivate = Boolean(
    shownPlan?.status === 'draft'
    && shownPlan.optimizer_status === 'succeeded'
    && shownPlan.sessions.length > 0,
  )

  async function createPlan() {
    if (!activeTasks.length || optimizeMutation.isPending) return
    setCurrentPlan(null)
    setHistoryPlanId(null)
    try {
      const plan = await optimizeMutation.mutateAsync({
        start_date: startDate,
        end_date: endDate,
        optimization_settings: {
          alpha,
          beta: 1 - alpha,
          time_limit_seconds: 10,
          max_daily_minutes: maxDailyMinutes,
          max_session_minutes: maxSessionMinutes,
        },
      })
      setCurrentPlan(plan)
      toast(plan.sessions.length ? 'Чернетку плану створено. Перегляньте результат перед активацією.' : 'Розрахунок завершився без навчальних сесій. Перегляньте діагностику.')
    } catch (error) {
      toast(getApiErrorMessage(error, 'Не вдалося створити навчальний план.'), 'error')
    }
  }

  async function activate() {
    if (!shownPlan || !canActivate || activateMutation.isPending) return
    try {
      const plan = await activateMutation.mutateAsync(shownPlan.id)
      setCurrentPlan(plan)
      setHistoryPlanId(null)
      toast('План активовано. Його сесії з’являться у календарі.')
    } catch (error) {
      toast(getApiErrorMessage(error, 'Не вдалося активувати план. Можливо, дані змінилися — створіть нову чернетку.'), 'error')
    }
  }

  async function discardDraft() {
    if (!shownPlan || shownPlan.status !== 'draft' || deleteMutation.isPending) return
    if (!window.confirm('Відхилити чернетку? Її згенеровані сесії буде видалено.')) return
    try {
      await deleteMutation.mutateAsync(shownPlan.id)
      setCurrentPlan(null)
      setHistoryPlanId(null)
      toast('Чернетку відхилено.')
    } catch (error) {
      toast(getApiErrorMessage(error, 'Не вдалося видалити чернетку.'), 'error')
    }
  }

  function showHistoricalPlan(id: number) {
    setCurrentPlan(null)
    setHistoryPlanId(id)
  }

  const loadingInitial = tasksQuery.isLoading || rulesQuery.isLoading || slotsQuery.isLoading
  const initialError = tasksQuery.isError || rulesQuery.isError || slotsQuery.isError
  const initialErrorMessage = tasksQuery.isError
    ? getApiErrorMessage(tasksQuery.error, 'Не вдалося завантажити завдання.')
    : rulesQuery.isError
      ? getApiErrorMessage(rulesQuery.error, 'Не вдалося завантажити графік доступності.')
      : getApiErrorMessage(slotsQuery.error, 'Не вдалося розрахувати доступні години.')

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
        <div>
          <p className="mb-2 inline-flex items-center gap-2 text-sm font-semibold text-blue-700"><Sparkles size={16} /> Планування з урахуванням ваших обмежень</p>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">Оптимізація навчального плану</h1>
          <p className="mt-3 max-w-3xl text-slate-500">Створи персональний навчальний розклад з урахуванням дедлайнів, пріоритетів та доступного часу</p>
        </div>
        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-1.5 shadow-sm" aria-label="Період планування">
          {([7, 14] as const).map((days) => (
            <button key={days} type="button" onClick={() => setPeriodDays(days)} className={`rounded-lg px-4 py-2 text-sm font-semibold transition ${periodDays === days ? 'bg-blue-950 text-white shadow-sm' : 'text-slate-600 hover:bg-slate-100'}`}>
              {days} днів
            </button>
          ))}
        </div>
      </header>

      {initialError && <ErrorBanner message={initialErrorMessage} onRetry={() => void Promise.all([tasksQuery.refetch(), rulesQuery.refetch(), slotsQuery.refetch()])} />}

      <section className="grid gap-4 sm:grid-cols-3">
        <MetricCard icon={BookOpen} label="Активні завдання" value={loadingInitial ? '…' : String(activeTasks.length)} detail="Нові та в роботі" />
        <MetricCard icon={Clock3} label="Залишилося роботи" value={loadingInitial ? '…' : formatDuration(remainingMinutes)} detail="За оцінками у завданнях" />
        <MetricCard icon={CalendarClock} label="Доступно на період" value={loadingInitial ? '…' : formatHours(availableMinutes)} detail={`${formatDate(startDate, timezone)} — ${formatDate(endDate, timezone)}`} />
      </section>

      <div className="grid items-start gap-6 xl:grid-cols-[1.05fr_0.95fr]">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
          <SectionHeading icon={CalendarDays} title="Графік доступності" description={`Часовий пояс: ${timezone}`} />
          {rulesQuery.isLoading || slotsQuery.isLoading ? <LoadingLine label="Завантажуємо доступний час…" /> : (
            <>
              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                {weeklyByDay.map((day) => (
                  <div key={day.weekday} className="flex min-h-16 items-center justify-between gap-3 rounded-xl bg-slate-50 px-3.5 py-3">
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-800">{weekDays[day.weekday]}</p>
                      <p className="mt-0.5 truncate text-xs text-slate-500">{day.rules.length ? day.rules.map((rule) => `${shortTime(rule.start_time)}–${shortTime(rule.end_time)}`).join(', ') : 'Вихідний'}</p>
                    </div>
                    <span className="shrink-0 rounded-lg bg-white px-2.5 py-1.5 text-xs font-semibold text-blue-950 ring-1 ring-slate-200">{formatHours(day.minutes)}</span>
                  </div>
                ))}
              </div>
              <div className="mt-4 rounded-xl border border-blue-100 bg-blue-50/70 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-blue-950">Доступність на вибрані дати</p>
                  <span className="text-sm font-bold text-blue-950">{formatHours(availableMinutes)}</span>
                </div>
                <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
                  {periodByDay.map((day) => (
                    <div key={day.date} className="min-w-[74px] rounded-lg bg-white px-2 py-2 text-center ring-1 ring-blue-100">
                      <p className="text-[11px] text-slate-500">{weekdayShort(day.date)}</p>
                      <p className="mt-0.5 text-xs font-bold text-slate-800">{formatHours(day.minutes)}</p>
                    </div>
                  ))}
                </div>
              </div>
              {!availableMinutes && <div role="status" className="mt-4 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"><CircleAlert size={18} className="mt-0.5 shrink-0" /><p>На цей період немає доступних годин. Додайте графік або виняток, інакше оптимізатор не зможе розмістити заняття.</p></div>}
              <Link to="/settings" className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-blue-900 hover:text-blue-700">Налаштувати доступність <ArrowRight size={16} /></Link>
            </>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
          <SectionHeading icon={Target} title="Параметри оптимізації" description="Ці обмеження застосуються лише до нового плану." />
          <div className="mt-5 space-y-5">
            <WeightControl label="Вага пріоритету" value={alpha} onChange={(value) => setAlpha(value)} explanation="Наскільки сильніше план віддає перевагу важливим завданням." color="blue" />
            <WeightControl label="Вага терміновості" value={1 - alpha} onChange={(value) => setAlpha(1 - value)} explanation="Наскільки сильніше план віддає перевагу завданням із близьким дедлайном." color="violet" />
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="text-sm font-semibold text-slate-700">Максимум навчання на день
                <span className="mt-1 block text-base font-bold text-slate-900">{formatHours(maxDailyMinutes)}</span>
                <input aria-label="Максимум навчання на день, годин" type="range" min="0.5" max="24" step="0.5" value={maxDailyMinutes / 60} onChange={(event) => {
                  const next = Math.max(30, Math.min(1440, Math.round(Number(event.target.value) * 2) * 30))
                  setMaxDailyMinutes(next)
                  setMaxSessionMinutes((current) => Math.min(current, next))
                }} className="mt-2 w-full accent-blue-800" />
                <span className="mt-1 block text-xs font-normal text-slate-500">Враховує нові та зафіксовані сесії.</span>
              </label>
              <label className="text-sm font-semibold text-slate-700">Безперервна сесія
                <span className="mt-1 block text-base font-bold text-slate-900">{formatHours(maxSessionMinutes)}</span>
                <input aria-label="Максимальна тривалість безперервної сесії, годин" type="range" min="0.5" max={maxDailyMinutes / 60} step="0.5" value={maxSessionMinutes / 60} onChange={(event) => setMaxSessionMinutes(Math.max(30, Math.min(maxDailyMinutes, Math.round(Number(event.target.value) * 2) * 30)))} className="mt-2 w-full accent-blue-800" />
                <span className="mt-1 block text-xs font-normal text-slate-500">Після цього часу алгоритм закладає перерву.</span>
              </label>
            </div>
            <p className="-mt-3 text-xs leading-5 text-slate-500">Після досягнення ліміту безперервної роботи модель закладає перерву. Денне навантаження також враховує зафіксовані навчальні сесії.</p>
            <div className="flex items-center justify-between rounded-xl bg-slate-50 px-3.5 py-3 text-sm">
              <span className="font-medium text-slate-600">Сума ваг</span><span className={`font-bold ${Math.abs(alpha + (1 - alpha) - 1) < 1e-8 ? 'text-emerald-700' : 'text-rose-700'}`}>{Math.round(alpha * 100)}% + {Math.round((1 - alpha) * 100)}% = 100%</span>
            </div>
            <p className="text-xs text-slate-500">Параметри пріоритету й терміновості змінюють оцінку цільової функції. Тривалості задають жорсткі обмеження моделі.</p>
          </div>
        </section>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <SectionHeading icon={Sparkles} title="Побудувати розклад" description="Буде створена чернетка. Активний план залишиться без змін до вашого підтвердження." />
          </div>
          <button type="button" onClick={() => void createPlan()} disabled={!activeTasks.length || tasksQuery.isLoading || optimizeMutation.isPending} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-blue-950 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-900 disabled:cursor-not-allowed disabled:opacity-55">
            {optimizeMutation.isPending ? <LoaderCircle size={17} className="animate-spin" /> : <Sparkles size={17} />}
            {optimizeMutation.isPending ? 'Розраховуємо план…' : 'Створити оптимальний план'}
          </button>
        </div>
        {tasksQuery.isLoading && <LoadingLine label="Завантажуємо ваші завдання…" />}
        {tasksQuery.isError && <ErrorBanner message={getApiErrorMessage(tasksQuery.error, 'Не вдалося завантажити завдання.')} onRetry={() => void tasksQuery.refetch()} />}
        {!tasksQuery.isLoading && !tasksQuery.isError && !activeTasks.length && (
          <div className="mt-5 flex flex-col items-start gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 sm:flex-row sm:items-center sm:justify-between">
            <div><p className="font-semibold text-slate-800">Немає активних завдань для планування</p><p className="mt-1 text-sm text-slate-500">Створіть завдання або поверніть у роботу те, що ще потрібно виконати.</p></div>
            <Link to="/tasks" className="inline-flex items-center gap-2 rounded-lg bg-white px-3 py-2 text-sm font-semibold text-blue-950 ring-1 ring-slate-200 hover:bg-blue-50">Перейти до завдань <ArrowRight size={15} /></Link>
          </div>
        )}
      </section>

      {planLoading && <section className="rounded-2xl border border-slate-200 bg-white p-6"><LoadingLine label="Завантажуємо результат плану…" /></section>}
      {historyPlanId !== null && detailQuery.isError && <ErrorBanner message={getApiErrorMessage(detailQuery.error, 'Не вдалося завантажити результат плану.')} onRetry={() => void detailQuery.refetch()} />}
      {shownPlan && !planLoading && (
        <PlanResult
          plan={shownPlan}
          taskMap={taskMap}
          timezone={timezone}
          canActivate={canActivate}
          isActivating={activateMutation.isPending}
          isDeleting={deleteMutation.isPending}
          onActivate={() => void activate()}
          onDiscard={() => void discardDraft()}
        />
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
        <SectionHeading icon={History} title="Історія планів" description="Перегляньте попередні розрахунки та їхній статус." />
        {historyQuery.isLoading ? <div className="mt-5"><LoadingLine label="Завантажуємо історію…" /></div> : historyQuery.isError ? (
          <div className="mt-5"><ErrorBanner message={getApiErrorMessage(historyQuery.error, 'Не вдалося завантажити історію планів.')} onRetry={() => void historyQuery.refetch()} /></div>
        ) : !historyQuery.data?.results.length ? (
          <p className="mt-5 rounded-xl bg-slate-50 px-4 py-4 text-sm text-slate-500">Поки що планів немає. Результати оптимізації з’являться тут.</p>
        ) : (
          <ul className="mt-5 divide-y divide-slate-100">
            {historyQuery.data.results.map((plan) => (
              <li key={plan.id} className="flex flex-col justify-between gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center">
                <div>
                  <p className="font-semibold text-slate-800">{formatDate(plan.start_date, timezone)} — {formatDate(plan.end_date, timezone)}</p>
                  <p className="mt-1 text-xs text-slate-500">Створено {formatDateTime(plan.created_at, timezone)} · {plan.session_count} сесій · {plan.scheduled_task_count} завдань із розкладом</p>
                </div>
                <div className="flex items-center gap-2">
                  <PlanStatusBadge status={plan.status} />
                  <button type="button" onClick={() => showHistoricalPlan(plan.id)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">Результат <ChevronRight size={14} /></button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function PlanResult({ plan, taskMap, timezone, canActivate, isActivating, isDeleting, onActivate, onDiscard }: {
  plan: StudyPlan
  taskMap: Map<string, Task>
  timezone: string
  canActivate: boolean
  isActivating: boolean
  isDeleting: boolean
  onActivate: () => void
  onDiscard: () => void
}) {
  const summary = plan.calculation_summary
  const scheduledCount = summary.scheduled_tasks.length + summary.partially_scheduled_tasks.length
  const taskCount = scheduledCount + summary.unscheduled_tasks.length
  const solverStatus = summary.solver_status || plan.optimizer_status
  const taskSections = [
    { title: 'Повністю заплановані', tasks: summary.scheduled_tasks },
    { title: 'Частково заплановані', tasks: summary.partially_scheduled_tasks },
    { title: 'Незаплановані', tasks: summary.unscheduled_tasks },
  ]
  return (
    <section className="space-y-5 rounded-2xl border border-blue-100 bg-white p-5 shadow-sm sm:p-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
        <div>
          <div className="mb-2 flex flex-wrap items-center gap-2"><p className="text-sm font-semibold text-blue-700">Результат розрахунку</p><PlanStatusBadge status={plan.status} /></div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">План на {formatDate(plan.start_date, timezone)} — {formatDate(plan.end_date, timezone)}</h2>
          <p className="mt-2 text-sm text-slate-500">План ще не активний. Перегляньте результат і підтвердьте його, щоб показати сесії в календарі.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {plan.status === 'draft' && <button type="button" disabled={!canActivate || isActivating} onClick={onActivate} className="inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:cursor-not-allowed disabled:opacity-50">{isActivating ? <LoaderCircle size={16} className="animate-spin" /> : <Check size={16} />}{isActivating ? 'Активуємо…' : 'Активувати план'}</button>}
          <Link to="/calendar" className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Переглянути календар <ExternalLink size={15} /></Link>
          {plan.status === 'draft' && <button type="button" disabled={isDeleting} onClick={onDiscard} className="inline-flex items-center gap-2 rounded-xl border border-rose-200 px-3.5 py-2.5 text-sm font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50">{isDeleting ? <LoaderCircle size={15} className="animate-spin" /> : <Trash2 size={15} />}Відхилити</button>}
        </div>
      </div>

      {plan.status === 'active' && <div role="status" className="flex flex-col justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 sm:flex-row sm:items-center"><p className="text-sm font-medium text-emerald-900">План активний. Його навчальні сесії доступні в календарі.</p><Link to="/calendar" className="inline-flex items-center gap-1.5 text-sm font-bold text-emerald-900">Відкрити календар <ArrowRight size={15} /></Link></div>}
      {!canActivate && plan.status === 'draft' && <div role="status" className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900"><CircleAlert size={17} className="mt-0.5 shrink-0" /><span>Ця чернетка не містить активованого результату із сесіями. Перегляньте пояснення нижче та перевірте завдання й доступність.</span></div>}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <ResultMetric label="Статус оптимізатора" value={solverNames[solverStatus] ?? solverStatus} detail={summary.solver_message} />
        <ResultMetric label="Цільова оцінка" value={plan.objective_value === null ? '—' : Number(plan.objective_value).toFixed(3)} detail="Сума ваг слотів і бонусу повних завдань" />
        <ResultMetric label="Заплановано завдань" value={`${scheduledCount} з ${taskCount}`} detail={`${summary.scheduled_tasks.length} повністю · ${summary.partially_scheduled_tasks.length} частково`} />
        <ResultMetric label="Навчальний час" value={formatDuration(summary.total_planned_minutes)} detail={`${plan.sessions.length} часових блоків`} />
      </div>

      {summary.diagnostics.length > 0 && <div className="rounded-xl border border-amber-100 bg-amber-50/70 p-4"><h3 className="text-sm font-bold text-amber-950">Пояснення результату</h3><ul className="mt-2 space-y-1.5">{summary.diagnostics.map((item, index) => <li key={`${item.code}-${item.task_id ?? 'all'}-${index}`} className="flex gap-2 text-sm text-amber-900"><span className="mt-2 size-1.5 shrink-0 rounded-full bg-amber-500" /><span>{item.message}</span></li>)}</ul></div>}

      <div className="grid gap-5 xl:grid-cols-[1.2fr_0.8fr]">
        <div className="rounded-xl border border-slate-200 p-4 sm:p-5">
          <h3 className="font-bold text-slate-900">Планування завдань</h3>
          {!taskSections.some((section) => section.tasks.length) ? <p className="mt-3 text-sm text-slate-500">Оптимізатор не отримав завдань для планування.</p> : (
            <div className="mt-3 space-y-4">
              {taskSections.map((section) => section.tasks.length > 0 && <div key={section.title}>
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">{section.title} · {section.tasks.length}</h4>
                <div className="space-y-2.5">{section.tasks.map((task) => <TaskResultRow key={`${task.task_id}-${task.status}`} task={task} taskDetails={taskMap.get(String(task.task_id))} diagnostics={summary.diagnostics} timezone={timezone} />)}</div>
              </div>)}
            </div>
          )}
        </div>
        <div className="rounded-xl border border-slate-200 p-4 sm:p-5">
          <h3 className="font-bold text-slate-900">Навантаження за днями</h3>
          {!summary.daily_load.length ? <p className="mt-3 text-sm text-slate-500">Оптимізатор не додав заняття в цей період.</p> : <div className="mt-4 space-y-3">{summary.daily_load.map((day) => <DailyLoadRow key={day.date} item={day} timezone={timezone} />)}</div>}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2"><div><h3 className="font-bold text-slate-900">Попередній розклад</h3><p className="mt-1 text-xs text-slate-500">Чернетка не з’явиться в активному календарі, доки ви її не активуєте.</p></div><span className="rounded-lg bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-600">{plan.sessions.length} блоків</span></div>
        {!plan.sessions.length ? <p className="mt-4 rounded-lg bg-slate-50 px-3.5 py-3 text-sm text-slate-500">Немає часових блоків для попереднього перегляду. Перевірте пояснення до незапланованих завдань.</p> : <SessionPreview sessions={plan.sessions} taskMap={taskMap} timezone={timezone} />}
      </div>
    </section>
  )
}

function TaskResultRow({ task, taskDetails, diagnostics, timezone }: { task: PlannedTask; taskDetails?: Task; diagnostics: PlanDiagnostic[]; timezone: string }) {
  const reason = diagnostics.find((item) => String(item.task_id) === String(task.task_id))?.message ?? reasonFor(task.diagnostic_codes)
  const statusColor = task.status === 'scheduled' ? 'bg-emerald-50 text-emerald-800' : task.status === 'partially_scheduled' ? 'bg-amber-50 text-amber-800' : 'bg-slate-100 text-slate-700'
  return (
    <article className="rounded-xl bg-slate-50 p-3.5">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-start">
        <div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-900">{task.title}</p><p className="mt-0.5 text-xs text-slate-500">{taskDetails?.subject_name ?? 'Предмет не вказаний'} · Пріоритет {taskDetails?.priority ?? '—'}/5 · Дедлайн: {formatDeadline(taskDetails?.deadline ?? null, timezone)}</p></div>
        <span className={`w-fit shrink-0 rounded-lg px-2.5 py-1 text-[11px] font-bold ${statusColor}`}>{statusNames[task.status] ?? task.status}</span>
      </div>
      <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
        <div><p className="text-slate-500">Потрібно</p><p className="mt-0.5 font-semibold text-slate-800">{formatDuration(task.required_minutes)}</p></div>
        <div><p className="text-slate-500">У плані</p><p className="mt-0.5 font-semibold text-blue-950">{formatDuration(task.planned_minutes)}</p></div>
        <div><p className="text-slate-500">Залишок</p><p className="mt-0.5 font-semibold text-slate-800">{formatDuration(task.remaining_minutes)}</p></div>
      </div>
      {task.status !== 'scheduled' && reason && <p className="mt-3 flex gap-1.5 text-xs leading-5 text-amber-800"><CircleAlert size={14} className="mt-0.5 shrink-0" />{reason}</p>}
    </article>
  )
}

function SessionPreview({ sessions, taskMap, timezone }: { sessions: StudyPlan['sessions']; taskMap: Map<string, Task>; timezone: string }) {
  const grouped = new Map<string, StudyPlan['sessions']>()
  for (const session of [...sessions].sort((a, b) => a.start_at.localeCompare(b.start_at))) {
    const day = dateInTimezone(session.start_at, timezone)
    grouped.set(day, [...(grouped.get(day) ?? []), session])
  }
  return <div className="mt-4 grid gap-3 md:grid-cols-2">{[...grouped.entries()].map(([date, daySessions]) => (
    <div key={date} className="rounded-xl bg-slate-50 p-3.5">
      <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">{formatDate(date, timezone)}</h4>
      <ul className="space-y-2">{daySessions.map((session) => {
        const task = taskMap.get(String(session.task_id))
        return <li key={session.id} className="flex items-start gap-3 rounded-lg bg-white px-3 py-2.5 ring-1 ring-slate-200">
          <span className="mt-0.5 h-9 w-1 shrink-0 rounded-full bg-blue-900" />
          <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-800">{session.task_title}</p><p className="mt-0.5 text-xs text-slate-500">{task?.subject_name ?? 'Предмет'} · {formatTime(session.start_at, timezone)}–{formatTime(session.end_at, timezone)} · {formatDuration(session.duration_minutes)}</p></div>
        </li>
      })}</ul>
    </div>
  ))}</div>
}

function DailyLoadRow({ item, timezone }: { item: DailyLoad; timezone: string }) {
  const percent = item.max_daily_minutes > 0 ? Math.min(100, (item.total_minutes / item.max_daily_minutes) * 100) : 0
  return <div>
    <div className="mb-1.5 flex items-center justify-between gap-3 text-xs"><span className="font-semibold text-slate-700">{formatDate(item.date, timezone)}</span><span className="text-slate-500">{formatHours(item.total_minutes)} / {formatHours(item.max_daily_minutes)}</span></div>
    <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className={`h-full rounded-full ${percent > 95 ? 'bg-amber-500' : 'bg-blue-800'}`} style={{ width: `${percent}%` }} /></div>
    {item.fixed_minutes > 0 && <p className="mt-1 text-[11px] text-slate-500">{formatHours(item.planned_minutes)} у новому плані · {formatHours(item.fixed_minutes)} вже зайнято</p>}
  </div>
}

function WeightControl({ label, value, onChange, explanation, color }: { label: string; value: number; onChange: (value: number) => void; explanation: string; color: 'blue' | 'violet' }) {
  const percent = Math.round(value * 100)
  return <label className="block">
    <span className="flex items-center justify-between gap-3 text-sm font-semibold text-slate-700"><span>{label}</span><span className={`rounded-lg px-2.5 py-1 text-xs font-bold ${color === 'blue' ? 'bg-blue-50 text-blue-900' : 'bg-violet-50 text-violet-900'}`}>{percent}%</span></span>
    <input aria-label={label} type="range" min="0" max="100" step="5" value={percent} onChange={(event) => onChange(Number(event.target.value) / 100)} className={`mt-2 w-full ${color === 'blue' ? 'accent-blue-800' : 'accent-violet-800'}`} />
    <span className="mt-1 block text-xs leading-5 text-slate-500">{explanation}</span>
  </label>
}

function MetricCard({ icon: Icon, label, value, detail }: { icon: typeof BookOpen; label: string; value: string; detail: string }) {
  return <article className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5"><div className="flex items-start justify-between gap-3"><div><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold tracking-tight text-slate-900">{value}</p></div><span className="grid size-10 place-items-center rounded-xl bg-blue-50 text-blue-900"><Icon size={20} /></span></div><p className="mt-2 text-xs text-slate-500">{detail}</p></article>
}

function SectionHeading({ icon: Icon, title, description }: { icon: typeof CalendarDays; title: string; description: string }) {
  return <div className="flex items-start gap-3"><span className="grid size-10 shrink-0 place-items-center rounded-xl bg-blue-50 text-blue-900"><Icon size={19} /></span><div><h2 className="font-bold text-slate-900">{title}</h2><p className="mt-0.5 text-sm leading-5 text-slate-500">{description}</p></div></div>
}

function ResultMetric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return <div className="min-w-0 rounded-xl bg-slate-50 p-3.5"><p className="text-xs font-medium text-slate-500">{label}</p><p className="mt-1 truncate text-lg font-bold text-slate-900">{value}</p><p className="mt-1 line-clamp-2 text-[11px] leading-4 text-slate-500">{detail}</p></div>
}

function PlanStatusBadge({ status }: { status: string }) {
  const color = status === 'active' ? 'bg-emerald-50 text-emerald-800' : status === 'draft' ? 'bg-amber-50 text-amber-800' : status === 'archived' ? 'bg-slate-100 text-slate-600' : 'bg-blue-50 text-blue-800'
  return <span className={`rounded-lg px-2.5 py-1 text-xs font-bold ${color}`}>{planNames[status] ?? status}</span>
}

function ErrorBanner({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div role="alert" className="mt-4 flex flex-col justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 sm:flex-row sm:items-center"><span>{message}</span><button type="button" onClick={onRetry} className="inline-flex shrink-0 items-center gap-1.5 font-semibold"><RefreshCw size={14} /> Повторити</button></div>
}

function LoadingLine({ label }: { label: string }) {
  return <div role="status" className="flex items-center gap-2 py-4 text-sm text-slate-500"><LoaderCircle size={17} className="animate-spin" />{label}</div>
}

function makeWeeklyAvailability(rules: AvailabilityRule[]) {
  return weekDays.map((_, weekday) => {
    const active = rules.filter((rule) => rule.weekday === weekday && rule.is_active).sort((a, b) => a.start_time.localeCompare(b.start_time))
    return { weekday, rules: active, minutes: active.reduce((sum, rule) => sum + timeMinutes(rule.end_time) - timeMinutes(rule.start_time), 0) }
  })
}

function makeDailyAvailability(intervals: { start_at: string; duration_minutes: number }[], timezone: string, startDate: string, daysCount: number) {
  const days = new Map<string, number>()
  for (let offset = 0; offset < daysCount; offset += 1) days.set(addDays(startDate, offset), 0)
  for (const interval of intervals) {
    const date = dateInTimezone(interval.start_at, timezone)
    days.set(date, (days.get(date) ?? 0) + interval.duration_minutes)
  }
  return [...days.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([date, minutes]) => ({ date, minutes }))
}

function todayInTimezone(timezone: string) {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date())
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]))
  return `${values.year}-${values.month}-${values.day}`
}

function addDays(date: string, days: number) {
  const value = new Date(`${date}T12:00:00Z`)
  value.setUTCDate(value.getUTCDate() + days)
  return value.toISOString().slice(0, 10)
}

function dateInTimezone(value: string, timezone: string) {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date(value))
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]))
  return `${values.year}-${values.month}-${values.day}`
}

function formatDate(value: string, timezone: string) {
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T12:00:00Z`) : new Date(value)
  return new Intl.DateTimeFormat('uk-UA', { timeZone: /^\d{4}-\d{2}-\d{2}$/.test(value) ? 'UTC' : timezone, day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}

function formatDateTime(value: string, timezone: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: timezone, dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

function formatDeadline(value: string | null, timezone: string) {
  return value ? formatDateTime(value, timezone) : 'без дедлайну'
}

function formatTime(value: string, timezone: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: timezone, hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}

function weekdayShort(date: string) {
  return new Intl.DateTimeFormat('uk-UA', { timeZone: 'UTC', weekday: 'short' }).format(new Date(`${date}T12:00:00Z`))
}

function formatDuration(minutes: number) {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (!hours) return `${rest} хв`
  return rest ? `${hours} год ${rest} хв` : `${hours} год`
}

function formatHours(minutes: number) {
  const hours = minutes / 60
  return `${Number.isInteger(hours) ? hours : hours.toFixed(1)} год`
}

function timeMinutes(value: string) {
  const [hours, minutes] = value.split(':').map(Number)
  return hours * 60 + minutes
}

function shortTime(value: string) {
  return value.slice(0, 5)
}

function roundToHalfHour(minutes: number) {
  return Math.max(30, Math.round(minutes / 30) * 30)
}

function reasonFor(codes: string[]) {
  const explanations: Record<string, string> = {
    deadline_passed: 'Дедлайн уже минув.',
    no_availability: 'На вибраний період не припадають доступні часові проміжки.',
    no_future_availability: 'У періоді не залишилося майбутніх доступних слотів.',
    deadline_before_availability: 'Доступний час починається після дедлайну.',
    fixed_sessions_conflict: 'Доступні проміжки зайняті зафіксованими сесіями.',
    insufficient_capacity: 'До дедлайну доступно менше часу, ніж потрібно завданню.',
    shared_capacity_limit: 'Час обмежений денним лімітом, перервами або іншими завданнями.',
  }
  return codes.map((code) => explanations[code]).find(Boolean) ?? 'Не вистачило часу або доступних слотів для повного планування.'
}
