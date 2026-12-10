import type { TaskStatus } from './taskApi'

export const statusLabels: Record<TaskStatus, string> = {
  new: 'Нове',
  in_progress: 'У процесі',
  completed: 'Виконане',
  archived: 'Архівоване',
}

export function formatTaskDeadline(deadline: string | null, timeZone: string) {
  if (!deadline) return 'Без дедлайну'
  return new Intl.DateTimeFormat('uk-UA', {
    timeZone,
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(deadline))
}

export function priorityColors(priority: number) {
  if (priority >= 5) return 'bg-rose-100 text-rose-800 ring-rose-200'
  if (priority >= 4) return 'bg-orange-100 text-orange-800 ring-orange-200'
  if (priority >= 3) return 'bg-amber-100 text-amber-800 ring-amber-200'
  return 'bg-slate-100 text-slate-700 ring-slate-200'
}
