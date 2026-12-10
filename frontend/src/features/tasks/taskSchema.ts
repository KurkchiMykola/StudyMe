import { z } from 'zod'

export const taskSchema = z.object({
  subject: z.number({ error: 'Оберіть предмет.' }).int().positive('Оберіть предмет.'),
  title: z.string().trim().min(1, 'Введіть назву завдання.').max(240, 'Не більше 240 символів.'),
  description: z.string().max(10000, 'Опис має містити не більше 10000 символів.'),
  estimated_remaining_minutes: z.number({ error: 'Вкажіть тривалість.' }).int().positive().multipleOf(30, 'Тривалість має бути кратною 30 хвилинам.'),
  priority: z.number({ error: 'Оберіть пріоритет.' }).int().min(1).max(5),
  deadline: z.string().refine((value) => value === '' || !Number.isNaN(Date.parse(value)), 'Вкажіть коректний дедлайн.'),
  status: z.enum(['new', 'in_progress', 'completed', 'archived']),
})

export type TaskFormValues = z.infer<typeof taskSchema>
