import { apiClient, setAccessToken, setCsrfToken } from '../../api/client'

export interface UserProfile {
  timezone: string
  max_daily_minutes: number
  max_session_minutes: number
  default_priority_weight: string
  default_urgency_weight: string
}

export interface CurrentUser {
  id: number
  email: string
  first_name: string
  last_name: string
  date_joined: string
  is_staff: boolean
  is_superuser: boolean
  profile: UserProfile
}

interface AuthResponse {
  access: string
  user: CurrentUser
}

export interface Credentials {
  email: string
  password: string
}

export interface RegistrationData extends Credentials {
  first_name: string
  last_name: string
  password_confirm: string
}

export async function initializeCsrf() {
  const { data } = await apiClient.get<{ csrfToken: string }>('/v1/auth/csrf/')
  setCsrfToken(data.csrfToken)
}

export async function login(data: Credentials) {
  await initializeCsrf()
  const response = await apiClient.post<AuthResponse>('/v1/auth/login/', data)
  setAccessToken(response.data.access)
  return response.data.user
}

export async function register(data: RegistrationData) {
  await initializeCsrf()
  const response = await apiClient.post<AuthResponse>('/v1/auth/register/', data)
  setAccessToken(response.data.access)
  return response.data.user
}

export async function refreshAccess() {
  await initializeCsrf()
  const { data } = await apiClient.post<{ access: string }>('/v1/auth/refresh/', undefined, { skipAuthRefresh: true })
  setAccessToken(data.access)
  return data.access
}

export async function fetchCurrentUser() {
  const { data } = await apiClient.get<CurrentUser>('/v1/auth/me/')
  return data
}

export async function logout() {
  await initializeCsrf()
  await apiClient.post('/v1/auth/logout/', undefined, { skipAuthRefresh: true })
  setAccessToken(null)
}

export interface ProfileUpdate {
  first_name: string
  last_name: string
  timezone: string
  max_daily_minutes: number
  max_session_minutes: number
  default_priority_weight: number
  default_urgency_weight: number
}

export async function updateCurrentUser(data: Partial<ProfileUpdate>) {
  const { data: user } = await apiClient.patch<CurrentUser>('/v1/auth/me/', data)
  return user
}

export async function changePassword(data: {
  current_password: string
  new_password: string
  new_password_confirm: string
}) {
  await initializeCsrf()
  await apiClient.post('/v1/auth/change-password/', data, { skipAuthRefresh: true })
  setAccessToken(null)
}

export async function deleteCurrentAccount(password: string) {
  await apiClient.delete('/v1/auth/delete-account/', { data: { password } })
  setAccessToken(null)
}
