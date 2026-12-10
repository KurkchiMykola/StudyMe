import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { CalendarClock, CalendarDays, Check, Clock3, LoaderCircle, Pencil, Plus, Trash2 } from 'lucide-react'
import { Modal } from '../../components/ui/Modal'
import { useToast } from '../../components/ui/useToast'
import { getApiErrorMessage } from '../auth/authErrors'
import { useAuth } from '../auth/useAuth'
import {
  useAvailabilityExceptions,
  useAvailabilityRules,
  useDeleteAvailabilityException,
  useDeleteAvailabilityRule,
  useSaveAvailabilityException,
  useSaveAvailabilityRule,
} from './availabilityQueries'
import { exceptionSchema, timeRangeSchema, type ExceptionFormValues, type TimeRangeValues } from './availabilitySchema'
import type { AvailabilityException, AvailabilityRule, AvailabilityRuleInput } from './availabilityApi'

const weekdayNames = ['Понеділок', 'Вівторок', 'Середа', 'Четвер', 'П’ятниця', 'Субота', 'Неділя']
const inputClass = 'mt-1.5 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 outline-none focus:border-blue-800 focus:ring-4 focus:ring-blue-900/10'

export function AvailabilityScheduleSettings() {
  const { user } = useAuth()
  const showToast = useToast()
  const timezone = user?.profile.timezone ?? 'Europe/Kyiv'
  const [now] = useState(() => new Date())
  const startDate = getDateInTimezone(now, timezone)
  const endDate = addDays(startDate, 90)
  const rulesQuery = useAvailabilityRules()
  const exceptionsQuery = useAvailabilityExceptions(startDate, endDate)
  const saveRule = useSaveAvailabilityRule()
  const deleteRule = useDeleteAvailabilityRule()
  const saveException = useSaveAvailabilityException()
  const deleteException = useDeleteAvailabilityException()
  const [ruleEditor, setRuleEditor] = useState<{ weekday: number; rule?: AvailabilityRule } | null>(null)
  const [exceptionEditor, setExceptionEditor] = useState<AvailabilityException | 'new' | null>(null)

  const rules = rulesQuery.data ?? []
  const exceptions = exceptionsQuery.data ?? []
  const weeklyMinutes = rules.filter((rule) => rule.is_active).reduce(
    (total, rule) => total + Math.max(0, timeInMinutes(rule.end_time) - timeInMinutes(rule.start_time)),
    0,
  )

  async function submitRule(values: TimeRangeValues) {
    if (!ruleEditor) return
    const input: AvailabilityRuleInput = {
      weekday: ruleEditor.weekday,
      start_time: values.start_time,
      end_time: values.end_time,
      is_active: true,
    }
    try {
      await saveRule.mutateAsync({ id: ruleEditor.rule?.id, input })
      setRuleEditor(null)
      showToast(ruleEditor.rule ? 'Часовий проміжок оновлено.' : 'Часовий проміжок додано.')
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося зберегти часовий проміжок.'), 'error')
    }
  }

  async function toggleDay(weekday: number) {
    const dayRules = rules.filter((rule) => rule.weekday === weekday)
    const active = dayRules.some((rule) => rule.is_active)
    const toUpdate = dayRules.filter((rule) => rule.is_active === active)
    if (!toUpdate.length) {
      showToast('Додайте часовий проміжок, щоб увімкнути цей день.', 'info')
      return
    }
    try {
      for (const rule of toUpdate) {
        await saveRule.mutateAsync({
          id: rule.id,
          input: { weekday, start_time: rule.start_time, end_time: rule.end_time, is_active: !active },
        })
      }
      showToast(active ? `${weekdayNames[weekday]} позначено вихідним.` : `Графік на ${weekdayNames[weekday].toLowerCase()} відновлено.`)
    } catch (error) {
      await rulesQuery.refetch()
      showToast(getApiErrorMessage(error, 'Не вдалося оновити день. Перевірте графік і спробуйте ще раз.'), 'error')
    }
  }

  async function removeRule(rule: AvailabilityRule) {
    if (!window.confirm(`Видалити проміжок ${rule.start_time.slice(0, 5)}–${rule.end_time.slice(0, 5)}?`)) return
    try {
      await deleteRule.mutateAsync(rule.id)
      showToast('Часовий проміжок видалено.')
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося видалити часовий проміжок.'), 'error')
    }
  }

  async function submitException(values: ExceptionFormValues) {
    const input = {
      ...values,
      start_time: values.is_all_day ? '00:00' : values.start_time,
      end_time: values.is_all_day ? '00:00' : values.end_time,
    }
    const id = typeof exceptionEditor === 'object' && exceptionEditor !== null ? exceptionEditor.id : undefined
    try {
      await saveException.mutateAsync({ id, input })
      setExceptionEditor(null)
      showToast(id ? 'Виняток оновлено.' : 'Виняток додано.')
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося зберегти виняток.'), 'error')
    }
  }

  async function removeException(exception: AvailabilityException) {
    if (!window.confirm(`Видалити виняток на ${formatDate(exception.date)}?`)) return
    try {
      await deleteException.mutateAsync(exception.id)
      showToast('Виняток видалено.')
    } catch (error) {
      showToast(getApiErrorMessage(error, 'Не вдалося видалити виняток.'), 'error')
    }
  }

  return (
    <section className="mt-8 space-y-5" aria-labelledby="availability-title">
      <div>
        <p className="mb-2 text-sm font-semibold text-blue-700">Налаштування</p>
        <h2 id="availability-title" className="text-2xl font-bold tracking-tight text-slate-900">Мій навчальний графік</h2>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
          Вкажіть звичайні години для кожного дня. Спеціальна доступність на конкретну дату замінює цей графік, а блокування прибирає час із доступних проміжків.
          <span className="mt-1 block text-xs text-slate-400">Часовий пояс: {timezone}</span>
        </p>
      </div>

      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-blue-100 bg-blue-50/70 p-5 sm:flex-row sm:items-center">
        <div className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-xl bg-white text-blue-950 shadow-sm"><Clock3 size={20} /></span>
          <div>
            <p className="text-sm font-semibold text-slate-800">Звичайна доступність на тиждень</p>
            <p className="text-xs text-slate-500">За активними регулярними проміжками</p>
          </div>
        </div>
        <p className="text-2xl font-bold tracking-tight text-blue-950">{formatMinutes(weeklyMinutes)}</p>
      </div>

      {rulesQuery.isLoading ? (
        <LoadingPanel label="Завантажуємо тижневий графік…" />
      ) : rulesQuery.isError ? (
        <ErrorPanel message={getApiErrorMessage(rulesQuery.error, 'Не вдалося завантажити графік.')} onRetry={() => void rulesQuery.refetch()} />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {weekdayNames.map((dayName, weekday) => {
            const dayRules = rules.filter((rule) => rule.weekday === weekday)
            const activeRules = dayRules.filter((rule) => rule.is_active)
            const isOff = activeRules.length === 0
            return (
              <article key={weekday} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className={`grid size-9 place-items-center rounded-xl ${isOff ? 'bg-slate-100 text-slate-500' : 'bg-blue-50 text-blue-900'}`}>
                      {isOff ? <CalendarDays size={17} /> : <Check size={17} />}
                    </span>
                    <div>
                      <h3 className="font-semibold text-slate-900">{dayName}</h3>
                      <p className="text-xs text-slate-500">{isOff ? 'Вихідний' : `${activeRules.length} ${pluralize(activeRules.length, 'проміжок', 'проміжки', 'проміжків')}`}</p>
                    </div>
                  </div>
                  {dayRules.length > 0 && (
                    <button type="button" onClick={() => void toggleDay(weekday)} disabled={saveRule.isPending} className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100 disabled:opacity-50">
                      {isOff ? 'Увімкнути день' : 'Зробити вихідним'}
                    </button>
                  )}
                </div>

                {dayRules.length > 0 ? (
                  <ul className="space-y-2">
                    {dayRules.map((rule) => (
                      <li key={rule.id} className={`flex items-center justify-between gap-2 rounded-xl border px-3 py-2 ${rule.is_active ? 'border-slate-100 bg-slate-50' : 'border-dashed border-slate-200 bg-white text-slate-400'}`}>
                        <span className={`text-sm font-medium ${rule.is_active ? 'text-slate-700' : 'text-slate-400 line-through'}`}>
                          {rule.start_time.slice(0, 5)}–{rule.end_time.slice(0, 5)}{!rule.is_active && <span className="ml-2 text-xs no-underline">вимкнено</span>}
                        </span>
                        <div className="flex items-center gap-1">
                          <button type="button" aria-label="Редагувати проміжок" onClick={() => setRuleEditor({ weekday, rule })} className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-white hover:text-blue-900"><Pencil size={15} /></button>
                          <button type="button" aria-label="Видалити проміжок" onClick={() => void removeRule(rule)} className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-rose-50 hover:text-rose-700"><Trash2 size={15} /></button>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="rounded-xl bg-slate-50 px-3 py-2.5 text-sm text-slate-500">Проміжків немає — день вихідний.</p>
                )}
                <button type="button" onClick={() => setRuleEditor({ weekday })} className="mt-3 inline-flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm font-semibold text-blue-900 hover:bg-blue-50">
                  <Plus size={16} /> Додати час
                </button>
              </article>
            )
          })}
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6" aria-labelledby="exceptions-title">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h3 id="exceptions-title" className="flex items-center gap-2 font-semibold text-slate-900"><CalendarClock size={18} className="text-blue-900" /> Винятки на конкретні дати</h3>
            <p className="mt-1 text-sm text-slate-500">Показано винятки на найближчі 90 днів. Додавання часу доповнює графік, блокування віднімає його.</p>
          </div>
          <button type="button" onClick={() => setExceptionEditor('new')} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900"><Plus size={16} /> Додати виняток</button>
        </div>

        {exceptionsQuery.isLoading ? (
          <div className="mt-5"><LoadingPanel label="Завантажуємо винятки…" /></div>
        ) : exceptionsQuery.isError ? (
          <div className="mt-5"><ErrorPanel message={getApiErrorMessage(exceptionsQuery.error, 'Не вдалося завантажити винятки.')} onRetry={() => void exceptionsQuery.refetch()} /></div>
        ) : exceptions.length === 0 ? (
          <p className="mt-5 rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-500">На вибрані дати винятків немає. Використовується стандартний тижневий графік.</p>
        ) : (
          <ul className="mt-5 divide-y divide-slate-100">
            {exceptions.map((exception) => (
              <li key={exception.id} className="flex flex-col justify-between gap-3 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center">
                <div>
                  <p className="font-medium text-slate-800">{formatDate(exception.date)} <span className="font-normal text-slate-500">· {exception.is_all_day ? 'увесь день' : `${exception.start_time.slice(0, 5)}–${exception.end_time.slice(0, 5)}`}</span></p>
                  <p className="mt-0.5 text-xs text-slate-500">{exceptionTypeLabel(exception.type)}{exception.description ? ` · ${exception.description}` : ''}</p>
                </div>
                <div className="flex gap-2">
                  <button type="button" onClick={() => setExceptionEditor(exception)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"><Pencil size={13} /> Редагувати</button>
                  <button type="button" onClick={() => void removeException(exception)} className="inline-flex items-center gap-1.5 rounded-lg border border-rose-100 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"><Trash2 size={13} /> Видалити</button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {ruleEditor && (
        <RuleEditorModal
          key={ruleEditor.rule?.id ?? `new-${ruleEditor.weekday}`}
          dayName={weekdayNames[ruleEditor.weekday]}
          initial={ruleEditor.rule ? { start_time: ruleEditor.rule.start_time.slice(0, 5), end_time: ruleEditor.rule.end_time.slice(0, 5) } : undefined}
          busy={saveRule.isPending}
          onClose={() => setRuleEditor(null)}
          onSubmit={submitRule}
        />
      )}
      {exceptionEditor && (
        <ExceptionEditorModal
          key={typeof exceptionEditor === 'object' ? exceptionEditor.id : 'new'}
          isEditing={typeof exceptionEditor === 'object'}
          initial={typeof exceptionEditor === 'object' ? {
            date: exceptionEditor.date,
            type: exceptionEditor.type,
            start_time: exceptionEditor.start_time.slice(0, 5),
            end_time: exceptionEditor.end_time.slice(0, 5),
            description: exceptionEditor.description,
            is_all_day: exceptionEditor.is_all_day,
          } : { date: startDate, type: 'replace', start_time: '09:00', end_time: '12:00', description: '', is_all_day: false }}
          busy={saveException.isPending}
          onClose={() => setExceptionEditor(null)}
          onSubmit={submitException}
        />
      )}
    </section>
  )
}

function RuleEditorModal({ dayName, initial, busy, onClose, onSubmit }: {
  dayName: string
  initial?: TimeRangeValues
  busy: boolean
  onClose: () => void
  onSubmit: (values: TimeRangeValues) => Promise<void>
}) {
  const { register, handleSubmit, formState: { errors } } = useForm<TimeRangeValues>({
    resolver: zodResolver(timeRangeSchema),
    defaultValues: initial ?? { start_time: '09:00', end_time: '12:00' },
  })
  return (
    <Modal title={`${initial ? 'Редагувати' : 'Додати'} час · ${dayName}`} onClose={onClose}>
      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
        <p className="text-sm text-slate-500">Проміжки одного дня не можуть перетинатися. Час задається в часовому поясі профілю.</p>
        <div className="grid grid-cols-2 gap-3">
          <label className="text-sm font-medium text-slate-700">Початок<input type="time" step="60" {...register('start_time')} className={inputClass} />{errors.start_time && <FieldError>{errors.start_time.message}</FieldError>}</label>
          <label className="text-sm font-medium text-slate-700">Завершення<input type="time" step="60" {...register('end_time')} className={inputClass} />{errors.end_time && <FieldError>{errors.end_time.message}</FieldError>}</label>
        </div>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <button type="button" onClick={onClose} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Скасувати</button>
          <button type="submit" disabled={busy} className="inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60">{busy && <LoaderCircle size={15} className="animate-spin" />}{busy ? 'Зберігаємо…' : 'Зберегти'}</button>
        </div>
      </form>
    </Modal>
  )
}

function ExceptionEditorModal({ initial, isEditing, busy, onClose, onSubmit }: {
  initial: ExceptionFormValues
  isEditing: boolean
  busy: boolean
  onClose: () => void
  onSubmit: (values: ExceptionFormValues) => Promise<void>
}) {
  const { register, handleSubmit, watch, setValue, formState: { errors } } = useForm<ExceptionFormValues>({
    resolver: zodResolver(exceptionSchema),
    defaultValues: initial,
  })
  const isAllDay = watch('is_all_day')
  const type = watch('type')
  const typeField = register('type')
  return (
    <Modal title={isEditing ? 'Редагувати виняток' : 'Новий виняток'} onClose={onClose} size="max-w-2xl">
      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm font-medium text-slate-700">Дата<input type="date" {...register('date')} className={inputClass} />{errors.date && <FieldError>{errors.date.message}</FieldError>}</label>
          <label className="text-sm font-medium text-slate-700">Що змінити<select {...typeField} onChange={(event) => { void typeField.onChange(event); if (event.target.value !== 'block' && isAllDay) { setValue('is_all_day', false, { shouldValidate: true }); setValue('start_time', '09:00'); setValue('end_time', '17:00') } }} className={inputClass}><option value="replace">Замінити графік на цю дату</option><option value="add">Додати доступний час</option><option value="block">Заблокувати час</option></select>{errors.type && <FieldError>{errors.type.message}</FieldError>}</label>
        </div>
        {type === 'block' && (
          <label className="flex items-start gap-3 rounded-xl bg-slate-50 p-3.5 text-sm text-slate-700">
            <input type="checkbox" checked={isAllDay} onChange={(event) => setValue('is_all_day', event.target.checked, { shouldValidate: true })} className="mt-0.5 size-4 rounded border-slate-300 text-blue-950 focus:ring-blue-900" />
            <span><span className="block font-semibold">Повністю недоступний день</span><span className="mt-0.5 block text-xs text-slate-500">Прибирає весь тижневий графік і доступні проміжки на цю дату.</span></span>
          </label>
        )}
        {!isAllDay && (
          <div className="grid grid-cols-2 gap-3">
            <label className="text-sm font-medium text-slate-700">Початок<input type="time" step="60" {...register('start_time')} className={inputClass} />{errors.start_time && <FieldError>{errors.start_time.message}</FieldError>}</label>
            <label className="text-sm font-medium text-slate-700">Завершення<input type="time" step="60" {...register('end_time')} className={inputClass} />{errors.end_time && <FieldError>{errors.end_time.message}</FieldError>}</label>
          </div>
        )}
        <label className="block text-sm font-medium text-slate-700">Опис (необов’язково)<input maxLength={240} {...register('description')} className={inputClass} placeholder="Наприклад, перенесення занять" />{errors.description && <FieldError>{errors.description.message}</FieldError>}</label>
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <button type="button" onClick={onClose} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Скасувати</button>
          <button type="submit" disabled={busy} className="inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60">{busy && <LoaderCircle size={15} className="animate-spin" />}{busy ? 'Зберігаємо…' : 'Зберегти виняток'}</button>
        </div>
      </form>
    </Modal>
  )
}

function LoadingPanel({ label }: { label: string }) {
  return <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-500"><LoaderCircle size={17} className="animate-spin" />{label}</div>
}

function ErrorPanel({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-rose-100 bg-rose-50 p-4 text-sm text-rose-800 sm:flex-row sm:items-center"><p role="alert">{message}</p><button type="button" onClick={onRetry} className="rounded-lg border border-rose-200 bg-white px-3 py-1.5 text-xs font-semibold">Спробувати ще</button></div>
}

function FieldError({ children }: { children?: string }) {
  return children ? <span className="mt-1 block text-xs font-medium text-rose-700">{children}</span> : null
}

function timeInMinutes(value: string) {
  const [hours, minutes] = value.split(':').map(Number)
  return hours * 60 + minutes
}

function formatMinutes(minutes: number) {
  const hours = Math.floor(minutes / 60)
  const remainder = minutes % 60
  if (!hours) return `${remainder} хв`
  return remainder ? `${hours} год ${remainder} хв` : `${hours} год`
}

function pluralize(count: number, one: string, few: string, many: string) {
  const mod100 = count % 100
  const mod10 = count % 10
  if (mod100 >= 11 && mod100 <= 14) return many
  if (mod10 === 1) return one
  if (mod10 >= 2 && mod10 <= 4) return few
  return many
}

function exceptionTypeLabel(type: AvailabilityException['type']) {
  if (type === 'replace') return 'Замінює тижневий графік'
  if (type === 'add') return 'Додатковий доступний час'
  return 'Недоступний час'
}

function getDateInTimezone(now: Date, timezone: string) {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now)
  const part = (type: Intl.DateTimeFormatPartTypes) => parts.find((item) => item.type === type)?.value ?? ''
  return `${part('year')}-${part('month')}-${part('day')}`
}

function addDays(date: string, days: number) {
  const value = new Date(`${date}T00:00:00Z`)
  value.setUTCDate(value.getUTCDate() + days)
  return value.toISOString().slice(0, 10)
}

function formatDate(value: string) {
  const [year, month, day] = value.split('-').map(Number)
  return new Intl.DateTimeFormat('uk-UA', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(Date.UTC(year, month - 1, day)))
}
