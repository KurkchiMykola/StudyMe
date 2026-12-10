import { useState, type ReactNode } from 'react'
import { Check, ChevronDown, ChevronLeft, ChevronRight, ClipboardList, LoaderCircle, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { Modal } from '../components/ui/Modal'
import { useToast } from '../components/ui/useToast'
import { getApiErrorMessage } from '../features/auth/authErrors'
import { useAuth } from '../features/auth/useAuth'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { useSubjects } from '../features/subjects/subjectQueries'
import { TaskForm, type TaskFormSubmission } from '../features/tasks/TaskForm'
import type { Task, TaskInput, TaskStatus } from '../features/tasks/taskApi'
import { taskKeys, useChangeTaskStatus, useCompleteTask, useDeleteTask, useSaveTask, useTasks } from '../features/tasks/taskQueries'
import { priorityColors, statusLabels } from '../features/tasks/taskPresentation'
import { useQueryClient } from '@tanstack/react-query'

const statuses: TaskStatus[] = ['new', 'in_progress', 'completed', 'archived']

export function TasksPage() {
  const [urlParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [subjectFilter, setSubjectFilter] = useState(urlParams.get('subject') ?? '')
  const [statusFilter, setStatusFilter] = useState('')
  const [priorityFilter, setPriorityFilter] = useState('')
  const [overdueFilter, setOverdueFilter] = useState('')
  const [ordering, setOrdering] = useState('-priority')
  const [page, setPage] = useState(1)
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<Task | null>(null)
  const { user } = useAuth()
  const showToast = useToast()
  const queryClient = useQueryClient()
  const debouncedSearch = useDebouncedValue(search)
  const subjectsQuery = useSubjects({ page_size: 100 })
  const taskQuery = useTasks({
    subject: subjectFilter ? Number(subjectFilter) : undefined,
    status: statusFilter ? statusFilter as TaskStatus : undefined,
    priority: priorityFilter ? Number(priorityFilter) : undefined,
    overdue: overdueFilter ? overdueFilter as 'true' | 'false' : undefined,
    search: debouncedSearch || undefined,
    ordering,
    page,
    page_size: 20,
  })
  const saveTask = useSaveTask()
  const deleteTask = useDeleteTask()
  const changeStatus = useChangeTaskStatus()
  const completeTask = useCompleteTask()

  function resetPage(action: () => void) {
    action()
    setPage(1)
  }

  async function save(values: TaskFormSubmission) {
    const input: TaskInput = values
    try {
      await saveTask.mutateAsync({ id: editing?.id, input })
      showToast(editing ? 'Завдання оновлено.' : 'Завдання створено.')
      setEditing(null)
      setCreating(false)
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося зберегти завдання.'), 'error')
    }
  }

  async function remove(task: Task) {
    const warning = task.study_session_count
      ? ` До нього прив’язано ${task.study_session_count} навчальних сесій. Сервер заблокує видалення, щоб зберегти історію.`
      : ' Цю дію не можна скасувати.'
    if (!window.confirm(`Видалити завдання «${task.title}»?${warning}`)) return
    try {
      await deleteTask.mutateAsync(task.id)
      showToast('Завдання видалено.')
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося видалити завдання.'), 'error')
    }
  }

  async function updateStatus(task: Task, nextStatus: TaskStatus) {
    try {
      await changeStatus.mutateAsync({ id: task.id, status: nextStatus })
      showToast(`Статус завдання «${task.title}» змінено.`)
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося змінити статус.'), 'error')
      await queryClient.invalidateQueries({ queryKey: taskKeys.all })
    }
  }

  async function complete(task: Task) {
    try {
      await completeTask.mutateAsync(task.id)
      showToast('Завдання позначено виконаним.')
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося завершити завдання.'), 'error')
    }
  }

  const pageCount = Math.max(1, Math.ceil((taskQuery.data?.count ?? 0) / 20))
  const hasFilters = Boolean(search || subjectFilter || statusFilter || priorityFilter || overdueFilter)

  return (
    <section className="mx-auto max-w-7xl">
      <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="mb-2 text-sm font-semibold text-blue-700">Навчальний простір</p>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">Мої завдання</h1>
          <p className="mt-2 text-slate-500">Плануйте роботу за предметами, дедлайнами та пріоритетами.</p>
        </div>
        <button type="button" onClick={() => setCreating(true)} className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-900">
          <Plus size={18} /> Додати завдання
        </button>
      </div>

      <div className="mb-5 grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm md:grid-cols-2 xl:grid-cols-[minmax(210px,1.4fr)_repeat(4,minmax(130px,1fr))_minmax(145px,1fr)]">
        <label className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-slate-400 focus-within:border-blue-800 focus-within:ring-4 focus-within:ring-blue-900/10">
          <Search size={16} /><input value={search} onChange={(event) => resetPage(() => setSearch(event.target.value))} className="min-w-0 flex-1 bg-transparent text-sm text-slate-800 outline-none placeholder:text-slate-400" placeholder="Пошук завдань…" aria-label="Пошук завдань" />
        </label>
        <FilterSelect ariaLabel="Фільтр за предметом" value={subjectFilter} onChange={(value) => resetPage(() => setSubjectFilter(value))}>
          <option value="">Усі предмети</option>{subjectsQuery.data?.results.map((subject) => <option key={subject.id} value={subject.id}>{subject.name}</option>)}
        </FilterSelect>
        <FilterSelect ariaLabel="Фільтр за статусом" value={statusFilter} onChange={(value) => resetPage(() => setStatusFilter(value))}>
          <option value="">Усі статуси</option>{statuses.map((status) => <option key={status} value={status}>{statusLabels[status]}</option>)}
        </FilterSelect>
        <FilterSelect ariaLabel="Фільтр за пріоритетом" value={priorityFilter} onChange={(value) => resetPage(() => setPriorityFilter(value))}>
          <option value="">Усі пріоритети</option>{[5, 4, 3, 2, 1].map((priority) => <option key={priority} value={priority}>Пріоритет {priority}</option>)}
        </FilterSelect>
        <FilterSelect ariaLabel="Фільтр за дедлайном" value={overdueFilter} onChange={(value) => resetPage(() => setOverdueFilter(value))}>
          <option value="">Будь-який дедлайн</option><option value="true">Прострочені</option><option value="false">Не прострочені</option>
        </FilterSelect>
        <FilterSelect ariaLabel="Сортування завдань" value={ordering} onChange={setOrdering}>
          <option value="-priority">Пріоритет: спочатку високий</option><option value="priority">Пріоритет: спочатку низький</option><option value="deadline">Дедлайн: найближчий</option><option value="-deadline">Дедлайн: найпізніший</option><option value="title">Назва: А—Я</option><option value="-created_at">Нові спочатку</option>
        </FilterSelect>
      </div>

      {taskQuery.isPending ? <LoadingTable /> : taskQuery.isError ? (
        <div className="rounded-2xl border border-rose-200 bg-white p-9 text-center"><p className="font-semibold text-slate-900">Не вдалося завантажити завдання</p><p className="mt-1 text-sm text-slate-500">Перевірте з’єднання та повторіть спробу.</p><button type="button" onClick={() => void taskQuery.refetch()} className="mt-4 rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Спробувати знову</button></div>
      ) : taskQuery.data.results.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
          <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-blue-50 text-blue-900"><ClipboardList size={22} /></span>
          <h2 className="mt-4 text-lg font-semibold text-slate-900">{hasFilters ? 'Нічого не знайдено' : 'Поки немає завдань'}</h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">{hasFilters ? 'Змініть фільтри або очистьте пошук.' : 'Створіть перше завдання та вкажіть предмет, дедлайн і пріоритет.'}</p>
          {hasFilters ? <button type="button" onClick={() => { setSearch(''); setSubjectFilter(''); setStatusFilter(''); setPriorityFilter(''); setOverdueFilter(''); setPage(1) }} className="mt-5 text-sm font-semibold text-blue-900 hover:underline">Очистити фільтри</button> : <button type="button" onClick={() => setCreating(true)} className="mt-5 inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900"><Plus size={17} /> Створити завдання</button>}
        </div>
      ) : (
        <>
          <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full min-w-[980px] border-collapse text-left">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3.5">Завдання</th><th className="px-4 py-3.5">Предмет</th><th className="px-4 py-3.5">Дедлайн</th><th className="px-4 py-3.5">Залишилось</th><th className="px-4 py-3.5">Пріоритет</th><th className="px-4 py-3.5">Статус</th><th className="px-4 py-3.5 text-right">Дії</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {taskQuery.data.results.map((task) => (
                  <tr key={task.id} className="transition hover:bg-slate-50/70">
                    <td className="max-w-[280px] px-4 py-4"><span className="block truncate font-semibold text-slate-900">{task.title}</span>{task.description && <span className="mt-1 block truncate text-xs text-slate-500">{task.description}</span>}</td>
                    <td className="px-4 py-4 text-sm text-slate-600">{task.subject_name}</td>
                    <td className="px-4 py-4"><span className={`text-sm ${task.is_overdue ? 'font-semibold text-rose-700' : 'text-slate-600'}`}>{task.is_overdue && <span className="mr-1 rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-bold uppercase">прострочено</span>}{formatDeadline(task.deadline, user?.profile.timezone ?? 'Europe/Kyiv')}</span></td>
                    <td className="whitespace-nowrap px-4 py-4 text-sm text-slate-600">{task.estimated_remaining_minutes} хв</td>
                    <td className="px-4 py-4"><span className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-bold ring-1 ring-inset ${priorityColors(task.priority)}`}><span aria-hidden="true">●</span> {task.priority}</span></td>
                    <td className="px-4 py-4"><select aria-label={`Статус: ${task.title}`} value={task.status} disabled={changeStatus.isPending} onChange={(event) => void updateStatus(task, event.target.value as TaskStatus)} className="max-w-36 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 outline-none focus:border-blue-800 disabled:opacity-60">{statuses.map((status) => <option key={status} value={status}>{statusLabels[status]}</option>)}</select></td>
                    <td className="px-4 py-4"><div className="flex justify-end gap-1">
                      {task.status !== 'completed' && task.status !== 'archived' && <button type="button" onClick={() => void complete(task)} disabled={completeTask.isPending} aria-label={`Позначити виконаним: ${task.title}`} title="Позначити виконаним" className="grid size-8 place-items-center rounded-lg text-emerald-700 hover:bg-emerald-50 disabled:opacity-50"><Check size={17} /></button>}
                      <button type="button" onClick={() => setEditing(task)} aria-label={`Редагувати: ${task.title}`} title="Редагувати" className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-blue-900"><Pencil size={16} /></button>
                      <button type="button" onClick={() => void remove(task)} disabled={deleteTask.isPending} aria-label={`Видалити: ${task.title}`} title="Видалити" className="grid size-8 place-items-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-700 disabled:opacity-50"><Trash2 size={16} /></button>
                    </div></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 flex flex-col gap-3 text-sm text-slate-500 sm:flex-row sm:items-center sm:justify-between">
            <span>Завдань: {taskQuery.data.count}</span>
            <div className="flex items-center gap-2 self-end sm:self-auto"><button type="button" onClick={() => setPage((value) => Math.max(1, value - 1))} disabled={page <= 1} aria-label="Попередня сторінка" className="grid size-9 place-items-center rounded-lg border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40"><ChevronLeft size={17} /></button><span>Сторінка {page} з {pageCount}</span><button type="button" onClick={() => setPage((value) => Math.min(pageCount, value + 1))} disabled={page >= pageCount} aria-label="Наступна сторінка" className="grid size-9 place-items-center rounded-lg border border-slate-200 bg-white hover:bg-slate-50 disabled:opacity-40"><ChevronRight size={17} /></button></div>
          </div>
        </>
      )}

      {(creating || editing) && <Modal title={editing ? 'Редагувати завдання' : 'Нове завдання'} onClose={() => { setCreating(false); setEditing(null) }} size="max-w-2xl">
        {subjectsQuery.isPending ? <div className="grid min-h-40 place-items-center text-sm text-slate-500"><LoaderCircle className="animate-spin" /></div> : subjectsQuery.isError ? <p role="alert" className="text-sm text-rose-700">Не вдалося завантажити предмети для форми.</p> : <TaskForm key={editing?.id ?? 'new-task'} task={editing ?? undefined} subjects={subjectsQuery.data.results} timeZone={user?.profile.timezone ?? 'Europe/Kyiv'} busy={saveTask.isPending} onSubmit={save} />}
      </Modal>}
    </section>
  )
}

function FilterSelect({ value, onChange, ariaLabel, children }: { value: string; onChange: (value: string) => void; ariaLabel: string; children: ReactNode }) {
  return <span className="relative"><select value={value} onChange={(event) => onChange(event.target.value)} aria-label={ariaLabel} className="w-full appearance-none rounded-xl border border-slate-200 bg-white px-3 py-2.5 pr-8 text-sm text-slate-600 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10">{children}</select><ChevronDown size={15} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-slate-400" /></span>
}

function LoadingTable() {
  return <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white p-4" aria-label="Завантаження завдань">{Array.from({ length: 6 }, (_, index) => <div key={index} className="flex animate-pulse items-center gap-4 border-b border-slate-100 py-5 last:border-0"><div className="h-4 flex-1 rounded bg-slate-100" /><div className="h-4 w-28 rounded bg-slate-100" /><div className="h-4 w-20 rounded bg-slate-100" /></div>)}</div>
}

function formatDeadline(value: string | null, timeZone: string) {
  if (!value) return <span className="text-slate-400">Без дедлайну</span>
  return new Intl.DateTimeFormat('uk-UA', { timeZone, dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}
