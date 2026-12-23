import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { setUnauthorizedHandler } from './api/http'
import { clearAuth } from './stores/auth'
import './styles.css'
import './editorial.css'

// WeChat renders its own permanent capsule above web content. A UA-scoped
// layout class lets the top bars reserve that space without leaving an
// artificial gutter in ordinary mobile browsers.
if (typeof navigator !== 'undefined' && /MicroMessenger/i.test(navigator.userAgent)) {
  document.body.classList.add('wechat-env')
}

setUnauthorizedHandler(() => {
  clearAuth()
  const current = router.currentRoute.value
  if (current.name !== 'login') {
    router.replace({ path: '/login', query: { redirect: current.fullPath, expired: '1' } })
  }
})

createApp(App).use(router).mount('#app')
