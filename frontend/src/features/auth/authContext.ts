import { createContext } from 'react'
import type { CurrentUser, Credentials, ProfileUpdate, RegistrationData } from './authApi'

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated'

export interface AuthContextValue {
  user: CurrentUser | null
  status: AuthStatus
  login: (credentials: Credentials) => Promise<void>
  register: (data: RegistrationData) => Promise<void>
  logout: () => Promise<void>
  updateProfile: (data: Partial<ProfileUpdate>) => Promise<void>
  changePassword: (data: { current_password: string; new_password: string; new_password_confirm: string }) => Promise<void>
  deleteAccount: (password: string) => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
