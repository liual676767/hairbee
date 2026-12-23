import { defineStore } from 'pinia'
import { fetchCatalog, type ResourceDef } from '@/api/ops'

export const useOpsStore = defineStore('ops', {
  state: () => ({
    resources: {} as Record<string, ResourceDef>,
    loaded: false
  }),
  actions: {
    async ensureCatalog() {
      if (this.loaded) return
      const data = await fetchCatalog()
      this.resources = data.resources
      this.loaded = true
    }
  }
})
