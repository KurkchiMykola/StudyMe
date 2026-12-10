import { useState } from 'react'
import { BookOpen, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Modal } from '../components/ui/Modal'
import { useToast } from '../components/ui/useToast'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { SubjectForm } from '../features/subjects/SubjectForm'
import type { Subject, SubjectInput } from '../features/subjects/subjectApi'
import { subjectKeys, useDeleteSubject, useSaveSubject, useSubjects } from '../features/subjects/subjectQueries'
import { useQueryClient } from '@tanstack/react-query'
import { getApiErrorMessage } from '../features/auth/authErrors'

export function SubjectsPage() {
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState<Subject | null>(null)
  const [creating, setCreating] = useState(false)
  const queryClient = useQueryClient()
  const showToast = useToast()
  const debouncedSearch = useDebouncedValue(search)
  const subjectsQuery = useSubjects({ search: debouncedSearch || undefined, page_size: 100 })
  const saveSubject = useSaveSubject()
  const deleteSubject = useDeleteSubject()

  async function save(values: SubjectInput) {
    try {
      await saveSubject.mutateAsync({ id: editing?.id, input: values })
      showToast(editing ? 'Предмет оновлено.' : 'Предмет створено.')
      setEditing(null)
      setCreating(false)
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося зберегти предмет.'), 'error')
    }
  }

  async function remove(subject: Subject) {
    if (!window.confirm(`Видалити предмет «${subject.name}»? ${subject.task_count ? 'Предмет із завданнями не буде видалений — їхню історію збережено.' : 'Цю дію не можна скасувати.'}`)) return
    try {
      await deleteSubject.mutateAsync(subject.id)
      showToast('Предмет видалено.')
      await queryClient.invalidateQueries({ queryKey: subjectKeys.all })
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося видалити предмет.'), 'error')
    }
  }

  return (
    <section className="mx-auto max-w-7xl">
      <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="mb-2 text-sm font-semibold text-blue-700">Навчальний простір</p>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">Мої предмети</h1>
          <p className="mt-2 text-slate-500">Предмети, викладачі та прогрес виконання завдань.</p>
        </div>
        <button type="button" onClick={() => setCreating(true)} className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-900">
          <Plus size={18} /> Додати предмет
        </button>
      </div>

      <label className="mb-6 flex max-w-md items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-slate-400 shadow-sm focus-within:border-blue-800 focus-within:ring-4 focus-within:ring-blue-900/10">
        <Search size={17} />
        <input value={search} onChange={(event) => setSearch(event.target.value)} className="min-w-0 flex-1 bg-transparent text-sm text-slate-800 outline-none placeholder:text-slate-400" placeholder="Пошук предмета, викладача…" aria-label="Пошук предметів" />
      </label>

      {subjectsQuery.isPending ? <LoadingGrid /> : subjectsQuery.isError ? (
        <div className="rounded-2xl border border-rose-200 bg-white p-8 text-center">
          <p className="font-semibold text-slate-900">Не вдалося завантажити предмети</p>
          <p className="mt-1 text-sm text-slate-500">Перевірте з’єднання та повторіть спробу.</p>
          <button type="button" onClick={() => void subjectsQuery.refetch()} className="mt-4 rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Спробувати знову</button>
        </div>
      ) : subjectsQuery.data.results.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
          <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-blue-50 text-blue-900"><BookOpen size={22} /></span>
          <h2 className="mt-4 text-lg font-semibold text-slate-900">{search ? 'Нічого не знайдено' : 'Поки немає предметів'}</h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">{search ? 'Спробуйте інший пошуковий запит.' : 'Додайте предмет, щоб упорядкувати завдання та відстежувати свій навчальний прогрес.'}</p>
          {!search && <button type="button" onClick={() => setCreating(true)} className="mt-5 inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900"><Plus size={17} /> Створити предмет</button>}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {subjectsQuery.data.results.map((subject) => (
            <article key={subject.id} className="group rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
              <div className="mb-4 flex items-start justify-between gap-3">
                <Link to={`/subjects/${subject.id}`} className="flex min-w-0 items-center gap-3">
                  <span className="grid size-11 shrink-0 place-items-center rounded-xl text-white" style={{ backgroundColor: subject.color }}><BookOpen size={20} /></span>
                  <span className="min-w-0"><span className="block truncate font-semibold text-slate-900 group-hover:text-blue-900">{subject.name}</span><span className="mt-0.5 block truncate text-xs text-slate-500">{subject.teacher || 'Викладача не вказано'}</span></span>
                </Link>
                <div className="flex shrink-0 gap-1">
                  <button type="button" onClick={() => setEditing(subject)} title="Редагувати" aria-label={`Редагувати ${subject.name}`} className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-blue-900"><Pencil size={16} /></button>
                  <button type="button" onClick={() => void remove(subject)} disabled={deleteSubject.isPending} title="Видалити" aria-label={`Видалити ${subject.name}`} className="grid size-8 place-items-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-700 disabled:opacity-50"><Trash2 size={16} /></button>
                </div>
              </div>
              {subject.description && <p className="mb-4 line-clamp-2 min-h-10 text-sm leading-5 text-slate-500">{subject.description}</p>}
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-500">Завдань <strong className="ml-1 text-slate-800">{subject.task_count}</strong></span>
                <Link to={`/subjects/${subject.id}`} className="font-medium text-blue-900 hover:underline">Деталі</Link>
              </div>
              <div className="mt-4">
                <div className="mb-1.5 flex justify-between text-xs"><span className="text-slate-500">Виконано {subject.completed_task_count} із {subject.active_task_count} активних</span><span className="font-semibold text-slate-700">{subject.progress_percent}%</span></div>
                <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full transition-all" style={{ width: `${subject.progress_percent}%`, backgroundColor: subject.color }} /></div>
              </div>
            </article>
          ))}
        </div>
      )}

      {(creating || editing) && <Modal title={editing ? 'Редагувати предмет' : 'Новий предмет'} onClose={() => { setCreating(false); setEditing(null) }}>
        <SubjectForm key={editing?.id ?? 'new-subject'} initial={editing ? { name: editing.name, teacher: editing.teacher, description: editing.description, color: editing.color } : undefined} busy={saveSubject.isPending} onSubmit={save} />
      </Modal>}
    </section>
  )
}

function LoadingGrid() {
  return <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-label="Завантаження предметів">{Array.from({ length: 3 }, (_, index) => <div key={index} className="h-56 animate-pulse rounded-2xl border border-slate-200 bg-white p-5"><div className="h-10 w-2/3 rounded-lg bg-slate-100" /><div className="mt-6 h-4 rounded bg-slate-100" /><div className="mt-3 h-3 w-1/2 rounded bg-slate-100" /></div>)}</div>
}
