import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import { installElement } from './plugins/element'
import './styles/index.scss'
import './styles/editorial.scss'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(installElement)
app.mount('#app')
