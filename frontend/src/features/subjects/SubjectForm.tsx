import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { subjectSchema, type SubjectFormValues } from './subjectSchema'

const inputClass = 'mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-800 outline-none transition focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10'

export function SubjectForm({ initial, busy, onSubmit }: { initial?: SubjectFormValues; busy: boolean; onSubmit: (values: SubjectFormValues) => Promise<void> }) {
  const { register, handleSubmit, formState: { errors } } = useForm<SubjectFormValues>({
    resolver: zodResolver(subjectSchema),
    defaultValues: initial ?? { name: '', teacher: '', description: '', color: '#3659A2' },
  })

  return (
    <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
      <label className="block text-sm font-medium text-slate-700">Назва предмета
        <input {...register('name')} autoFocus maxLength={160} className={inputClass} placeholder="Наприклад, Математичний аналіз" />
        {errors.name && <FieldError>{errors.name.message}</FieldError>}
      </label>
      <label className="block text-sm font-medium text-slate-700">Викладач
        <input {...register('teacher')} maxLength={160} className={inputClass} placeholder="Ім’я викладача (необов’язково)" />
        {errors.teacher && <FieldError>{errors.teacher.message}</FieldError>}
      </label>
      <label className="block text-sm font-medium text-slate-700">Опис
        <textarea {...register('description')} maxLength={5000} rows={3} className={`${inputClass} resize-y`} placeholder="Короткий опис предмета" />
        {errors.description && <FieldError>{errors.description.message}</FieldError>}
      </label>
      <label className="flex items-center gap-3 text-sm font-medium text-slate-700">Колір предмета
        <input {...register('color')} type="color" className="size-10 cursor-pointer rounded-lg border border-slate-200 bg-white p-1" />
      </label>
      {errors.color && <FieldError>{errors.color.message}</FieldError>}
      <div className="flex justify-end border-t border-slate-100 pt-4">
        <button type="submit" disabled={busy} className="rounded-xl bg-blue-950 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-900 disabled:cursor-wait disabled:opacity-60">
          {busy ? 'Зберігаємо…' : 'Зберегти предмет'}
        </button>
      </div>
    </form>
  )
}

export function FieldError({ children }: { children?: string }) {
  return children ? <span className="mt-1 block text-xs font-medium text-rose-700">{children}</span> : null
}
