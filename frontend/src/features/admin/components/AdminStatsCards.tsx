import { Activity, BookOpen, ClipboardList, Layers3, Shield, UserCheck, UserPlus, Users } from 'lucide-react'
import type { AdminDashboard } from '../adminApi'

const cards = [
  { key: 'total', label: 'Користувачі', icon: Users, tone: 'blue' },
  { key: 'active', label: 'Активні', icon: UserCheck, tone: 'green' },
  { key: 'blocked', label: 'Заблоковані', icon: Shield, tone: 'rose' },
  { key: 'administrators', label: 'Адміністратори', icon: Activity, tone: 'violet' },
  { key: 'new_registrations_7_days', label: 'Нові за 7 днів', icon: UserPlus, tone: 'cyan' },
  { key: 'subjects', label: 'Предмети', icon: BookOpen, tone: 'amber' },
  { key: 'tasks', label: 'Завдання', icon: ClipboardList, tone: 'indigo' },
  { key: 'plans', label: 'Навчальні плани', icon: Layers3, tone: 'purple' },
] as const

const styles: Record<string, string> = {
  blue: 'bg-blue-50 text-blue-900', green: 'bg-emerald-50 text-emerald-700', rose: 'bg-rose-50 text-rose-700',
  violet: 'bg-violet-50 text-violet-700', cyan: 'bg-cyan-50 text-cyan-800', amber: 'bg-amber-50 text-amber-700',
  indigo: 'bg-indigo-50 text-indigo-700', purple: 'bg-purple-50 text-purple-700',
}

export function AdminStatsCards({ stats }: { stats: AdminDashboard['stats'] }) {
  return <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{cards.map(({ key, label, icon: Icon, tone }) => <article key={key} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"><div className="flex items-center justify-between gap-2"><p className="text-sm font-medium text-slate-500">{label}</p><span className={`grid size-9 place-items-center rounded-xl ${styles[tone]}`}><Icon size={17} /></span></div><p className="mt-3 text-2xl font-bold tracking-tight text-slate-900">{stats[key]}</p></article>)}</div>
}
