import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/layout/AppLayout'
import { AuthProvider } from './features/auth/AuthProvider'
import { GuestRoute, ProtectedRoute } from './features/auth/RouteGuards'

const LoginPage = lazy(() => import('./features/auth/LoginPage').then((module) => ({ default: module.LoginPage })))
const LandingPage = lazy(() => import('./pages/LandingPage').then((module) => ({ default: module.LandingPage })))
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage').then((module) => ({ default: module.AnalyticsPage })))
const RegisterPage = lazy(() => import('./features/auth/RegisterPage').then((module) => ({ default: module.RegisterPage })))
const ApiCheckPage = lazy(() => import('./features/health/ApiCheckPage').then((module) => ({ default: module.ApiCheckPage })))
const CalendarPage = lazy(() => import('./features/calendar/CalendarPage').then((module) => ({ default: module.CalendarPage })))
const OptimizationPage = lazy(() => import('./features/optimization/OptimizationPage').then((module) => ({ default: module.OptimizationPage })))
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((module) => ({ default: module.DashboardPage })))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage').then((module) => ({ default: module.NotFoundPage })))
const ProfilePage = lazy(() => import('./pages/ProfilePage').then((module) => ({ default: module.ProfilePage })))
const SubjectsPage = lazy(() => import('./pages/SubjectsPage').then((module) => ({ default: module.SubjectsPage })))
const SubjectDetailPage = lazy(() => import('./pages/SubjectDetailPage').then((module) => ({ default: module.SubjectDetailPage })))
const TasksPage = lazy(() => import('./pages/TasksPage').then((module) => ({ default: module.TasksPage })))
const AdminRoute = lazy(() => import('./features/admin/AdminRoute').then((module) => ({ default: module.AdminRoute })))
const AdminLayout = lazy(() => import('./features/admin/AdminLayout').then((module) => ({ default: module.AdminLayout })))
const AdminDashboardPage = lazy(() => import('./pages/admin/AdminDashboardPage').then((module) => ({ default: module.AdminDashboardPage })))
const AdminUsersPage = lazy(() => import('./pages/admin/AdminUsersPage').then((module) => ({ default: module.AdminUsersPage })))
const AdminUserDetailsPage = lazy(() => import('./pages/admin/AdminUserDetailsPage').then((module) => ({ default: module.AdminUserDetailsPage })))
const AdminAuditLogPage = lazy(() => import('./pages/admin/AdminAuditLogPage').then((module) => ({ default: module.AdminAuditLogPage })))

function App() {
  return (
    <AuthProvider>
      <Suspense fallback={<PageLoading />}>
        <Routes>
          <Route path="/login" element={<GuestRoute><LoginPage /></GuestRoute>} />
          <Route path="/register" element={<GuestRoute><RegisterPage /></GuestRoute>} />
          <Route path="/" element={<LandingPage />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<AdminRoute />}>
              <Route path="/admin-panel" element={<AdminLayout />}>
                <Route index element={<AdminDashboardPage />} />
                <Route path="users" element={<AdminUsersPage />} />
                <Route path="users/:id" element={<AdminUserDetailsPage />} />
                <Route path="audit-log" element={<AdminAuditLogPage />} />
              </Route>
            </Route>
            <Route element={<AppLayout />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/settings" element={<ProfilePage />} />
              <Route path="/profile" element={<Navigate to="/settings" replace />} />
              <Route path="/subjects" element={<SubjectsPage />} />
              <Route path="/subjects/:subjectId" element={<SubjectDetailPage />} />
              <Route path="/tasks" element={<TasksPage />} />
              <Route path="/calendar" element={<CalendarPage />} />
              <Route path="/optimization" element={<OptimizationPage />} />
              <Route path="/api-check" element={<ApiCheckPage />} />
            </Route>
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </AuthProvider>
  )
}

function PageLoading() {
  return <div className="grid min-h-screen place-items-center bg-[#f5f7fb] text-sm font-medium text-slate-500">Завантажуємо сторінку…</div>
}

export default App
