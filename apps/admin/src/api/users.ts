import { request } from '@/utils/request'
import type { AdminUserDetail, AdminUserItem, PageData } from '@/types'

export interface UserQuery {
  page: number
  page_size: number
  keyword?: string
  status?: string
  user_type?: string
}

export function fetchUsersApi(params: UserQuery): Promise<PageData<AdminUserItem>> {
  return request<PageData<AdminUserItem>>({ url: '/admin/users', method: 'GET', params })
}

export function fetchUserDetailApi(id: string): Promise<AdminUserDetail> {
  return request<AdminUserDetail>({ url: `/admin/users/${id}`, method: 'GET' })
}
