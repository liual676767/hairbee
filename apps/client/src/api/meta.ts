import { get } from '@/utils/request'
import type { DemoOverview, MetaConfig } from '@/types'

export function fetchMetaConfig(): Promise<MetaConfig> {
  return get<MetaConfig>('/meta/config', { auth: false, silent: true, timeout: 6000 })
}

export function fetchDemoOverview(): Promise<DemoOverview> {
  return get<DemoOverview>('/demo/overview')
}
