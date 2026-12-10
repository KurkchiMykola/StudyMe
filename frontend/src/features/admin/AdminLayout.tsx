import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { AdminHeader } from './AdminHeader'
import { AdminSidebar } from './AdminSidebar'
import { useAdminAccessContext } from './adminAccessContext'

export function AdminLayout() {
  const access = useAdminAccessContext()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const name = `${access.first_name} ${access.last_name}`.trim()
  return <div className="min-h-screen bg-[#f3f4f8]"><AdminSidebar access={access} open={sidebarOpen} onNavigate={() => setSidebarOpen(false)} />{sidebarOpen && <button type="button" aria-label="Закрити меню" onClick={() => setSidebarOpen(false)} className="fixed inset-0 z-30 bg-slate-950/45 lg:hidden" />}<div className="min-h-screen lg:pl-[268px]"><AdminHeader onMenuClick={() => setSidebarOpen((open) => !open)} name={name} email={access.email} /><main className="mx-auto max-w-[1480px] px-4 py-6 sm:px-7 lg:px-9 lg:py-8"><Outlet context={access} /></main></div></div>
}
