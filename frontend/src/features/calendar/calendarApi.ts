import { apiClient } from '../../api/client'
import type { Task } from '../tasks/taskApi'

export type StudySessionStatus = 'planned' | 'in_progress' | 'completed' | 'cancelled'
export type StudySessionSource = 'manual' | 'optimizer'

export interface CalendarEvent {
  id: string
  title: string
  start: string
  end: string
  backgroundColor: string
  borderColor: string
  textColor: string
  extendedProps: {
    session_id: number
    task_id: number
    subject_name: string
    status: StudySessionStatus
    source: StudySessionSource
    plan_id: number | null
    duration_minutes: number
    actual_duration_minutes: number | null
    notes: string
  }
}

export interface StudySession {
  id: number
  task: number
  task_title: string
  subject_name: string
  subject_color: string
  plan_id: number | null
  start_at: string
  end_at: string
  duration_minutes: number
  actual_duration_minutes: number | null
  status: StudySessionStatus
  source: StudySessionSource
  notes: string
  created_at: string
  updated_at: string
}

export interface StudySessionInput {
  task?: number
  start_at: string
  end_at: string
  notes: string
}

interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export async function fetchCalendarEvents(start: string, end: string) {
  const { data } = await apiClient.get<CalendarEvent[]>('/calendar/events/', { params: { start, end } })
  return data
}

export async function fetchCalendarTasks() {
  const tasks: Task[] = []
  let page = 1
  let count = Number.POSITIVE_INFINITY
  while (tasks.length < count) {
    const { data } = await apiClient.get<PaginatedResponse<Task>>('/v1/tasks/', {
      params: { page, page_size: 100, ordering: 'title' },
    })
    tasks.push(...data.results)
    count = data.count
    page += 1
    if (!data.results.length) break
  }
  return tasks
}

export async function createStudySession(input: StudySessionInput) {
  const { data } = await apiClient.post<StudySession>('/v1/sessions/', input)
  return data
}

export async function updateStudySession(id: number, input: Partial<StudySessionInput>) {
  const { data } = await apiClient.patch<StudySession>(`/v1/sessions/${id}/`, input)
  return data
}

export async function completeStudySession(id: number, actual_duration_minutes: number) {
  const { data } = await apiClient.post<StudySession>(`/v1/sessions/${id}/complete/`, { actual_duration_minutes })
  return data
}

export async function cancelStudySession(id: number) {
  const { data } = await apiClient.post<StudySession>(`/v1/sessions/${id}/cancel/`)
  return data
}
