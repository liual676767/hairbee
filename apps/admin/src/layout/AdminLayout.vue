<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import {
  Bell,
  Collection,
  Cpu,
  DataLine,
  EditPen,
  Goods,
  MagicStick,
  Medal,
  Operation,
  Setting,
  SwitchButton,
  TrendCharts,
  User
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import { request } from '@/utils/request'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const modeLabel = ref('')
const pageTitle = computed(() => String(route.meta.title || '运营数据看板'))

const plannedModules = [
  { label: '商品管理', icon: Goods },
  { label: '知识库管理', icon: Collection },
  { label: '推荐规则管理', icon: Operation },
  { label: '内容运营', icon: EditPen },
  { label: '会员与积分管理', icon: Medal },
  { label: '商业数据管理', icon: TrendCharts },
  { label: '小蜜运营助手', icon: MagicStick }
]

onMounted(async () => {
  try {
    const meta = await request<{ mode: string }>({ url: '/meta/config', method: 'GET', silent: true })
    modeLabel.value = meta.mode === 'demo' ? '演示模式开启' : '正式模式'
  } catch (e) {
    modeLabel.value = ''
  }
})

async function handleLogout() {
  try {
    await ElMessageBox.confirm('确认退出管理后台吗？', '退出登录', {
      confirmButtonText: '退出',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch (e) {
    return
  }
  await auth.logout()
  router.replace('/login')
}
</script>

<template>
  <el-container class="admin-layout">
    <el-aside width="228px" class="admin-aside">
      <div class="brand">
        <img class="brand__logo" src="/brand/bee.png" alt="发小蜜" />
        <div class="brand__text">
          <span class="brand__name">发小蜜</span>
          <span class="brand__sub">智能运营管理中心</span>
        </div>
      </div>

      <el-menu
        :default-active="route.path"
        router
        class="admin-menu"
        background-color="#25211f"
        text-color="#cfc6c0"
        active-text-color="#ffffff"
      >
        <el-menu-item index="/dashboard">
          <el-icon><DataLine /></el-icon>
          <span>运营数据看板</span>
        </el-menu-item>
        <el-menu-item index="/users">
          <el-icon><User /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
        <el-menu-item index="/agents">
          <el-icon><Cpu /></el-icon>
          <span>智能体监控中心</span>
        </el-menu-item>
        <el-menu-item index="/system">
          <el-icon><Setting /></el-icon>
          <span>系统信息</span>
        </el-menu-item>

        <div class="menu-group">后续阶段模块</div>
        <el-menu-item v-for="item in plannedModules" :key="item.label" disabled>
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
          <span class="menu-pending">下阶段</span>
        </el-menu-item>
      </el-menu>

      <div class="aside-foot">
        <span>发小蜜 HairBee</span>
        <span>只展示真实统计数据</span>
      </div>
    </el-aside>

    <el-container class="admin-right">
      <el-header class="admin-header">
        <div class="header-left">
          <h1 class="header-title">{{ pageTitle }}</h1>
          <span class="muted">发小蜜智能运营管理中心</span>
        </div>
        <div class="header-right">
          <el-tag v-if="modeLabel" :type="modeLabel.includes('演示') ? 'warning' : 'success'" effect="light" round>
            {{ modeLabel }}
          </el-tag>
          <el-tooltip content="消息通知将在后续模块接入" placement="bottom">
            <div class="header-icon"><el-icon><Bell /></el-icon></div>
          </el-tooltip>
          <el-dropdown trigger="click">
            <div class="admin-user">
              <img class="admin-user__avatar" src="/brand/bee-avatar.png" alt="avatar" />
              <div class="admin-user__text">
                <span class="admin-user__name">{{ auth.admin?.display_name || '管理员' }}</span>
                <span class="admin-user__role">{{ auth.admin?.role_name || '' }}</span>
              </div>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>账号：{{ auth.admin?.username }}</el-dropdown-item>
                <el-dropdown-item divided @click="handleLogout">
                  <el-icon><SwitchButton /></el-icon>退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="admin-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped lang="scss">
.admin-layout {
  height: 100vh;
  overflow: hidden;
}

.admin-aside {
  background: #25211f;
  color: #fff;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 16px 14px;
}

.brand__logo {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: #fff6e8;
}

.brand__text {
  display: flex;
  flex-direction: column;
}

.brand__name {
  font-size: 17px;
  font-weight: 700;
  letter-spacing: 1px;
}

.brand__sub {
  margin-top: 2px;
  font-size: 11px;
  color: #b8aaa1;
}

.admin-menu {
  flex: 1;
  border-right: none;
  overflow-y: auto;
  padding: 6px 8px;
}

.admin-menu :deep(.el-menu-item) {
  height: 44px;
  line-height: 44px;
  border-radius: 10px;
  margin-bottom: 4px;
  padding-left: 12px !important;
}

.admin-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(135deg, #ef627d 0%, #c84262 100%) !important;
  color: #fff !important;
  font-weight: 600;
}

.admin-menu :deep(.el-menu-item.is-disabled) {
  opacity: 0.55;
}

.menu-group {
  padding: 16px 12px 6px;
  font-size: 11px;
  color: #8f8178;
  letter-spacing: 1px;
}

.menu-pending {
  margin-left: auto;
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.1);
  color: #c9bbb3;
}

.aside-foot {
  padding: 12px 16px 16px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 11px;
  color: #8f8178;
  border-top: 1px solid rgba(255, 255, 255, 0.06);
}

.admin-right {
  min-width: 0;
}

.admin-header {
  height: 64px;
  background: #fff;
  border-bottom: 1px solid var(--hb-line);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
}

.header-left {
  display: flex;
  align-items: baseline;
  gap: 12px;
}

.header-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--hb-text);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-icon {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: #faf5f2;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--hb-text-2);
}

.admin-user {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  padding: 4px 6px;
  border-radius: 10px;
}

.admin-user:hover {
  background: #faf5f2;
}

.admin-user__avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
}

.admin-user__text {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}

.admin-user__name {
  font-size: 13px;
  font-weight: 600;
  color: var(--hb-text);
}

.admin-user__role {
  font-size: 11px;
  color: var(--hb-text-3);
}

.admin-main {
  padding: 20px 24px 28px;
  overflow-y: auto;
  background: var(--hb-bg);
}

@media (max-width: 900px) {
  .admin-aside {
    width: 76px !important;
  }
  .brand__text,
  .menu-group,
  .menu-pending,
  .aside-foot,
  .admin-menu span:not(.menu-pending) {
    display: none;
  }
  .brand {
    justify-content: center;
    padding: 16px 8px;
  }
  .admin-menu :deep(.el-menu-item) {
    justify-content: center;
    padding-left: 0 !important;
  }
  .header-left .muted {
    display: none;
  }
}
</style>
