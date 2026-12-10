import { z } from 'zod'

export const subjectSchema = z.object({
  name: z.string().trim().min(1, 'Введіть назву предмета.').max(160, 'Не більше 160 символів.'),
  teacher: z.string().max(160, 'Не більше 160 символів.'),
  description: z.string().max(5000, 'Опис має містити не більше 5000 символів.'),
  color: z.string().regex(/^#[0-9A-Fa-f]{6}$/, 'Вкажіть колір у форматі #RRGGBB.'),
})

export type SubjectFormValues = z.infer<typeof subjectSchema>
