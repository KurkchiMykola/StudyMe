import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { setAccessToken } from '../../api/client'
import {
  changePassword as changePasswordRequest,
  deleteCurrentAccount,
  fetchCurrentUser,
  initializeCsrf,
  login as loginRequest,
  logout as logoutRequest,
  refreshAccess,
  register as registerRequest,
  updateCurrentUser,
  type Credentials,
  type ProfileUpdate,
} from './authApi'
import { AuthContext, type AuthStatus } from './authContext'
import type { CurrentUser, RegistrationData } from './authApi'

let restoreSession: Promise<CurrentUser | null> | null = null

async function restoreExistingSession() {
  try {
    await initializeCsrf()
    await refreshAccess()
    return await fetchCurrentUser()
  } catch {
    setAccessToken(null)
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [status, setStatus] = useState<AuthStatus>('loading')

  useEffect(() => {
    let active = true
    restoreSession ??= restoreExistingSession()
    void restoreSession.then((restoredUser) => {
      if (!active) return
      setUser(restoredUser)
      setStatus(restoredUser ? 'authenticated' : 'unauthenticated')
    })
    const expire = () => {
      setUser(null)
      setStatus('unauthenticated')
    }
    window.addEventListener('studyme:auth-expired', expire)
    return () => {
      active = false
      window.removeEventListener('studyme:auth-expired', expire)
    }
  }, [])

  const login = useCallback(async (credentials: Credentials) => {
    const signedInUser = await loginRequest(credentials)
    setUser(signedInUser)
    setStatus('authenticated')
  }, [])

  const register = useCallback(async (data: RegistrationData) => {
    const newUser = await registerRequest(data)
    setUser(newUser)
    setStatus('authenticated')
  }, [])

  const logout = useCallback(async () => {
    try {
      await logoutRequest()
    } finally {
      setAccessToken(null)
      setUser(null)
      setStatus('unauthenticated')
    }
  }, [])

  const updateProfile = useCallback(async (data: Partial<ProfileUpdate>) => {
    const updatedUser = await updateCurrentUser(data)
    setUser(updatedUser)
  }, [])

  const changePassword = useCallback(async (data: { current_password: string; new_password: string; new_password_confirm: string }) => {
    await changePasswordRequest(data)
    setUser(null)
    setStatus('unauthenticated')
  }, [])

  const deleteAccount = useCallback(async (password: string) => {
    await deleteCurrentAccount(password)
    setUser(null)
    setStatus('unauthenticated')
  }, [])

  const value = useMemo(() => ({ user, status, login, register, logout, updateProfile, changePassword, deleteAccount }), [
    user,
    status,
    login,
    register,
    logout,
    updateProfile,
    changePassword,
    deleteAccount,
  ])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

