import { useOutletContext } from 'react-router-dom'
import type { AdminAccess } from './adminApi'

export function useAdminAccessContext() {
  return useOutletContext<AdminAccess>()
}
