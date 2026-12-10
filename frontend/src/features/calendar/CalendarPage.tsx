import { DateTime } from 'luxon'
import axios from 'axios'
import { CalendarClock, CalendarPlus, Check, LoaderCircle, Pencil, RotateCcw, XCircle } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import FullCalendar from '@fullcalendar/react'
import dayGridPlugin from '@fullcalendar/daygrid'
import interactionPlugin from '@fullcalendar/interaction'
import luxonPlugin from '@fullcalendar/luxon3'
import timeGridPlugin from '@fullcalendar/timegrid'
import ukLocale from '@fullcalendar/core/locales/uk'
import type { DateSelectArg, EventChangeArg, EventClickArg, EventContentArg } from '@fullcalendar/core'
import { Link } from 'react-router-dom'
import { Modal } from '../../components/ui/Modal'
import { useToast } from '../../components/ui/useToast'
import { useAuth } from '../auth/useAuth'
import { fromDateTimeLocal, toDateTimeLocal } from '../tasks/dateTime'
import type { Task } from '../tasks/taskApi'
import {
  useCalendarEvents,
  useCalendarTasks,
  useCancelStudySession,
  useCompleteStudySession,
  useCreateStudySession,
  useUpdateStudySession,
} from './calendarQueries'
import type { CalendarEvent, StudySessionInput } from './calendarApi'

interface CalendarRange {
  start: string
  end: string
}

interface SessionDraftRange {
  start: string
  end: string
}

const calendarPlugins = [dayGridPlugin, timeGridPlugin, interactionPlugin, luxonPlugin]
const emptyTasks: Task[] = []
const emptyEvents: CalendarEvent[] = []

function isoUtc(value: DateTime) {
  return value.toUTC().toISO({ suppressMilliseconds: true }) ?? new Date().toISOString()
}

function initialWeekRange(timeZone: string): CalendarRange {
  const monday = DateTime.now().setZone(timeZone).startOf('week')
  return { start: isoUtc(monday), end: isoUtc(monday.plus({ days: 7 })) }
}

function getApiErrorMessage(error: unknown) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data
    if (typeof data === 'object' && data !== null) {
      const record = data as Record<string, unknown>
      if (typeof record.detail === 'string') return record.detail
      for (const [field, value] of Object.entries(record)) {
        const first = Array.isArray(value) ? value[0] : value
        if (typeof first === 'string') return `${field}: ${first}`
      }
    }
    return 'Не вдалося зберегти зміни. Перевірте дані та спробуйте ще раз.'
  }
  if (typeof error === 'object' && error !== null && 'response' in error) {
    const response = (error as { response?: { data?: unknown } }).response
    const data = response?.data
    if (typeof data === 'object' && data !== null) {
      const record = data as Record<string, unknown>
      if (typeof record.detail === 'string') return record.detail
      for (const [field, value] of Object.entries(record)) {
        const first = Array.isArray(value) ? value[0] : value
        if (typeof first === 'string') return `${field}: ${first}`
      }
    }
  }
  return error instanceof Error ? error.message : 'Не вдалося виконати операцію.'
}

function formatSessionDate(value: string, timeZone: string) {
  return DateTime.fromISO(value).setZone(timeZone).setLocale('uk').toFormat('cccc, d LLLL · HH:mm')
}

