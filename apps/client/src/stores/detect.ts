import { defineStore } from 'pinia'
import { STORAGE_KEYS, getStorage, removeStorage, setStorage } from '@/utils/storage'
import type { DetectImage, QuestionnaireAnswers } from '@/types'

interface DetectState {
  images: DetectImage[]
  answers: QuestionnaireAnswers
  updatedAt: number
}

const emptyAnswers = (): QuestionnaireAnswers => ({ pain_points: [] })

export const useDetectStore = defineStore('detect', {
  state: (): DetectState => ({
    images: [],
    answers: emptyAnswers(),
    updatedAt: 0
  }),
  getters: {
    imageCount(state): number {
      return state.images.length
    },
    hasDraft(state): boolean {
      return state.images.length > 0 || Object.keys(state.answers).length > 1 || state.updatedAt > 0
    }
  },
  actions: {
    loadDraft() {
      const draft = getStorage<DetectState | null>(STORAGE_KEYS.detectDraft, null)
      if (draft && Array.isArray(draft.images)) {
        // H5 的 blob: 本地预览地址在应用重启后失效，恢复草稿时仅保留仍可用的图片路径
        this.images = draft.images.filter((item) => item && item.path && !item.path.startsWith('blob:'))
        this.answers = { ...emptyAnswers(), ...(draft.answers || {}) }
        this.updatedAt = draft.updatedAt || 0
      }
    },
    persist() {
      this.updatedAt = Date.now()
      setStorage(STORAGE_KEYS.detectDraft, {
        images: this.images,
        answers: this.answers,
        updatedAt: this.updatedAt
      })
    },
    addImages(items: DetectImage[]) {
      const merged = [...this.images]
      for (const item of items) {
        if (merged.length >= 3) break
        if (!merged.some((existing) => existing.path === item.path)) merged.push(item)
      }
      this.images = merged
      this.persist()
    },
    removeImage(path: string) {
      this.images = this.images.filter((item) => item.path !== path)
      this.persist()
    },
    clearImages() {
      this.images = []
      this.persist()
    },
    setAnswer<K extends keyof QuestionnaireAnswers>(key: K, value: QuestionnaireAnswers[K]) {
      this.answers = { ...this.answers, [key]: value }
      this.persist()
    },
    togglePainPoint(value: string) {
      const current = this.answers.pain_points || []
      const next = current.includes(value) ? current.filter((item) => item !== value) : [...current, value]
      this.answers = { ...this.answers, pain_points: next }
      this.persist()
    },
    resetDraft() {
      this.images = []
      this.answers = emptyAnswers()
      this.updatedAt = 0
      removeStorage(STORAGE_KEYS.detectDraft)
    }
  }
})
