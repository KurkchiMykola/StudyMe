import { Activity, CircleCheck, CircleX, LoaderCircle, RefreshCw } from 'lucide-react'
import { useApiHealth } from './useApiHealth'

export function ApiCheckPage() {
  const { data, error, isPending, isFetching, refetch } = useApiHealth()

  return (
    <section className="mx-auto max-w-3xl">
      <div className="mb-7">
        <p className="mb-2 text-sm font-semibold text-blue-700">Інфраструктура</p>
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">Зв’язок із сервером</h1>
        <p className="mt-2 text-slate-500">Перевірка запитує Django API та стан з’єднання з PostgreSQL.</p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-start gap-4">
          <div className="rounded-xl bg-blue-50 p-3 text-blue-700"><Activity size={22} /></div>
          <div className="min-w-0 flex-1">
            <h2 className="font-semibold text-slate-900">Django REST API</h2>
            <p className="mt-1 text-sm text-slate-500">GET /api/health/</p>
          </div>
          <button
            type="button"
            onClick={() => void refetch()}
            disabled={isFetching}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-wait disabled:opacity-60"
          >
            <RefreshCw size={16} className={isFetching ? 'animate-spin' : ''} />
            <span className="hidden sm:inline">Перевірити знову</span>
          </button>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          <StatusRow label="Backend" state={isPending ? 'loading' : data?.status === 'ok' ? 'ok' : 'error'} />
          <StatusRow label="PostgreSQL" state={isPending ? 'loading' : data?.database === 'ok' ? 'ok' : 'error'} />
        </div>
        {error && (
          <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">
            Не вдалося отримати відповідь від API. Переконайтеся, що Backend запущений, і повторіть перевірку.
          </p>
        )}
      </div>
    </section>
  )
}

function StatusRow({ label, state }: { label: string; state: 'loading' | 'ok' | 'error' }) {
  const styles = {
    loading: 'bg-slate-50 text-slate-500',
    ok: 'bg-emerald-50 text-emerald-700',
    error: 'bg-rose-50 text-rose-700',
  }
  const text = { loading: 'Перевірка', ok: 'Підключено', error: 'Недоступно' }
  const Icon = state === 'loading' ? LoaderCircle : state === 'ok' ? CircleCheck : CircleX

  return (
    <div className={`flex items-center justify-between rounded-xl px-4 py-3 ${styles[state]}`}>
      <span className="text-sm font-medium">{label}</span>
      <span className="inline-flex items-center gap-2 text-sm font-semibold">
        <Icon size={17} className={state === 'loading' ? 'animate-spin' : ''} />
        {text[state]}
      </span>
    </div>
  )
}
