import { apiClient } from '../../api/client'
import type { PaginatedResponse } from '../subjects/subjectApi'

export type TaskStatus = 'new' | 'in_progress' | 'completed' | 'archived'

export interface Task {
  id: number
  subject: number
  subject_name: string
  title: string
  description: string
  estimated_remaining_minutes: number
  actual_minutes_spent: number
  priority: number
  deadline: string | null
  status: TaskStatus
  is_overdue: boolean
  study_session_count: number
  created_at: string
  updated_at: string
}

export interface TaskInput {
  subject: number
  title: string
  description: string
  estimated_remaining_minutes: number
  priority: number
  deadline: string | null
  status: TaskStatus
}

export interface TaskFilters {
  subject?: number
  status?: TaskStatus
  priority?: number
  overdue?: 'true' | 'false'
  search?: string
  ordering?: string
  page?: number
  page_size?: number
}

export async function fetchTasks(filters: TaskFilters = {}) {
  const { data } = await apiClient.get<PaginatedResponse<Task>>('/v1/tasks/', { params: filters })
  return data
}

export async function fetchTask(id: number) {
  const { data } = await apiClient.get<Task>(`/v1/tasks/${id}/`)
  return data
}

export async function createTask(input: TaskInput) {
  const { data } = await apiClient.post<Task>('/v1/tasks/', input)
  return data
}

export async function updateTask(id: number, input: TaskInput) {
  const { data } = await apiClient.patch<Task>(`/v1/tasks/${id}/`, input)
  return data
}

export async function deleteTask(id: number) {
  await apiClient.delete(`/v1/tasks/${id}/`)
}

export async function changeTaskStatus(id: number, status: TaskStatus) {
  const { data } = await apiClient.post<Task>(`/v1/tasks/${id}/status/`, { status })
  return data
}

export async function completeTask(id: number) {
  const { data } = await apiClient.post<Task>(`/v1/tasks/${id}/complete/`)
  return data
}
