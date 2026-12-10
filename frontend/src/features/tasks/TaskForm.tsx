import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import type { Subject } from '../subjects/subjectApi'
import type { Task } from './taskApi'
import { fromDateTimeLocal, toDateTimeLocal } from './dateTime'
import { FieldError } from '../subjects/SubjectForm'
import { taskSchema, type TaskFormValues } from './taskSchema'

export type TaskFormSubmission = Omit<TaskFormValues, 'deadline'> & { deadline: string | null }

const inputClass = 'mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-800 outline-none transition focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10'
const statusNames = { new: 'Нове', in_progress: 'У процесі', completed: 'Виконане', archived: 'Архівоване' }

export function TaskForm({ task, subjects, timeZone, busy, onSubmit }: {
  task?: Task
  subjects: Subject[]
  timeZone: string
  busy: boolean
  onSubmit: (values: TaskFormSubmission) => Promise<void>
}) {
  const { register, handleSubmit, formState: { errors } } = useForm<TaskFormValues>({
    resolver: zodResolver(taskSchema),
    defaultValues: task ? {
      subject: task.subject,
      title: task.title,
      description: task.description,
      estimated_remaining_minutes: task.estimated_remaining_minutes,
      priority: task.priority,
      deadline: toDateTimeLocal(task.deadline, timeZone),
      status: task.status,
    } : {
      subject: subjects.length === 1 ? subjects[0].id : Number.NaN,
      title: '',
      description: '',
      estimated_remaining_minutes: 60,
      priority: 3,
      deadline: '',
      status: 'new',
    },
  })

  async function submit(values: TaskFormValues) {
    let deadline: string | null = null
    try {
      deadline = fromDateTimeLocal(values.deadline, timeZone)
    } catch {
      throw new Error('Не вдалося перетворити дедлайн у часовому поясі профілю.')
    }
    await onSubmit({ ...values, deadline })
  }

  return (
    <form className="space-y-4" onSubmit={handleSubmit(submit)} noValidate>
      <label className="block text-sm font-medium text-slate-700">Предмет
        <select {...register('subject', { valueAsNumber: true })} className={inputClass}>
          <option value="">Оберіть предмет</option>
          {subjects.map((subject) => <option key={subject.id} value={subject.id}>{subject.name}</option>)}
        </select>
        <FieldError>{errors.subject?.message}</FieldError>
      </label>
      <label className="block text-sm font-medium text-slate-700">Назва завдання
        <input {...register('title')} autoFocus maxLength={240} className={inputClass} placeholder="Наприклад, розв’язати вправи 1–10" />
        <FieldError>{errors.title?.message}</FieldError>
      </label>
      <label className="block text-sm font-medium text-slate-700">Опис
        <textarea {...register('description')} maxLength={10000} rows={3} className={`${inputClass} resize-y`} placeholder="Деталі завдання" />
        <FieldError>{errors.description?.message}</FieldError>
      </label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-sm font-medium text-slate-700">Залишилось, хв
          <input {...register('estimated_remaining_minutes', { valueAsNumber: true })} type="number" min="30" step="30" className={inputClass} />
          <FieldError>{errors.estimated_remaining_minutes?.message}</FieldError>
        </label>
        <label className="block text-sm font-medium text-slate-700">Пріоритет
          <select {...register('priority', { valueAsNumber: true })} className={inputClass}>
            <option value={1}>1 — найнижчий</option><option value={2}>2 — низький</option><option value={3}>3 — звичайний</option><option value={4}>4 — високий</option><option value={5}>5 — найвищий</option>
          </select>
          <FieldError>{errors.priority?.message}</FieldError>
        </label>
        <label className="block text-sm font-medium text-slate-700">Дедлайн (часовий пояс профілю)
          <input {...register('deadline')} type="datetime-local" className={inputClass} />
          <FieldError>{errors.deadline?.message}</FieldError>
        </label>
        <label className="block text-sm font-medium text-slate-700">Статус
          <select {...register('status')} className={inputClass}>
            {Object.entries(statusNames).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
          <FieldError>{errors.status?.message}</FieldError>
        </label>
      </div>
      <div className="flex justify-end border-t border-slate-100 pt-4">
        <button type="submit" disabled={busy || subjects.length === 0} className="rounded-xl bg-blue-950 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-900 disabled:cursor-not-allowed disabled:opacity-60">
          {busy ? 'Зберігаємо…' : 'Зберегти завдання'}
        </button>
      </div>
      {subjects.length === 0 && <p className="text-xs text-amber-700">Спочатку додайте навчальний предмет.</p>}
    </form>
  )
}
