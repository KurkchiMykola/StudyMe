import { ArrowLeft, BookOpen, CircleAlert, LoaderCircle } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { useSubject } from '../features/subjects/subjectQueries'
import { useTasks } from '../features/tasks/taskQueries'
import { useAuth } from '../features/auth/useAuth'
import { formatTaskDeadline, statusLabels } from '../features/tasks/taskPresentation'

export function SubjectDetailPage() {
  const { subjectId = '' } = useParams()
  const id = Number(subjectId)
  const subjectQuery = useSubject(id)
  const tasksQuery = useTasks({ subject: id, page_size: 100, ordering: 'deadline' })
  const { user } = useAuth()

  if (subjectQuery.isPending) return <Loading />
  if (subjectQuery.isError) {
    return <div className="rounded-2xl border border-rose-200 bg-white p-8 text-center"><CircleAlert className="mx-auto text-rose-600" /><p className="mt-3 font-semibold text-slate-900">Не вдалося завантажити предмет</p><p className="mt-1 text-sm text-slate-500">Можливо, предмет видалено або він недоступний.</p><Link to="/subjects" className="mt-4 inline-block text-sm font-semibold text-blue-900 hover:underline">До моїх предметів</Link></div>
  }

  const subject = subjectQuery.data
  return (
    <section className="mx-auto max-w-5xl">
      <Link to="/subjects" className="mb-6 inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-blue-900"><ArrowLeft size={17} /> Усі предмети</Link>
      <div className="mb-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
          <span className="grid size-14 shrink-0 place-items-center rounded-2xl text-white" style={{ backgroundColor: subject.color }}><BookOpen size={25} /></span>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-blue-700">Предмет</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">{subject.name}</h1>
            {subject.teacher && <p className="mt-1 text-slate-500">Викладач: {subject.teacher}</p>}
            {subject.description && <p className="mt-4 max-w-3xl whitespace-pre-wrap text-sm leading-6 text-slate-600">{subject.description}</p>}
          </div>
          <div className="rounded-xl bg-slate-50 px-4 py-3 text-center"><p className="text-2xl font-bold text-slate-900">{subject.progress_percent}%</p><p className="text-xs text-slate-500">виконано</p></div>
        </div>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <Metric label="Усього завдань" value={subject.task_count} />
          <Metric label="Виконано" value={subject.completed_task_count} />
          <Metric label="Активних залишилось" value={Math.max(subject.active_task_count - subject.completed_task_count, 0)} />
        </div>
      </div>

      <div className="mb-4 flex items-end justify-between gap-3"><div><h2 className="text-xl font-bold text-slate-900">Завдання предмета</h2><p className="mt-1 text-sm text-slate-500">Список завдань, пов’язаних із цим предметом.</p></div><Link to={`/tasks?subject=${subject.id}`} className="text-sm font-semibold text-blue-900 hover:underline">Керувати завданнями</Link></div>
      {tasksQuery.isPending ? <Loading /> : tasksQuery.isError ? <ErrorPanel onRetry={() => void tasksQuery.refetch()} /> : tasksQuery.data.results.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-9 text-center"><p className="font-semibold text-slate-900">Для цього предмета ще немає завдань</p><Link to={`/tasks?subject=${subject.id}`} className="mt-3 inline-block text-sm font-semibold text-blue-900 hover:underline">Додати перше завдання</Link></div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          {tasksQuery.data.results.map((task) => (
            <Link key={task.id} to={`/tasks?subject=${subject.id}`} className="flex flex-col gap-2 border-b border-slate-100 px-5 py-4 last:border-b-0 sm:flex-row sm:items-center sm:justify-between">
              <span><span className="block font-semibold text-slate-800">{task.title}</span><span className="mt-1 block text-xs text-slate-500">{task.estimated_remaining_minutes} хв · Пріоритет {task.priority}</span></span>
              <span className="flex items-center gap-3 text-sm"><span className={task.is_overdue ? 'font-medium text-rose-700' : 'text-slate-500'}>{task.is_overdue ? 'Прострочене · ' : ''}{formatTaskDeadline(task.deadline, user?.profile.timezone ?? 'Europe/Kyiv')}</span><span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">{statusLabels[task.status]}</span></span>
            </Link>
          ))}
        </div>
      )}
    </section>
  )
}

function Metric({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl border border-slate-100 bg-slate-50 px-4 py-3"><p className="text-xs font-medium text-slate-500">{label}</p><p className="mt-1 text-lg font-bold text-slate-900">{value}</p></div>
}

function Loading() {
  return <div className="grid min-h-40 place-items-center rounded-2xl border border-slate-200 bg-white text-sm text-slate-500"><span className="inline-flex items-center gap-2"><LoaderCircle size={17} className="animate-spin" /> Завантажуємо…</span></div>
}

function ErrorPanel({ onRetry }: { onRetry: () => void }) {
  return <div className="rounded-2xl border border-rose-200 bg-white p-8 text-center"><p className="font-semibold text-slate-900">Не вдалося завантажити завдання</p><button type="button" onClick={onRetry} className="mt-3 text-sm font-semibold text-blue-900 hover:underline">Спробувати знову</button></div>
}
