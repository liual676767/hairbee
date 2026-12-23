<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { fetchDashboardApi } from '@/api/dashboard'
import { request } from '@/utils/request'
import type { DashboardOverview } from '@/types'

interface MetaConfig {
  app_name: string
  version: string
  app_env: string
  mode: string
  timezone: string
  features: Record<string, boolean>
}

const loading = ref(false)
const overview = ref<DashboardOverview | null>(null)
const meta = ref<MetaConfig | null>(null)

const featureLabels: Record<string, string> = {
  demo_mode: '独立演示模式',
  wechat_login: '微信小程序登录',
  ai_analysis: 'AI 拍照检测与多智能体分析',
  knowledge_base: 'RAG 知识库',
  recommendation: '个性化推荐',
  care_plan: '21 天养护计划',
  membership_payment: '会员与支付'
}

const envChecklist = [
  { key: 'DATABASE_URL', desc: 'PostgreSQL 连接串（需启用 pgvector）', where: 'services/api/.env' },
  { key: 'REDIS_URL', desc: 'Redis 连接串（限流与缓存）', where: 'services/api/.env' },
  { key: 'SECRET_KEY', desc: 'JWT 签名密钥，生产环境必须更换', where: 'services/api/.env' },
  { key: 'DEMO_MODE', desc: '是否开放演示模式接口与演示账号', where: 'services/api/.env' },
  { key: 'ADMIN_BOOTSTRAP_*', desc: '首次启动引导管理员账号', where: 'services/api/.env' },
  { key: 'VITE_API_BASE_URL', desc: '客户端 / 后台访问 API 的地址前缀', where: 'apps/*/.env.*' },
  { key: 'VITE_ENABLE_DEMO_MODE', desc: '是否在客户端展示演示模式入口', where: 'apps/client/.env.*' },
  { key: 'WECHAT_APP_ID / SECRET', desc: '微信小程序登录（未配置时接口返回 503）', where: 'services/api/.env' },
  { key: 'AI_GATEWAY_BASE_URL / DEEPSEEK_API_KEY 等', desc: '统一 AI 网关（第二阶段启用，仅服务端保存）', where: 'services/api/.env' }
]

async function load() {
  loading.value = true
  try {
    const [dash, config] = await Promise.all([
      fetchDashboardApi(7),
      request<MetaConfig>({ url: '/meta/config', method: 'GET' })
    ])
    overview.value = dash
    meta.value = config
  } catch (e) {
    // 请求层统一提示
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="system-page" v-loading="loading">
    <div class="page-head">
      <div>
        <h2 class="page-title">系统信息</h2>
        <p class="page-subtitle">环境配置、依赖组件与模块上线状态；所有信息来自服务端真实检测。</p>
      </div>
      <el-button :icon="Refresh" @click="load">刷新检测</el-button>
    </div>

    <div class="grid-two">
      <div class="page-card">
        <h3 class="section-title">服务运行状态</h3>
        <div v-if="overview" class="kv-list">
          <div class="kv"><span>应用名称</span><strong>{{ meta?.app_name || '发小蜜 HairBee' }}</strong></div>
          <div class="kv"><span>服务端版本</span><strong>v{{ overview.system.version }}</strong></div>
          <div class="kv"><span>运行环境</span><el-tag size="small" effect="plain">{{ overview.system.app_env }}</el-tag></div>
          <div class="kv"><span>当前模式</span><el-tag size="small" :type="overview.system.demo_mode ? 'warning' : 'success'" effect="light">{{ overview.system.demo_mode ? '演示模式可用' : '正式模式' }}</el-tag></div>
          <div class="kv"><span>业务时区</span><strong>{{ overview.timezone }}（北京时间）</strong></div>
          <div class="kv"><span>服务器时间</span><strong>{{ overview.system.server_time_beijing }}</strong></div>
          <div class="kv"><span>数据库</span><el-tag size="small" type="success" effect="light">{{ overview.system.database }} 已连接</el-tag></div>
          <div class="kv"><span>pgvector</span><el-tag size="small" :type="overview.system.pgvector_version ? 'success' : 'danger'" effect="light">{{ overview.system.pgvector_version ? 'v' + overview.system.pgvector_version : '未启用' }}</el-tag></div>
          <div class="kv"><span>Redis 缓存</span><el-tag size="small" :type="overview.system.redis === 'connected' ? 'success' : 'danger'" effect="light">{{ overview.system.redis }}</el-tag></div>
        </div>
        <el-skeleton v-else :rows="6" animated />
      </div>

      <div class="page-card">
        <h3 class="section-title">能力开关（来自 /meta/config）</h3>
        <div v-if="meta" class="feature-list">
          <div v-for="(enabled, key) in meta.features" :key="key" class="feature-row">
            <span>{{ featureLabels[key] || key }}</span>
            <el-tag size="small" :type="enabled ? 'success' : 'info'" effect="light">{{ enabled ? '已开启' : '未开启 / 后续阶段' }}</el-tag>
          </div>
        </div>
        <el-skeleton v-else :rows="6" animated />
      </div>
    </div>

    <div class="page-card">
      <h3 class="section-title">模块上线状态</h3>
      <el-table :data="overview?.module_status || []" stripe>
        <el-table-column prop="name" label="模块" min-width="200" />
        <el-table-column prop="note" label="说明" min-width="260" />
        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag size="small" :type="row.status === 'online' ? 'success' : 'info'" effect="light">{{ row.status === 'online' ? '已上线' : '后续阶段' }}</el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="page-card">
      <h3 class="section-title">环境变量配置清单（密钥只保存在服务端）</h3>
      <el-table :data="envChecklist" stripe>
        <el-table-column prop="key" label="变量" min-width="230" />
        <el-table-column prop="desc" label="说明" min-width="300" />
        <el-table-column prop="where" label="配置位置" width="180" />
      </el-table>
      <p class="muted tip">上线前请核对正式文档 docs/DEPLOYMENT.md，替换默认密钥与引导管理员密码，并关闭不需要的演示入口。</p>
    </div>
  </div>
</template>

<style scoped lang="scss">
.system-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.page-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.grid-two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.kv-list {
  display: flex;
  flex-direction: column;
}

.kv {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 0;
  border-bottom: 1px solid var(--hb-line);
  font-size: 13px;
  color: var(--hb-text-2);
}

.kv:last-child {
  border-bottom: none;
}

.kv strong {
  color: var(--hb-text);
  font-weight: 600;
  font-size: 13px;
}

.feature-list {
  display: flex;
  flex-direction: column;
}

.feature-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid var(--hb-line);
  font-size: 13px;
  color: var(--hb-text-2);
}

.feature-row:last-child {
  border-bottom: none;
}

.tip {
  margin: 12px 0 0;
  line-height: 1.7;
}

@media (max-width: 1000px) {
  .grid-two {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
