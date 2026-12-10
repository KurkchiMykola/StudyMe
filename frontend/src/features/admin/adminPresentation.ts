import type { AdminAction, AdminRole } from './adminApi'

export const roleLabels: Record<AdminRole, string> = {
  user: 'Користувач',
  admin: 'Адміністратор',
  superuser: 'Суперкористувач',
}

export const actionLabels: Record<AdminAction, string> = {
  USER_CREATED: 'Створення користувача',
  USER_BLOCKED: 'Блокування користувача',
  USER_UNBLOCKED: 'Розблокування користувача',
  USER_UPDATED: 'Оновлення профілю',
  USER_DELETED: 'Видалення користувача',
  USER_ROLE_CHANGED: 'Зміна ролі',
}

export const planStatusLabels: Record<string, string> = {
  active: 'Активні',
  draft: 'Чернетки',
  completed: 'Завершені',
  archived: 'Архівовані',
}

export function formatAdminDate(value: string | null) {
  if (!value) return '—'
  return new Intl.DateTimeFormat('uk-UA', { dateStyle: 'medium', timeStyle: value.includes('T') ? 'short' : undefined }).format(new Date(value))
}

export function adminDateLabel(value: string) {
  return new Intl.DateTimeFormat('uk-UA', { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(`${value}T12:00:00Z`))
}
