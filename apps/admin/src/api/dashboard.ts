import { request } from '@/utils/request'
import type { DashboardOverview } from '@/types'

export function fetchDashboardApi(rangeDays: number): Promise<DashboardOverview> {
  return request<DashboardOverview>({
    url: '/admin/dashboard/overview',
    method: 'GET',
    params: { range_days: rangeDays }
  })
}
