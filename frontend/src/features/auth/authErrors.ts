import axios from 'axios'

export function getApiErrorMessage(error: unknown, fallback = 'Сталася помилка. Спробуйте ще раз.') {
  if (!axios.isAxiosError(error)) return fallback
  const data = error.response?.data as Record<string, unknown> | undefined
  if (!data) return 'Не вдалося з’єднатися із сервером. Перевірте підключення та повторіть спробу.'
  const detail = data.detail
  if (typeof detail === 'string') return detail
  const messages = Object.values(data).flatMap((value) => {
    if (typeof value === 'string') return [value]
    if (Array.isArray(value)) return value.filter((item): item is string => typeof item === 'string')
    return []
  })
  return messages[0] ?? fallback
}
