import { createContext } from 'react'

export type ToastKind = 'success' | 'error' | 'info'
export type ToastAction = (message: string, kind?: ToastKind) => void

export const ToastContext = createContext<ToastAction | null>(null)
