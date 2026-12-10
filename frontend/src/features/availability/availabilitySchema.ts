import { z } from 'zod'

const timePattern = /^(?:[01]\d|2[0-3]):[0-5]\d$/

export const timeRangeSchema = z.object({
  start_time: z.string().regex(timePattern, 'Вкажіть час у форматі ГГ:ХХ.'),
  end_time: z.string().regex(timePattern, 'Вкажіть час у форматі ГГ:ХХ.'),
}).refine((value) => value.end_time > value.start_time, {
  message: 'Час завершення має бути пізніше за початок.',
  path: ['end_time'],
})

export type TimeRangeValues = z.infer<typeof timeRangeSchema>

export const exceptionSchema = z.object({
  date: z.string().min(1, 'Оберіть дату.'),
  type: z.enum(['replace', 'add', 'block']),
  start_time: z.string().regex(timePattern, 'Вкажіть час у форматі ГГ:ХХ.'),
  end_time: z.string().regex(timePattern, 'Вкажіть час у форматі ГГ:ХХ.'),
  description: z.string().max(240, 'Опис має містити не більше 240 символів.'),
  is_all_day: z.boolean(),
}).superRefine((value, context) => {
  if (value.is_all_day && value.type !== 'block') {
    context.addIssue({ code: 'custom', message: 'Повний вихідний доступний лише для типу «заблокувати».', path: ['type'] })
  }
  if (!value.is_all_day && value.end_time <= value.start_time) {
    context.addIssue({ code: 'custom', message: 'Час завершення має бути пізніше за початок.', path: ['end_time'] })
  }
})

export type ExceptionFormValues = z.infer<typeof exceptionSchema>
