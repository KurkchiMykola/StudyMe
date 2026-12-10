import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'

declare module 'axios' {
  interface AxiosRequestConfig {
    skipAuthRefresh?: boolean
    _authRetry?: boolean
  }
}

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 12_000,
  withCredentials: true,
  headers: { Accept: 'application/json' },
})

let accessToken: string | null = null
let csrfToken: string | null = null
let refreshInFlight: Promise<string> | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function setCsrfToken(token: string | null) {
  csrfToken = token
}

export function getAccessToken() {
  return accessToken
}

apiClient.interceptors.request.use((config) => {
  if (accessToken) config.headers.set('Authorization', `Bearer ${accessToken}`)
  if (csrfToken && ['post', 'put', 'patch', 'delete'].includes(config.method?.toLowerCase() ?? '')) {
    config.headers.set('X-CSRFToken', csrfToken)
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as (InternalAxiosRequestConfig & { _authRetry?: boolean; skipAuthRefresh?: boolean }) | undefined
    const url = config?.url ?? ''
    const isAuthRequest = url.includes('/auth/')
    if (error.response?.status !== 401 || !config || config._authRetry || config.skipAuthRefresh || isAuthRequest) {
      return Promise.reject(error)
    }

    config._authRetry = true
    try {
      if (!refreshInFlight) {
        refreshInFlight = apiClient
          .post<{ access: string }>('/v1/auth/refresh/', undefined, { skipAuthRefresh: true })
          .then(({ data }) => {
            setAccessToken(data.access)
            return data.access
          })
          .finally(() => {
            refreshInFlight = null
          })
      }
      const newAccess = await refreshInFlight
      config.headers.set('Authorization', `Bearer ${newAccess}`)
      return apiClient(config)
    } catch (refreshError) {
      setAccessToken(null)
      window.dispatchEvent(new Event('studyme:auth-expired'))
      return Promise.reject(refreshError)
    }
  },
)
