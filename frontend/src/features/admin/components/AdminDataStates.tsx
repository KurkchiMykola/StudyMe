import { AlertCircle, LoaderCircle, RefreshCw } from 'lucide-react'
import { getApiErrorMessage } from '../../auth/authErrors'

export function AdminLoading({ text = 'Завантажуємо дані…' }: { text?: string }) {
  return <div className="grid min-h-64 place-items-center rounded-2xl border border-slate-200 bg-white text-sm font-medium text-slate-500"><span className="inline-flex items-center gap-2"><LoaderCircle size={18} className="animate-spin text-violet-800" />{text}</span></div>
}

export function AdminError({ error, retry }: { error: unknown; retry: () => void }) {
  return <div className="rounded-2xl border border-rose-200 bg-white p-8 text-center"><AlertCircle className="mx-auto text-rose-600" /><h2 className="mt-3 font-bold text-slate-900">Не вдалося завантажити дані</h2><p role="alert" className="mt-2 text-sm text-slate-600">{getApiErrorMessage(error, 'Перевірте права доступу або з’єднання із сервером.')}</p><button type="button" onClick={retry} className="mt-5 inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white"><RefreshCw size={15} />Повторити</button></div>
}

export function AdminEmpty({ title, detail }: { title: string; detail: string }) {
  return <div className="rounded-xl border border-dashed border-slate-300 px-5 py-10 text-center"><p className="font-semibold text-slate-800">{title}</p><p className="mt-1 text-sm text-slate-500">{detail}</p></div>
}
