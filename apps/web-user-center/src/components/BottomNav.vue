<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from './AppIcon.vue'

const route = useRoute()
const router = useRouter()

const items = [
  { key: 'home', label: '个人中心', icon: 'home', path: '/' },
  { key: 'plan', label: '养护计划', icon: 'target', path: '/plan' },
  { key: 'checkin', label: '每日打卡', icon: 'check-circle', path: '/checkin' },
  { key: 'profile', label: '我的资料', icon: 'user', path: '/profile' },
]

const visible = computed(() => Boolean(route.meta.tab))
const activeTab = computed(() => String(route.meta.tab || ''))

function go(path: string) {
  if (route.path !== path) router.push(path)
}
</script>

<template>
  <nav v-if="visible" class="bottom-nav" aria-label="主导航">
    <button
      v-for="item in items"
      :key="item.key"
      type="button"
      class="nav-item"
      :class="{ active: activeTab === item.key }"
      :aria-current="activeTab === item.key ? 'page' : undefined"
      :data-testid="`nav-${item.key}`"
      @click="go(item.path)"
    >
      <span class="nav-icon"><AppIcon :name="item.icon" :size="21" /></span>
      <span>{{ item.label }}</span>
    </button>
  </nav>
</template>