export function CalendarPage() {
  const { user } = useAuth()
  const toast = useToast()
  const timeZone = user?.profile.timezone || 'Europe/Kyiv'
  const [isMobileViewport, setIsMobileViewport] = useState(() => window.matchMedia('(max-width: 640px)').matches)
  const lastMobileViewport = useRef(isMobileViewport)
  const userId = user?.id ?? 0
  const [range, setRange] = useState(() => initialWeekRange(timeZone))
  const [draftRange, setDraftRange] = useState<SessionDraftRange | null>(null)
  const [selectedEvent, setSelectedEvent] = useState<CalendarEvent | null>(null)
  const [editing, setEditing] = useState(false)
  const [completionMinutes, setCompletionMinutes] = useState(60)
  const eventQuery = useCalendarEvents(userId, range.start, range.end)
  const taskQuery = useCalendarTasks(userId)
  const createMutation = useCreateStudySession()
  const updateMutation = useUpdateStudySession()
  const completeMutation = useCompleteStudySession()
  const cancelMutation = useCancelStudySession()
  const tasks = taskQuery.data ?? emptyTasks
  const events = eventQuery.data ?? emptyEvents
  const busy = createMutation.isPending || updateMutation.isPending

  const scheduledMinutes = events.reduce((total, event) => total + event.extendedProps.duration_minutes, 0)

  async function saveSession(input: StudySessionInput) {
    if (selectedEvent) {
      await updateMutation.mutateAsync({ id: selectedEvent.extendedProps.session_id, input })
      toast('Зміни сесії збережено.')
      setSelectedEvent(null)
      setEditing(false)
      return
    }
    await createMutation.mutateAsync(input)
    toast('Навчальну сесію додано до календаря.')
    setDraftRange(null)
  }

  async function moveSession(info: EventChangeArg) {
    const sessionId = Number(info.event.extendedProps.session_id)
    if (!info.event.start || !info.event.end || !Number.isInteger(sessionId)) {
      info.revert()
      toast('Не вдалося визначити новий час сесії.', 'error')
      return
    }
    try {
      await updateMutation.mutateAsync({
        id: sessionId,
        input: { start_at: info.event.start.toISOString(), end_at: info.event.end.toISOString() },
      })
      toast('Час сесії оновлено.')
    } catch (error) {
      info.revert()
      toast(getApiErrorMessage(error), 'error')
    }
  }

  function chooseCalendarSlot(info: DateSelectArg) {
    if (info.allDay) {
      const start = DateTime.fromJSDate(info.start).setZone(timeZone).startOf('day').set({ hour: 9 })
      setDraftRange({ start: isoUtc(start), end: isoUtc(start.plus({ minutes: 60 })) })
    } else {
      setDraftRange({ start: info.start.toISOString(), end: info.end.toISOString() })
    }
    setSelectedEvent(null)
    setEditing(false)
  }

  function openEvent(info: EventClickArg) {
    const event = info.event
    setSelectedEvent({
      id: event.id,
      title: event.title,
      start: event.startStr,
      end: event.endStr,
      backgroundColor: event.backgroundColor || '#3659a2',
      borderColor: event.borderColor || '#3659a2',
      textColor: event.textColor || '#ffffff',
      extendedProps: event.extendedProps as CalendarEvent['extendedProps'],
    })
    setCompletionMinutes(event.extendedProps.duration_minutes || 60)
    setEditing(false)
  }

  function openCreateForm() {
    const now = DateTime.now().setZone(timeZone)
    const nextMinute = now.minute < 30 ? 30 : 0
    const start = now.set({ minute: nextMinute, second: 0, millisecond: 0 }).plus({ hours: nextMinute === 0 ? 1 : 0 })
    setDraftRange({ start: isoUtc(start), end: isoUtc(start.plus({ minutes: 60 })) })
    setSelectedEvent(null)
    setEditing(false)
  }

  async function completeSelected() {
    if (!selectedEvent) return
    try {
      await completeMutation.mutateAsync({ id: selectedEvent.extendedProps.session_id, minutes: completionMinutes })
      toast('Сесію позначено виконаною.')
      setSelectedEvent(null)
    } catch (error) {
      toast(getApiErrorMessage(error), 'error')
    }
  }

  async function cancelSelected() {
    if (!selectedEvent || !window.confirm('Скасувати цю навчальну сесію?')) return
    try {
      await cancelMutation.mutateAsync(selectedEvent.extendedProps.session_id)
      toast('Сесію скасовано. Її запис збережено в історії.')
      setSelectedEvent(null)
    } catch (error) {
      toast(getApiErrorMessage(error), 'error')
    }
  }

  const queryError = eventQuery.error || taskQuery.error

  return (
    <div className="space-y-6">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex items-center gap-2 text-sm font-semibold text-blue-900">
            <CalendarClock size={17} /> Навчальний простір
          </div>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">Календар</h1>
          <p className="mt-2 text-sm text-slate-500">Плануйте навчання, пересувайте сесії та фіксуйте фактичний час.</p>
        </div>
        <button
          type="button"
          onClick={openCreateForm}
          disabled={!tasks.length || taskQuery.isLoading}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-900 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <CalendarPlus size={17} /> Нова сесія
        </button>
      </header>

      <section className="grid gap-3 sm:grid-cols-3">
        <SummaryCard label="Сесій у періоді" value={String(events.length)} />
        <SummaryCard label="Заплановано" value={`${Math.floor(scheduledMinutes / 60)} год ${scheduledMinutes % 60} хв`} />
        <SummaryCard label="Часовий пояс" value={timeZone} />
      </section>

      {queryError && (
        <div role="alert" className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 sm:flex-row sm:items-center sm:justify-between">
          <span>{getApiErrorMessage(queryError)}</span>
          <button type="button" onClick={() => { void eventQuery.refetch(); void taskQuery.refetch() }} className="font-semibold underline">Повторити</button>
        </div>
      )}
      {taskQuery.data?.length === 0 && (
        <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-950">
          Щоб створювати навчальні сесії, спочатку додайте завдання у розділі <Link className="font-semibold underline" to="/tasks">«Мої завдання»</Link>.
        </div>
      )}
      {!eventQuery.isLoading && !eventQuery.error && events.length === 0 && (
        <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
          <CalendarClock className="mt-0.5 shrink-0 text-blue-900" size={17} />
          <p>У вибраному періоді ще немає навчальних сесій. Натисніть вільний проміжок у календарі або «Нова сесія», щоб додати ручну.</p>
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:p-5">
        {eventQuery.isLoading && (
          <div className="mb-3 flex items-center gap-2 text-sm text-slate-500"><LoaderCircle className="animate-spin" size={16} /> Завантажуємо календар…</div>
        )}
        <FullCalendar
          key={timeZone}
          plugins={calendarPlugins}
          locale={ukLocale}
          timeZone={timeZone}
          initialView={isMobileViewport ? 'timeGridDay' : 'timeGridWeek'}
          initialDate={DateTime.now().setZone(timeZone).toISODate() ?? undefined}
          firstDay={1}
          weekends
          allDaySlot={false}
          nowIndicator
          editable
          selectable
          eventDurationEditable
          eventStartEditable
          eventOverlap={false}
          slotDuration="00:30:00"
          snapDuration="00:30:00"
          slotMinTime="06:00:00"
          slotMaxTime="24:00:00"
          scrollTime="08:00:00"
          height="auto"
          expandRows
          dayMaxEvents
          buttonText={{ today: 'Сьогодні', month: 'Місяць', week: 'Тиждень', day: 'День' }}
          headerToolbar={{ left: 'prev,next today', center: 'title', right: 'timeGridDay,timeGridWeek,dayGridMonth' }}
          datesSet={(info) => {
            const nextRange = { start: info.start.toISOString(), end: info.end.toISOString() }
            setRange((current) => current.start === nextRange.start && current.end === nextRange.end ? current : nextRange)
          }}
          windowResize={(info) => {
            const isMobile = window.matchMedia('(max-width: 640px)').matches
            if (isMobile === lastMobileViewport.current) return
            lastMobileViewport.current = isMobile
            setIsMobileViewport(isMobile)
            info.view.calendar.changeView(isMobile ? 'timeGridDay' : 'timeGridWeek')
          }}
          events={events}
          select={chooseCalendarSlot}
          eventClick={openEvent}
          eventChange={(info) => { void moveSession(info) }}
          eventClassNames={(info) => info.event.extendedProps.status === 'completed' ? ['study-event-completed'] : []}
          eventContent={renderEventContent}
          slotLabelFormat={{ hour: '2-digit', minute: '2-digit', hour12: false }}
          dayHeaderFormat={{ weekday: 'short', day: 'numeric', month: 'short' }}
        />
      </section>

      {draftRange && (
        <SessionFormModal
          tasks={tasks}
          timeZone={timeZone}
          maxSessionMinutes={user?.profile.max_session_minutes ?? 90}
          initialRange={draftRange}
          pending={busy}
          onClose={() => setDraftRange(null)}
          onSave={saveSession}
        />
      )}

      {selectedEvent && !editing && (
        <SessionDetailsModal
          event={selectedEvent}
          timeZone={timeZone}
          completionMinutes={completionMinutes}
          completing={completeMutation.isPending}
          cancelling={cancelMutation.isPending}
          onCompletionMinutesChange={setCompletionMinutes}
          onEdit={() => setEditing(true)}
          onComplete={() => { void completeSelected() }}
          onCancel={() => { void cancelSelected() }}
          onClose={() => setSelectedEvent(null)}
        />
      )}

      {selectedEvent && editing && (
        <SessionFormModal
          tasks={tasks}
          timeZone={timeZone}
          maxSessionMinutes={user?.profile.max_session_minutes ?? 90}
          initialRange={{ start: selectedEvent.start, end: selectedEvent.end }}
          event={selectedEvent}
          pending={busy}
          onClose={() => setEditing(false)}
          onSave={saveSession}
        />
      )}
    </div>
  )
}

function SummaryCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-1 truncate text-base font-semibold text-slate-900">{value}</p>
    </div>
  )
}

