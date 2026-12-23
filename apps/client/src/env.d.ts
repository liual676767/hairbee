/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_APP_MODE: 'demo' | 'production'
  readonly VITE_ENABLE_DEMO_MODE: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
