import type { ReactNode } from 'react'
import { BookOpen } from 'lucide-react'
import { Link } from 'react-router-dom'

export function AuthFrame({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f5f7fb] px-4 py-10 sm:px-6">
      <section className="w-full max-w-[440px]">
        <Link to="/login" className="mb-8 flex items-center justify-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-blue-950 text-white"><BookOpen size={21} /></span>
          <span className="text-xl font-bold tracking-tight text-slate-900">StudyMe</span>
        </Link>
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-[0_20px_60px_-32px_rgba(15,23,42,0.3)] sm:p-9">
          <div className="mb-7 text-center">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
            <p className="mt-2 text-sm leading-6 text-slate-500">{subtitle}</p>
          </div>
          {children}
        </div>
        <p className="mt-6 text-center text-xs text-slate-400">Ваш навчальний простір для зосередженої роботи</p>
      </section>
    </main>
  )
}