function renderEventContent(info: EventContentArg) {
  const subject = String(info.event.extendedProps.subject_name ?? '')
  return (
    <div className="min-w-0 px-1 py-0.5 leading-tight">
      <div className="text-[10px] font-semibold opacity-85">{info.timeText}</div>
      <div className="truncate text-xs font-bold">{info.event.title}</div>
      <div className="truncate text-[10px] opacity-85">{subject}</div>
    </div>
  )
}

function SessionFormModal({
  tasks,
  timeZone,
  maxSessionMinutes,
  initialRange,
  event,
  pending,
  onClose,
  onSave,
}: {
  tasks: Task[]
  timeZone: string
  maxSessionMinutes: number
  initialRange: SessionDraftRange
  event?: CalendarEvent
  pending: boolean
  onClose: () => void
  onSave: (input: StudySessionInput) => Promise<void>
}) {
  const toast = useToast()
  const [taskId, setTaskId] = useState(String(event?.extendedProps.task_id ?? tasks[0]?.id ?? ''))
  const [startValue, setStartValue] = useState(toDateTimeLocal(initialRange.start, timeZone))
  const [endValue, setEndValue] = useState(toDateTimeLocal(initialRange.end, timeZone))
  const [notes, setNotes] = useState(event?.extendedProps.notes ?? '')
  const [errorMessage, setErrorMessage] = useState('')
  const isPlanSession = event?.extendedProps.source === 'optimizer'

  const currentTaskId = taskId || String(tasks[0]?.id ?? '')

  async function submit(eventObject: FormEvent<HTMLFormElement>) {
    eventObject.preventDefault()
    setErrorMessage('')
    const startAt = fromDateTimeLocal(startValue, timeZone)
    const endAt = fromDateTimeLocal(endValue, timeZone)
    if (!startAt || !endAt) {
      setErrorMessage('Вкажіть початок і кінець сесії.')
      return
    }
    const duration = DateTime.fromISO(endAt).diff(DateTime.fromISO(startAt), 'minutes').minutes
    if (duration <= 0 || duration % 30 !== 0 || duration > maxSessionMinutes) {
      setErrorMessage(`Тривалість має бути кратною 30 хвилинам і не перевищувати ${maxSessionMinutes} хв.`)
      return
    }
    if (DateTime.fromISO(startAt) <= DateTime.now()) {
      setErrorMessage('Запланована сесія має починатися в майбутньому.')
      return
    }
    if (!isPlanSession && !taskId) {
      setErrorMessage('Оберіть завдання для сесії.')
      return
    }
    try {
      await onSave({
        ...(!isPlanSession ? { task: Number(taskId) } : {}),
        start_at: startAt,
        end_at: endAt,
        notes,
      })
    } catch (error) {
      const message = getApiErrorMessage(error)
      setErrorMessage(message)
      toast(message, 'error')
    }
  }

  return (
    <Modal title={event ? 'Редагувати сесію' : 'Нова навчальна сесія'} onClose={onClose}>
      <form className="space-y-4" onSubmit={(submitEvent) => { void submit(submitEvent) }}>
        {!isPlanSession && (
          <label className="block text-sm font-medium text-slate-700">
            Завдання
            <select value={currentTaskId} onChange={(change) => setTaskId(change.target.value)} required className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-700 focus:ring-2 focus:ring-blue-100">
              <option value="" disabled>Оберіть завдання</option>
              {tasks.map((task) => <option key={task.id} value={task.id}>{task.title} · {task.subject_name}</option>)}
            </select>
          </label>
        )}
        {isPlanSession && <p className="rounded-lg bg-blue-50 px-3 py-2 text-sm text-blue-900">Сесія належить активному навчальному плану. Завдання і план тут змінити не можна.</p>}
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm font-medium text-slate-700">
            Початок
            <input type="datetime-local" step={1800} value={startValue} onChange={(change) => setStartValue(change.target.value)} required className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-700 focus:ring-2 focus:ring-blue-100" />
          </label>
          <label className="block text-sm font-medium text-slate-700">
            Завершення
            <input type="datetime-local" step={1800} value={endValue} onChange={(change) => setEndValue(change.target.value)} required className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-700 focus:ring-2 focus:ring-blue-100" />
          </label>
        </div>
        <label className="block text-sm font-medium text-slate-700">
          Нотатки <span className="font-normal text-slate-400">(необов’язково)</span>
          <textarea value={notes} onChange={(change) => setNotes(change.target.value)} rows={3} maxLength={10000} className="mt-1.5 w-full resize-y rounded-xl border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-700 focus:ring-2 focus:ring-blue-100" />
        </label>
        {errorMessage && <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{errorMessage}</p>}
        <div className="flex justify-end gap-2 pt-1">
          <button type="button" onClick={onClose} className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Скасувати</button>
          <button type="submit" disabled={pending || (!event && !tasks.length)} className="inline-flex items-center gap-2 rounded-xl bg-blue-950 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-900 disabled:opacity-60">
            {pending && <LoaderCircle size={15} className="animate-spin" />}
            {event ? 'Зберегти зміни' : 'Додати сесію'}
          </button>
        </div>
      </form>
    </Modal>
  )
}

