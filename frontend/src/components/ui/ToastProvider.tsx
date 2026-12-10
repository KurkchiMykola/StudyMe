import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { CheckCircle2, CircleAlert, Info, X } from 'lucide-react'
import { ToastContext, type ToastKind } from './toastContext'

interface ToastItem {
  id: number
  message: string
  kind: ToastKind
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const timerIds = useRef(new Set<ReturnType<typeof setTimeout>>())

  const dismiss = useCallback((id: number) => {
    setToasts((items) => items.filter((item) => item.id !== id))
  }, [])

  const showToast = useCallback((message: string, kind: ToastKind = 'success') => {
    const id = Date.now() + Math.floor(Math.random() * 1000)
    setToasts((items) => [...items.slice(-2), { id, message, kind }])
    const timer = setTimeout(() => {
      dismiss(id)
      timerIds.current.delete(timer)
    }, 4200)
    timerIds.current.add(timer)
  }, [dismiss])

  useEffect(() => () => {
    timerIds.current.forEach(clearTimeout)
    timerIds.current.clear()
  }, [])

  return (
    <ToastContext.Provider value={showToast}>
      {children}
      <div className="fixed bottom-4 right-4 z-[100] flex w-[min(400px,calc(100vw-2rem))] flex-col gap-2" aria-live="polite" aria-relevant="additions">
        {toasts.map((toast) => {
          const Icon = toast.kind === 'success' ? CheckCircle2 : toast.kind === 'error' ? CircleAlert : Info
          const colors = toast.kind === 'success' ? 'border-emerald-200 text-emerald-800' : toast.kind === 'error' ? 'border-rose-200 text-rose-800' : 'border-blue-200 text-blue-800'
          return (
            <div key={toast.id} role={toast.kind === 'error' ? 'alert' : 'status'} className={`flex items-start gap-3 rounded-xl border bg-white px-4 py-3 text-sm shadow-lg ${colors}`}>
              <Icon size={18} className="mt-0.5 shrink-0" />
              <p className="flex-1 leading-5">{toast.message}</p>
              <button type="button" onClick={() => dismiss(toast.id)} aria-label="Закрити повідомлення" className="text-slate-400 hover:text-slate-700"><X size={16} /></button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}