function SessionDetailsModal({
  event,
  timeZone,
  completionMinutes,
  completing,
  cancelling,
  onCompletionMinutesChange,
  onEdit,
  onComplete,
  onCancel,
  onClose,
}: {
  event: CalendarEvent
  timeZone: string
  completionMinutes: number
  completing: boolean
  cancelling: boolean
  onCompletionMinutesChange: (value: number) => void
  onEdit: () => void
  onComplete: () => void
  onCancel: () => void
  onClose: () => void
}) {
  const isActive = event.extendedProps.status === 'planned' || event.extendedProps.status === 'in_progress'
  const canComplete = isActive && DateTime.fromISO(event.start).toMillis() <= DateTime.now().toMillis()
  return (
    <Modal title="Навчальна сесія" onClose={onClose}>
      <div className="space-y-5">
        <div className="flex items-start gap-3">
          <span className="mt-1 size-3 shrink-0 rounded-full" style={{ backgroundColor: event.backgroundColor }} />
          <div>
            <h3 className="text-lg font-bold text-slate-950">{event.title}</h3>
            <p className="mt-0.5 text-sm text-slate-500">{event.extendedProps.subject_name}</p>
          </div>
        </div>
        <div className="space-y-2 rounded-xl bg-slate-50 p-4 text-sm">
          <p><span className="font-semibold text-slate-700">Початок:</span> <span className="text-slate-600">{formatSessionDate(event.start, timeZone)}</span></p>
          <p><span className="font-semibold text-slate-700">Завершення:</span> <span className="text-slate-600">{DateTime.fromISO(event.end).setZone(timeZone).setLocale('uk').toFormat('cccc, d LLLL · HH:mm')}</span></p>
          <p><span className="font-semibold text-slate-700">Тривалість:</span> <span className="text-slate-600">{event.extendedProps.duration_minutes} хв</span></p>
          <p><span className="font-semibold text-slate-700">Джерело:</span> <span className="text-slate-600">{event.extendedProps.source === 'manual' ? 'Створена вручну' : 'Активний навчальний план'}</span></p>
          <p><span className="font-semibold text-slate-700">Стан:</span> <span className="text-slate-600">{statusLabel(event.extendedProps.status)}</span></p>
          {event.extendedProps.actual_duration_minutes !== null && <p><span className="font-semibold text-slate-700">Фактично:</span> <span className="text-slate-600">{event.extendedProps.actual_duration_minutes} хв</span></p>}
          {event.extendedProps.notes && <p className="whitespace-pre-wrap pt-1 text-slate-600">{event.extendedProps.notes}</p>}
        </div>
        {isActive && (
          <div className="flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-end sm:justify-between">
            <label className="block text-sm font-medium text-slate-700">
              Фактичний час (хв)
              <input type="number" min={1} max={1440} step={1} value={completionMinutes} onChange={(change) => onCompletionMinutesChange(Number(change.target.value))} className="mt-1.5 w-36 rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </label>
            <button type="button" onClick={onComplete} disabled={!canComplete || completing || completionMinutes < 1} title={!canComplete ? 'Сесію можна завершити після її початку.' : undefined} className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50">
              {completing ? <LoaderCircle size={15} className="animate-spin" /> : <Check size={16} />} Виконано
            </button>
          </div>
        )}
        <div className="flex flex-wrap justify-between gap-2 border-t border-slate-100 pt-4">
          <div className="flex gap-2">
            {isActive && <button type="button" onClick={onEdit} className="inline-flex items-center gap-2 rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"><Pencil size={15} /> Редагувати</button>}
            {isActive && <button type="button" onClick={onCancel} disabled={cancelling} className="inline-flex items-center gap-2 rounded-xl border border-rose-200 px-3 py-2 text-sm font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"><XCircle size={15} /> Скасувати сесію</button>}
          </div>
          <button type="button" onClick={onClose} className="inline-flex items-center gap-2 rounded-xl bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200"><RotateCcw size={15} /> Закрити</button>
        </div>
      </div>
    </Modal>
  )
}

function statusLabel(status: CalendarEvent['extendedProps']['status']) {
  if (status === 'completed') return 'Виконана'
  if (status === 'cancelled') return 'Скасована'
  if (status === 'in_progress') return 'У процесі'
  return 'Запланована'
}
